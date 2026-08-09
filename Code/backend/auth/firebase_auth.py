"""Firebase Authentication via REST API (no JavaScript required)."""

from __future__ import annotations

import requests

from config import FIREBASE_WEB_API_KEY

_AUTH_BASE = "https://identitytoolkit.googleapis.com/v1"


def _map_error(message: str) -> str:
    combined = (message or "").upper()
    if any(
        x in combined
        for x in (
            "INVALID_LOGIN",
            "EMAIL_NOT_FOUND",
            "INVALID_PASSWORD",
            "WRONG_PASSWORD",
        )
    ):
        return "Wrong email or password. Please try again."
    if "EMAIL_EXISTS" in combined:
        return "This email is already registered. Please sign in."
    if "WEAK_PASSWORD" in combined:
        return "Password must be at least 6 characters."
    if "INVALID_EMAIL" in combined:
        return "Please enter a valid email address."
    return "Something went wrong. Please try again."


def sign_in(email: str, password: str) -> dict:
    url = f"{_AUTH_BASE}/accounts:signInWithPassword?key={FIREBASE_WEB_API_KEY}"
    resp = requests.post(
        url,
        json={"email": email.strip(), "password": password, "returnSecureToken": True},
        timeout=20,
    )
    data = resp.json()
    if resp.status_code != 200:
        err = data.get("error", {})
        raise AuthError(_map_error(err.get("message", "")))
    return {
        "uid": data["localId"],
        "email": data.get("email", email),
        "name": data.get("displayName") or email.split("@")[0],
        "id_token": data["idToken"],
    }


def sign_up(name: str, email: str, password: str) -> dict:
    url = f"{_AUTH_BASE}/accounts:signUp?key={FIREBASE_WEB_API_KEY}"
    resp = requests.post(
        url,
        json={"email": email.strip(), "password": password, "returnSecureToken": True},
        timeout=20,
    )
    data = resp.json()
    if resp.status_code != 200:
        err = data.get("error", {})
        raise AuthError(_map_error(err.get("message", "")))

    id_token = data["idToken"]
    _set_display_name(id_token, name.strip())

    return {
        "uid": data["localId"],
        "email": data.get("email", email),
        "name": name.strip(),
        "id_token": id_token,
    }


def _set_display_name(id_token: str, name: str) -> None:
    url = f"{_AUTH_BASE}/accounts:update?key={FIREBASE_WEB_API_KEY}"
    requests.post(
        url,
        json={"idToken": id_token, "displayName": name, "returnSecureToken": False},
        timeout=15,
    )


class AuthError(Exception):
    pass
