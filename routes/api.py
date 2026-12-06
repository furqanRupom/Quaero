"""JSON API consumed by the local dashboard."""

from __future__ import annotations

import logging

from flask import Blueprint, current_app, jsonify, request, send_file

from services import config_service, export_service
from services.search_service import SearchInProgress

log = logging.getLogger(__name__)

bp = Blueprint("api", __name__, url_prefix="/api")


def _json_error(message: str, status: int = 400, **extra):
    payload = {"error": message}
    payload.update(extra)
    return jsonify(payload), status


def _manager():
    return current_app.extensions["quaero_search"]


@bp.get("/config")
def get_config():
    return jsonify(config_service.get_public_config())


@bp.post("/config")
def save_config():
    payload = request.get_json(silent=True)
    if payload is None:
        return _json_error("Send the configuration as JSON.")
    try:
        public = config_service.save_user_config(payload)
    except config_service.ConfigValidationError as exc:
        return _json_error("Configuration is invalid.", errors=exc.errors)
    except OSError as exc:
        log.exception("Could not save user configuration")
        return _json_error(f"Could not save settings: {exc}", 500)
    return jsonify({"message": "Settings saved.", "config": public})


@bp.post("/config/reset")
def reset_config():
    try:
        public = config_service.reset_user_config()
    except OSError as exc:
        log.exception("Could not reset user configuration")
        return _json_error(f"Could not reset settings: {exc}", 500)
    return jsonify({"message": "Default settings restored.", "config": public})


@bp.post("/config/adzuna/clear")
def clear_adzuna_credentials():
    try:
        public = config_service.clear_adzuna_credentials()
    except OSError as exc:
        log.exception("Could not clear Adzuna credentials")
        return _json_error(f"Could not clear credentials: {exc}", 500)
    return jsonify({"message": "Adzuna credentials removed.", "config": public})


@bp.post("/search/start")
def start_search():
    try:
        state = _manager().start()
    except SearchInProgress as exc:
        return _json_error(str(exc), 409)
    except ValueError as exc:
        return _json_error(str(exc), 400)
    return jsonify({"message": "Search started.", "status": state}), 202


@bp.get("/search/status")
def search_status():
    return jsonify(_manager().get_state())


@bp.get("/results")
def get_results():
    return jsonify(_manager().get_results())


@bp.post("/results/clear")
def clear_results():
    try:
        _manager().clear_results()
    except SearchInProgress as exc:
        return _json_error(str(exc), 409)
    return jsonify({"message": "Saved results cleared."})


@bp.post("/export/docx")
def export_docx():
    results = _manager().get_results()
    jobs = results.get("jobs") or []
    if not jobs:
        return _json_error(
            "There are no matched jobs to export yet. Run a search first."
        )
    try:
        path = export_service.export_results(jobs)
    except Exception as exc:
        log.exception("DOCX export failed")
        return _json_error(f"Could not create the DOCX file: {exc}", 500)

    return send_file(
        path,
        as_attachment=True,
        download_name=export_service.download_name(),
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
    )
