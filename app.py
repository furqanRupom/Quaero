#!/usr/bin/env python3
"""Quaero local web application.

Run:

    python app.py

The server binds to 127.0.0.1 by default, so the dashboard is only reachable
from this machine. Set QUAERO_HOST / QUAERO_PORT / QUAERO_DEBUG to override.
"""

from __future__ import annotations

import logging
import os
from urllib.parse import urlparse

from flask import Flask, jsonify, render_template, request

from routes.api import bp as api_bp
from routes.pages import bp as pages_bp
from services import config_service
from services.search_service import SearchManager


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
    )

    # Make the local data directory obvious on first launch. The config layer
    # itself remains usable even if this fails (for example on a read-only FS).
    config_service.ensure_user_config()

    # One search manager per Flask app. It owns the background thread and keeps
    # the last successful results available while a new search is running.
    app.extensions["quaero_search"] = SearchManager()

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)

    @app.before_request
    def block_cross_origin_writes():
        """Reject state-changing API calls coming from another origin.

        Quaero has no login, so this lightweight check prevents a random website
        from submitting a form to localhost to reset settings or start searches.
        Requests without an Origin header (curl, the CLI, tests) still work.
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
