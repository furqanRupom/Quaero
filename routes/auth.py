"""Sign-in, registration, and sign-out pages."""

from __future__ import annotations

import hmac
import logging
import threading
import time
from urllib.parse import urlparse

from flask import (
    Blueprint,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from services import auth_service

log = logging.getLogger(__name__)

bp = Blueprint("auth", __name__)

LOGIN_WINDOW_SECONDS = 300
LOGIN_MAX_ATTEMPTS = 12
REGISTER_WINDOW_SECONDS = 3600
REGISTER_MAX_ATTEMPTS = 6

_attempts: dict[str, list[float]] = {}
_attempts_lock = threading.Lock()


def _client_key() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    address = forwarded.split(",")[0].strip() or request.remote_addr or "unknown"
    return address


def _allow_attempt(bucket: str, limit: int, window: float) -> bool:
    key = f"{bucket}:{_client_key()}"
    now = time.monotonic()
    with _attempts_lock:
        recent = [stamp for stamp in _attempts.get(key, []) if now - stamp < window]
        if len(recent) >= limit:
            _attempts[key] = recent
            return False
        recent.append(now)
        _attempts[key] = recent
    return True


def _csrf_ok() -> bool:
    expected = session.get("_csrf_token", "")
    provided = request.form.get("csrf_token", "")
    return bool(expected and provided and hmac.compare_digest(expected, provided))


def _safe_next(value: str | None) -> str:
    if not value:
        return url_for("pages.dashboard")
    parsed = urlparse(value)
    if parsed.scheme or parsed.netloc:
        return url_for("pages.dashboard")
    if not value.startswith("/") or value.startswith("//") or "\\" in value:
        return url_for("pages.dashboard")
    return value


def _sign_in(user: dict) -> None:
    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session.permanent = True


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("pages.dashboard"))

    next_url = _safe_next(request.values.get("next"))
    error = None
    username = ""

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if not _csrf_ok():
            error = "Your session expired. Please try again."
        elif not _allow_attempt("login", LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS):
            error = "Too many sign-in attempts. Wait a few minutes and try again."
        else:
            user = auth_service.authenticate(username, password)
            if user is None:
                error = "That username and password do not match."
            else:
                _sign_in(user)
                return redirect(next_url)

    return (
        render_template(
            "login.html",
            error=error,
            username=username,
            next_url=next_url,
        ),
        200 if error is None else 401,
    )


@bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("pages.dashboard"))

    error = None
    username = ""

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        errors = auth_service.validate_registration(username, password, confirm)
        if not _csrf_ok():
            error = "Your session expired. Please try again."
        elif errors:
            error = errors[0]
        elif not _allow_attempt(
            "register", REGISTER_MAX_ATTEMPTS, REGISTER_WINDOW_SECONDS
        ):
            error = "Too many accounts were created from this address. Try again later."
        else:
            try:
                user = auth_service.register_user(username, password)
            except auth_service.UsernameTakenError as exc:
                error = str(exc)
            except auth_service.RegistrationError as exc:
                error = str(exc)
            except Exception:
                log.exception("Could not create account")
                error = "The account could not be created. Try again."
            else:
                _sign_in(user)
                return redirect(url_for("pages.dashboard"))

    return (
        render_template("register.html", error=error, username=username),
        200 if error is None else 400,
    )


@bp.post("/logout")
def logout():
    if not _csrf_ok():
        return redirect(url_for("pages.dashboard"))
    session.clear()
    return redirect(url_for("auth.login"))
