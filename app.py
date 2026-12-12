#!/usr/bin/env python3
"""Quaero web application.

Run locally:

    python app.py

The server binds to 127.0.0.1 by default, so the dashboard is only reachable
from this machine. Set QUAERO_HOST / QUAERO_PORT / QUAERO_DEBUG to override.

Each visitor creates an account. Accounts own their settings, live search, and
history, so a public deployment can safely host several people.

For a public deployment, run it behind Gunicorn:

    gunicorn --workers 1 --threads 8 --bind 0.0.0.0:$PORT app:app
"""

from __future__ import annotations

import logging
import os
import secrets
import threading
from datetime import timedelta
from urllib.parse import urlparse

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from routes.api import bp as api_bp
from routes.auth import bp as auth_bp
from routes.pages import bp as pages_bp
from services import config_service, database

log = logging.getLogger(__name__)


def _load_secret_key() -> str:
    """Use the environment key, or keep a generated one in the data directory."""
    configured = os.environ.get("QUAERO_SECRET_KEY", "").strip()
    if configured:
        return configured

    path = config_service.DATA_DIR / "secret_key"
    try:
        if path.exists():
            saved = path.read_text(encoding="utf-8").strip()
            if saved:
                return saved
        generated = secrets.token_hex(32)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(generated + "\n", encoding="utf-8")
        os.chmod(path, 0o600)
        return generated
    except OSError:
        log.warning("Could not persist a session secret; sessions reset on restart")
        return secrets.token_hex(32)


def _csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def create_app() -> Flask:
    logging.basicConfig(
        level=os.environ.get("QUAERO_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = Flask(__name__)
    app.config.update(
        JSON_SORT_KEYS=False,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        TEMPLATES_AUTO_RELOAD=os.environ.get("QUAERO_DEBUG", "0") == "1",
        SECRET_KEY=_load_secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("QUAERO_COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    )

    # Make the local data directory obvious on first launch. The config layer
    # itself remains usable even if this fails (for example on a read-only FS).
    config_service.ensure_user_config()

    # Create the account/history tables before any request can try to register
    # or look up a session.
    try:
        database.init_db()
    except Exception:  # pragma: no cover - depends on the local filesystem
        log.exception("Could not initialize the accounts database")

    # One search manager per account, created on demand. Keeping the registry
    # on the app lets each user own an independent background search.
    app.extensions["quaero_search_managers"] = {}
    app.extensions["quaero_search_managers_lock"] = threading.Lock()

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    @app.context_processor
    def inject_auth_context():
        return {
            "csrf_token": _csrf_token(),
            "current_user": getattr(g, "user", None),
        }

    @app.before_request
    def require_login():
        """Load the signed-in account and gate every page and API route."""
        if request.endpoint in {"auth.login", "auth.register", "healthz", "static"}:
            return None
        if g.get("user") is not None:
            return None

        user_id = session.get("user_id")
        if user_id is not None:
            user = database.get_user(user_id)
            if user is not None:
                g.user = user
                return None
            session.clear()

        if request.path.startswith("/api/"):
            return jsonify({"error": "Sign in to continue."}), 401
        return redirect(url_for("auth.login", next=request.full_path))

    @app.get("/healthz")
    def healthz():
        return jsonify({"status": "ok", "service": "quaero"})

    @app.before_request
    def block_cross_origin_writes():
        """Reject state-changing API calls coming from another origin.

        Accounts rely on a SameSite session cookie, and this check adds a second
        barrier so a random website cannot submit a form to reset settings or
        start searches. Requests without an Origin header (curl, the CLI, tests)
        still work.
        """
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None
        if not request.path.startswith("/api/"):
            return None
        origin = request.headers.get("Origin")
        if origin:
            parsed = urlparse(origin)
            if parsed.netloc != request.host:
                return jsonify({"error": "Cross-origin requests are not allowed."}), 403
        return None

    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found."}), 404
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(413)
    def too_large(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Request body is too large."}), 413
        return render_template("error.html", code=413, message="Request too large."), 413

    @app.errorhandler(500)
    def server_error(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected server error occurred."}), 500
        return (
            render_template(
                "error.html",
                code=500,
                message="An unexpected server error occurred.",
            ),
            500,
        )

    return app


app = create_app()


if __name__ == "__main__":
    host = os.environ.get("QUAERO_HOST", "127.0.0.1")
    port = int(os.environ.get("QUAERO_PORT", "5000"))
    debug = os.environ.get("QUAERO_DEBUG", "0") == "1"

    print(f"Quaero is running at http://{host}:{port}")
    print("Press Ctrl+C to stop.\n")
    # use_reloader=False prevents two processes from each owning a search thread.
    app.run(host=host, port=port, debug=debug, use_reloader=False, threaded=True)
