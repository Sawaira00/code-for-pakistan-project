from flask import Blueprint, jsonify, request

from database.firebase_client import (
    get_hashtags,
    get_posts_ordered_by_engagement,
    get_users,
    verify_id_token,
    write_app_user,
)
from services.aggregation import build_analytics_report

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "trendify-backend"})


@analytics_bp.get("/analytics")
def get_analytics():
    """
    Main analytics API — Python backend runs aggregations on Firebase data.

    Query params (WHERE / ORDER BY):
      platform, topic, sentiment, sort
    """
    platform = request.args.get("platform", "all")
    topic = request.args.get("topic", "all")
    sentiment = request.args.get("sentiment", "all")
    sort_by = request.args.get("sort", "engagement")

    try:
        posts = get_posts_ordered_by_engagement()
        users = get_users()
        hashtags = get_hashtags()

        report = build_analytics_report(
            posts,
            users,
            hashtags,
            platform=platform,
            topic=topic,
            sentiment=sentiment,
            sort_by=sort_by,
        )
        return jsonify(report)
    except Exception as exc:
        return jsonify({"error": "Failed to load Firebase data", "detail": str(exc)}), 500


@analytics_bp.post("/users/session")
def save_session():
    """Save logged-in analyst record (after Firebase Auth on frontend)."""
    body = request.get_json(silent=True) or {}
    token = body.get("idToken")
    name = body.get("name", "")
    email = body.get("email", "")

    if not token:
        return jsonify({"error": "Missing idToken"}), 400

    decoded = verify_id_token(token)
    if not decoded:
        return jsonify({"error": "Invalid or unverified token"}), 401

    uid = decoded["uid"]
    payload = {
        "email": email or decoded.get("email"),
        "name": name or decoded.get("name") or (decoded.get("email") or "").split("@")[0],
        "last_login": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "uid": uid,
    }

    try:
        write_app_user(uid, payload)
        return jsonify({"ok": True})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
