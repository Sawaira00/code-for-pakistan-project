"""
Analytics engine — database-style operations on Firebase data.

Concepts used (like SQL):
  WHERE   → filter_records
  JOIN    → join_posts_with_users
  GROUP BY → group_by_key
  SUM / COUNT / AVG → aggregate metrics
  ORDER BY → sort_records
  LIMIT   → slice top N
  HAVING  → filter after GROUP BY (viral posts)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any


DATE_FIELDS = ("posted_at", "created_at", "timestamp", "date", "post_date")


def _parse_date(post: dict) -> datetime | None:
    for field in DATE_FIELDS:
        raw = post.get(field)
        if not raw:
            continue
        try:
            if isinstance(raw, (int, float)):
                return datetime.fromtimestamp(raw / 1000 if raw > 1e12 else raw)
            return datetime.fromisoformat(str(raw).replace("Z", "+00:00").split("+")[0])
        except (ValueError, TypeError):
            continue
    return None


# ─── WHERE (filter) ───────────────────────────────────────────────
def filter_records(
    posts: list[dict],
    *,
    platform: str = "all",
    topic: str = "all",
    sentiment: str = "all",
    last_days: int | None = None,
) -> list[dict]:
    cutoff = None
    if last_days is not None:
        cutoff = datetime.utcnow() - timedelta(days=last_days)

    result = []
    for post in posts:
        if not isinstance(post, dict):
            continue
        if platform != "all" and post.get("platform") != platform:
            continue
        if topic != "all" and post.get("topic") != topic:
            continue
        if sentiment != "all" and post.get("sentiment") != sentiment:
            continue
        if cutoff is not None:
            dt = _parse_date(post)
            if dt is None or dt.replace(tzinfo=None) < cutoff:
                continue
        result.append(post)
    return result


# ─── ORDER BY ───────────────────────────────────────────────────
def sort_records(
    posts: list[dict],
    users: dict,
    sort_by: str = "engagement",
) -> list[dict]:
    if sort_by == "viral":
        key = lambda p: float(p.get("viral_coefficient") or 0)
    elif sort_by == "followers":
        key = lambda p: int((users.get(p.get("user_id")) or {}).get("followers") or 0)
    else:
        key = lambda p: float(p.get("total_engagement") or 0)
    return sorted(posts, key=key, reverse=True)


# ─── GROUP BY + SUM / COUNT / AVG ───────────────────────────────
def group_by_key(
    posts: list[dict],
    key_fn,
    value_fn,
    agg: str = "sum",
) -> dict[str, float]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for post in posts:
        k = key_fn(post) or "unknown"
        buckets[k].append(float(value_fn(post) or 0))

    out: dict[str, float] = {}
    for k, vals in buckets.items():
        if agg == "count":
            out[k] = float(len(vals))
        elif agg == "avg":
            out[k] = sum(vals) / len(vals) if vals else 0.0
        else:
            out[k] = sum(vals)
    return out


def aggregate_stats(posts: list[dict]) -> dict[str, Any]:
    """COUNT(*), SUM(engagement), AVG(engagement_rate), COUNT viral."""
    if not posts:
        return {
            "post_count": 0,
            "total_engagement": 0,
            "avg_engagement_rate": 0.0,
            "viral_count": 0,
        }

    total_eng = sum(float(p.get("total_engagement") or 0) for p in posts)
    avg_rate = sum(float(p.get("engagement_rate") or 0) for p in posts) / len(posts)
    viral_count = sum(1 for p in posts if float(p.get("viral_coefficient") or 0) > 1)

    return {
        "post_count": len(posts),
        "total_engagement": int(total_eng),
        "avg_engagement_rate": round(avg_rate, 2),
        "viral_count": viral_count,
    }


# ─── JOIN posts ⟕ users ─────────────────────────────────────────
def join_posts_with_users(posts: list[dict], users: dict) -> list[dict]:
    joined = []
    for post in posts:
        uid = post.get("user_id")
        user = users.get(uid) or {}
        joined.append(
            {
                **post,
                "username": user.get("username") or uid,
                "followers": user.get("followers"),
                "verified": user.get("verified", False),
            }
        )
    return joined


def group_users_by_engagement(posts: list[dict], users: dict, limit: int = 15) -> list[dict]:
    """GROUP BY user_id — SUM(engagement), COUNT(posts), then ORDER BY DESC LIMIT."""
    grouped: dict[str, dict] = {}
    for post in posts:
        uid = post.get("user_id")
        if not uid:
            continue
        if uid not in grouped:
            grouped[uid] = {"engagement": 0, "post_count": 0, "platform": post.get("platform")}
        grouped[uid]["engagement"] += float(post.get("total_engagement") or 0)
        grouped[uid]["post_count"] += 1

    rows = []
    for uid, g in grouped.items():
        u = users.get(uid) or {}
        rows.append(
            {
                "user_id": uid,
                "username": u.get("username") or uid,
                "platform": g["platform"],
                "followers": u.get("followers"),
                "post_count": g["post_count"],
                "total_engagement": int(g["engagement"]),
            }
        )

    rows.sort(key=lambda r: r["total_engagement"], reverse=True)
    return rows[:limit]


def aggregate_hashtags(hashtags: dict, topic: str = "all", limit: int = 25) -> list[dict]:
    """ORDER BY trend_score DESC LIMIT — hashtag leaderboard."""
    tags = list(hashtags.values()) if isinstance(hashtags, dict) else list(hashtags)
    if topic != "all":
        tags = [t for t in tags if isinstance(t, dict) and t.get("topic") == topic]
    else:
        tags = [t for t in tags if isinstance(t, dict)]
    tags.sort(key=lambda t: float(t.get("trend_score") or 0), reverse=True)
    return tags[:limit]


def top_hashtag_for_filters(
    hashtags: dict,
    filtered_posts: list[dict],
    topic: str = "all",
    platform: str = "all",
) -> dict | None:
    """
    Top hashtag aligned with filters.
    - No filter (all platforms + all categories): overall highest in database.
    - Category only: best hashtag in that category.
    - Platform only: best hashtag among categories used on that platform.
    """
    if topic != "all":
        rows = aggregate_hashtags(hashtags, topic, limit=1)
        return rows[0] if rows else None

    if platform == "all":
        rows = aggregate_hashtags(hashtags, "all", limit=1)
        return rows[0] if rows else None

    topics_in_data = {p.get("topic") for p in filtered_posts if isinstance(p, dict) and p.get("topic")}
    if not topics_in_data:
        rows = aggregate_hashtags(hashtags, "all", limit=1)
        return rows[0] if rows else None

    tags_source = list(hashtags.values()) if isinstance(hashtags, dict) else list(hashtags)
    tags = [
        t
        for t in tags_source
        if isinstance(t, dict) and t.get("topic") in topics_in_data
    ]
    tags.sort(key=lambda t: float(t.get("trend_score") or 0), reverse=True)
    return tags[0] if tags else None



def dashboard_insights(
    filtered_posts: list[dict],
    hashtags: dict,
    users: dict,
    topic: str = "all",
    platform: str = "all",
) -> dict[str, Any]:
    """Top viral picks from the same filtered dataset as stats/charts."""
    top_hashtag = top_hashtag_for_filters(
        hashtags, filtered_posts, topic=topic, platform=platform
    )
    top_post = filtered_posts[0] if filtered_posts else None
    top_users = group_users_by_engagement(filtered_posts, users, limit=1)
    top_user = top_users[0] if top_users else None

    return {
        "top_hashtag": top_hashtag,
        "top_post": top_post,
        "top_user": top_user,
    }


def build_analytics_report(
    posts: list[dict],
    users: dict,
    hashtags: dict,
    *,
    platform: str = "all",
    topic: str = "all",
    sentiment: str = "all",
    sort_by: str = "engagement",
) -> dict[str, Any]:
    """Full dashboard payload — all aggregations in one pipeline."""

    # Sanitize users
    if isinstance(users, list):
        users = {str(i): u for i, u in enumerate(users) if isinstance(u, dict)}
    elif not isinstance(users, dict):
        users = {}
    else:
        users = {str(k): u for k, u in users.items() if isinstance(u, dict)}

    # Sanitize hashtags
    if isinstance(hashtags, list):
        hashtags = {str(i): h for i, h in enumerate(hashtags) if isinstance(h, dict)}
    elif not isinstance(hashtags, dict):
        hashtags = {}
    else:
        hashtags = {str(k): h for k, h in hashtags.items() if isinstance(h, dict)}

    # WHERE — one dataset for everything (filters user selected)
    filtered = filter_records(posts, platform=platform, topic=topic, sentiment=sentiment)
    filtered = sort_records(filtered, users, sort_by)

    stats = aggregate_stats(filtered)
    platform_chart = group_by_key(
        filtered,
        key_fn=lambda p: p.get("platform"),
        value_fn=lambda p: p.get("total_engagement"),
        agg="sum",
    )
    topic_chart = group_by_key(
        filtered,
        key_fn=lambda p: p.get("topic"),
        value_fn=lambda p: p.get("total_engagement"),
        agg="sum",
    )

    insights = dashboard_insights(
        filtered, hashtags, users, topic=topic, platform=platform
    )
    hashtag_rows = aggregate_hashtags(hashtags, topic, limit=25)
    viral_posts = join_posts_with_users(filtered[:20], users)
    influencers = group_users_by_engagement(filtered, users, limit=15)

    return {
        "filter_label": {
            "platform": platform if platform != "all" else "All platforms",
            "topic": topic if topic != "all" else "All categories",
            "sentiment": sentiment if sentiment != "all" else "All sentiments",
        },
        "insights": insights,
        "stats": stats,
        "platform_chart": platform_chart,
        "topic_chart": topic_chart,
        "hashtags": hashtag_rows,
        "viral_posts": viral_posts,
        "influencers": influencers,
    }
