from functools import wraps

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from auth.firebase_auth import AuthError, sign_in, sign_up
from config import PLATFORMS, TOPICS
from database.firebase_client import (
    get_hashtags,
    get_posts_ordered_by_engagement,
    get_users,
    write_app_user,
)
from services.aggregation import build_analytics_report
from utils.formatters import dict_to_chart_bars, format_number, platform_chart_bars

web_bp = Blueprint("web", __name__)


def _dashboard_url(**extra):
    """Fresh dashboard — no filters applied, no results until user clicks Apply."""
    params = {"tab": "dashboard"}
    params.update(extra)
    return url_for("web.dashboard", **params)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_uid"):
            return redirect(url_for("web.login"))
        return view(*args, **kwargs)

    return wrapped


@web_bp.route("/")
def landing():
    if session.get("user_uid"):
        return redirect(_dashboard_url())
    return render_template("landing.html")


@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_uid"):
        return redirect(_dashboard_url())

    error = None
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        try:
            user = sign_in(email, password)
            _set_session(user)
            return redirect(_dashboard_url())
        except AuthError as exc:
            error = str(exc)

    return render_template("login.html", error=error)


@web_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user_uid"):
        return redirect(_dashboard_url())

    error = None
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        if not name:
            error = "Please enter your full name."
        else:
            try:
                user = sign_up(name, email, password)
                _set_session(user)
                return redirect(_dashboard_url())
            except AuthError as exc:
                error = str(exc)

    return render_template("signup.html", error=error)


@web_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("web.landing"))


@web_bp.route("/dashboard")
@login_required
def dashboard():
    platform = request.args.get("platform", "all")
    topic = request.args.get("topic", "all")
    sentiment = request.args.get("sentiment", "all")
    sort_by = request.args.get("sort", "engagement")
    tab = (request.args.get("tab") or "dashboard").strip().lower()
    if tab in ("weekly", "home", ""):
        tab = "dashboard"

    applied = request.args.get("apply") == "1"

    load_error = None
    report = None
    chart_bars = []
    category_bars = []

    if applied:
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
            chart_bars = platform_chart_bars(report.get("platform_chart", {}))
            category_bars = dict_to_chart_bars(report.get("topic_chart", {}), limit=7)
        except Exception as exc:
            load_error = str(exc)

    return render_template(
        "dashboard.html",
        report=report,
        chart_bars=chart_bars,
        category_bars=category_bars,
        load_error=load_error,
        show_results=applied,
        filters={
            "platform": platform,
            "topic": topic,
            "sentiment": sentiment,
            "sort": sort_by,
            "tab": tab,
        },
        platforms=PLATFORMS,
        topics=TOPICS,
        user_name=session.get("user_name", "Analyst"),
        fmt=format_number,
    )


def _set_session(user: dict) -> None:
    session["user_uid"] = user["uid"]
    session["user_email"] = user["email"]
    session["user_name"] = user["name"]
    session["id_token"] = user.get("id_token")

    try:
        from datetime import datetime

        write_app_user(
            user["uid"],
            {
                "email": user["email"],
                "name": user["name"],
                "last_login": datetime.utcnow().isoformat() + "Z",
                "uid": user["uid"],
            },
        )
    except Exception:
        pass
