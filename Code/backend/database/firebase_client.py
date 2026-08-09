"""
Firebase data access layer.
Reads from Realtime Database using Admin SDK (preferred) or REST fallback.
"""

from __future__ import annotations

import os
from typing import Any

import requests

from config import FIREBASE_DATABASE_URL, SERVICE_ACCOUNT_PATH

_admin_ready = False
_cache: dict[str, tuple[Any, float]] = {}
CACHE_EXPIRY = 120  # Cache for 2 minutes to make page loads instant


def _init_admin() -> bool:
    global _admin_ready
    if _admin_ready:
        return True

    if not os.path.isfile(SERVICE_ACCOUNT_PATH):
        return False

    try:
        import firebase_admin
        from firebase_admin import credentials

        if not firebase_admin._apps:
            cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
            firebase_admin.initialize_app(
                cred, {"databaseURL": FIREBASE_DATABASE_URL}
            )
        _admin_ready = True
        return True
    except Exception:
        return False


def _rest_get(path: str, query: str | None = None) -> Any:
    """REST read — works when DB rules allow read access."""
    url = f"{FIREBASE_DATABASE_URL.rstrip('/')}/{path}.json"
    if query:
        url += f"?{query}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_reference_data(path: str) -> Any:
    """Fetch a top-level node with caching."""
    import time
    now = time.time()
    if path in _cache:
        val, expiry = _cache[path]
        if now < expiry:
            return val

    # Fetch uncached
    try:
        if _init_admin():
            from firebase_admin import db
            val = db.reference(path).get()
        else:
            val = _rest_get(path)
    except Exception:
        # If network error, return stale cache if available, else re-raise
        if path in _cache:
            return _cache[path][0]
        raise

    _cache[path] = (val, now + CACHE_EXPIRY)
    return val


def get_posts_ordered_by_engagement() -> list[dict]:
    """
    Read posts then ORDER BY total_engagement DESC (application-level sort).
    Ensures no None values are in the list.
    """
    raw = get_reference_data("posts")
    posts = []
    if isinstance(raw, dict):
        posts = [p for p in raw.values() if isinstance(p, dict)]
    elif isinstance(raw, list):
        posts = [p for p in raw if isinstance(p, dict)]

    posts.sort(key=lambda p: float(p.get("total_engagement") or 0), reverse=True)
    return posts


def get_users() -> dict:
    """
    Fetch users and guarantee returning a dictionary, converting if returned as list.
    Filters out any None values.
    """
    raw = get_reference_data("users")
    if isinstance(raw, dict):
        return {str(k): v for k, v in raw.items() if isinstance(v, dict)}
    elif isinstance(raw, list):
        return {str(i): v for i, v in enumerate(raw) if isinstance(v, dict)}
    return {}


def get_hashtags() -> dict:
    """
    Fetch hashtags and guarantee returning a dictionary, converting if returned as list.
    Filters out any None values.
    """
    raw = get_reference_data("hashtags")
    if isinstance(raw, dict):
        return {str(k): v for k, v in raw.items() if isinstance(v, dict)}
    elif isinstance(raw, list):
        return {str(i): v for i, v in enumerate(raw) if isinstance(v, dict)}
    return {}



def write_app_user(uid: str, payload: dict) -> None:
    if _init_admin():
        from firebase_admin import db

        db.reference(f"app_users/{uid}").set(payload)
        return

    url = f"{FIREBASE_DATABASE_URL.rstrip('/')}/app_users/{uid}.json"
    requests.put(url, json=payload, timeout=15)


def verify_id_token(id_token: str) -> dict | None:
    if not _init_admin():
        return None
    try:
        from firebase_admin import auth

        return auth.verify_id_token(id_token)
    except Exception:
        return None
