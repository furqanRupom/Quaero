"""JSON API consumed by the local dashboard."""

from __future__ import annotations

import logging
import sqlite3

from flask import Blueprint, current_app, g, jsonify, request, send_file

from services import config_service, database, export_service
from services.search_service import SearchInProgress, SearchManager

log = logging.getLogger(__name__)

bp = Blueprint("api", __name__, url_prefix="/api")


def _json_error(message: str, status: int = 400, **extra):
    payload = {"error": message}
    payload.update(extra)
    return jsonify(payload), status


def _manager() -> SearchManager:
    """Return the signed-in account's search manager, creating it on demand."""
    user_id = int(g.user["id"])
    managers = current_app.extensions["quaero_search_managers"]
    lock = current_app.extensions["quaero_search_managers_lock"]
    with lock:
        manager = managers.get(user_id)
        if manager is None:
            manager = SearchManager(user_id)
            managers[user_id] = manager
    return manager


@bp.get("/config")
def get_config():
    return jsonify(config_service.get_public_config(g.user["id"]))


@bp.post("/config")
def save_config():
    payload = request.get_json(silent=True)
    if payload is None:
        return _json_error("Send the configuration as JSON.")
    try:
        public = config_service.save_user_config(payload, g.user["id"])
    except config_service.ConfigValidationError as exc:
        return _json_error("Configuration is invalid.", errors=exc.errors)
    except OSError as exc:
        log.exception("Could not save user configuration")
        return _json_error(f"Could not save settings: {exc}", 500)
    return jsonify({"message": "Settings saved.", "config": public})


@bp.post("/config/reset")
def reset_config():
    try:
        public = config_service.reset_user_config(g.user["id"])
    except OSError as exc:
        log.exception("Could not reset user configuration")
        return _json_error(f"Could not reset settings: {exc}", 500)
    return jsonify({"message": "Default settings restored.", "config": public})


@bp.post("/config/adzuna/clear")
def clear_adzuna_credentials():
    try:
        public = config_service.clear_adzuna_credentials(g.user["id"])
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
    run_id = (request.args.get("run_id") or "").strip()
    if run_id:
        try:
            payload = _manager().get_results(run_id)
        except sqlite3.Error:
            log.exception("Could not read saved search %s", run_id)
            return _json_error("Could not read that saved search.", 500)
        if payload is None:
            return _json_error("That saved search no longer exists.", 404)
        return jsonify(payload)
    return jsonify(_manager().get_results())


@bp.get("/history")
def get_history():
    try:
        limit = int(request.args.get("limit", 20))
    except (TypeError, ValueError):
        limit = 20
    try:
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        offset = 0
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    try:
        runs = database.list_runs(g.user["id"], limit=limit, offset=offset)
        total = database.count_runs(g.user["id"])
    except sqlite3.Error:
        log.exception("Could not read search history")
        return _json_error("Could not read search history.", 500)

    return jsonify(
        {"runs": runs, "total": total, "limit": limit, "offset": offset}
    )


@bp.get("/history/<run_id>")
def get_history_run(run_id: str):
    try:
        payload = database.get_run(run_id, g.user["id"])
    except sqlite3.Error:
        log.exception("Could not read saved search %s", run_id)
        return _json_error("Could not read that saved search.", 500)
    if payload is None:
        return _json_error("That saved search no longer exists.", 404)
    return jsonify(payload)


@bp.delete("/history/<run_id>")
def delete_history_run(run_id: str):
    try:
        removed = database.delete_run(run_id, g.user["id"])
    except sqlite3.Error:
        log.exception("Could not delete saved search %s", run_id)
        return _json_error("Could not delete that saved search.", 500)
    if not removed:
        return _json_error("That saved search no longer exists.", 404)
    return jsonify({"message": "Saved search deleted."})


@bp.post("/results/clear")
def clear_results():
    try:
        _manager().clear_results()
    except SearchInProgress as exc:
        return _json_error(str(exc), 409)
    except sqlite3.Error:
        log.exception("Could not clear search history")
        return _json_error("Could not clear search history.", 500)
    return jsonify({"message": "Search history cleared."})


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
