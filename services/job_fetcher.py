"""Fetch listings from every enabled source.

This module is the shared replacement for the source-fetching loop that used to
live in ``main.py``. Both the CLI and the web app call it, so a source added in
one place automatically works everywhere.
"""

from __future__ import annotations

import logging
from typing import Callable

from job_sources import (
    adzuna_api,
    ashby_api,
    greenhouse_api,
    jobicy_api,
    lever_api,
    linkedin_api,
    remoteok_api,
    simplify_api,
    wellfound_api,
    workable_api,
    weworkremotely_api,
)

log = logging.getLogger(__name__)

EventCallback = Callable[[str, str, dict], None]

# Order intentionally matches the original CLI: LinkedIn → Wellfound → Ashby →
# Greenhouse → Lever → Workable → We Work Remotely → Jobicy → Simplify →
# Remote OK → Adzuna. Deduplication keeps the first occurrence, so changing this
# order changes which source wins for duplicate listings.
SOURCE_ORDER = [
    ("linkedin", "LinkedIn", linkedin_api),
    ("wellfound", "Wellfound", wellfound_api),
    ("ashby", "Ashby", ashby_api),
    ("greenhouse", "Greenhouse", greenhouse_api),
    ("lever", "Lever", lever_api),
    ("workable", "Workable", workable_api),
    ("weworkremotely", "We Work Remotely", weworkremotely_api),
    ("jobicy", "Jobicy", jobicy_api),
    ("simplify_newgrad", "Simplify New Grad", simplify_api),
    ("simplify_internships", "Simplify Internships", simplify_api),
    ("remoteok", "RemoteOK", remoteok_api),
    ("adzuna", "Adzuna", adzuna_api),
]

_COMPANY_LIST_KEYS = {"greenhouse", "lever", "ashby"}


def _emit(callback: EventCallback | None, event: str, key: str, **data) -> None:
    if callback is None:
        return
    try:
        callback(event, key, data)
    except Exception:  # pragma: no cover - a broken listener must not kill a run
        log.exception("Search progress callback failed")


def _sanitize(message: str, secrets: list[str]) -> str:
    clean = str(message)
    for secret in secrets:
        if secret:
            clean = clean.replace(secret, "***")
    return clean


def fetch_all_jobs(
    profile: dict,
    sources: dict,
    company_lists: dict | None = None,
    on_event: EventCallback | None = None,
) -> tuple[list[dict], dict[str, dict], list[str]]:
    """Query every enabled job source.

    Returns ``(jobs, source_report, warnings)``. Individual adapter failures are
    captured in the report instead of aborting the whole run.
    """
    company_lists = company_lists or {}
    all_jobs: list[dict] = []
    report: dict[str, dict] = {}
    warnings: list[str] = []

    adzuna_settings = sources.get("adzuna", {})
    secrets = [
        str(adzuna_settings.get("app_id", "")),
        str(adzuna_settings.get("app_key", "")),
    ]

    for key, label, module in SOURCE_ORDER:
        settings = sources.get(key, {})
        enabled = bool(settings.get("enabled", False))
        entry = {
            "label": label,
            "status": "pending" if enabled else "disabled",
            "count": 0,
            "error": None,
        }
        report[key] = entry

        if not enabled:
            continue

        if key == "adzuna":
            app_id = str(settings.get("app_id", "")).strip()
            app_key = str(settings.get("app_key", "")).strip()
            if not app_id or not app_key:
                message = "API credentials are not configured."
                entry["status"] = "skipped"
                entry["error"] = message
                warnings.append("Adzuna is enabled but its API credentials are missing.")
                _emit(
                    on_event,
                    "source_skipped",
                    key,
                    label=label,
                    reason=message,
                )
                continue

        limit = max(1, min(500, int(settings.get("limit", 30))))
        _emit(on_event, "source_start", key, label=label, limit=limit)

        try:
            if key == "linkedin":
                jobs = linkedin_api.fetch_jobs(profile, limit=limit)
            elif key == "wellfound":
                jobs = wellfound_api.fetch_jobs(profile, limit=limit)
            elif key == "workable":
                jobs = workable_api.fetch_jobs(profile, limit=limit)
            elif key == "weworkremotely":
                jobs = weworkremotely_api.fetch_jobs(profile, limit=limit)
            elif key == "jobicy":
                jobs = jobicy_api.fetch_jobs(profile, limit=limit)
            elif key == "simplify_newgrad":
                jobs = simplify_api.fetch_newgrad_jobs(profile, limit=limit)
            elif key == "simplify_internships":
                jobs = simplify_api.fetch_internship_jobs(profile, limit=limit)
            elif key == "remoteok":
                jobs = remoteok_api.fetch_jobs(profile, limit=limit)
            elif key in _COMPANY_LIST_KEYS:
                jobs = module.fetch_jobs(
                    profile,
                    companies=company_lists.get(key),
                    limit=limit,
                )
            elif key == "adzuna":
                jobs = adzuna_api.fetch_jobs(
                    profile,
                    app_id=str(settings.get("app_id", "")).strip(),
                    app_key=str(settings.get("app_key", "")).strip(),
                    country_code=str(settings.get("country_code", "us")).strip().lower(),
                    limit=limit,
                )
            else:  # pragma: no cover - defensive; SOURCE_ORDER is fixed
                jobs = []
        except Exception as exc:
            message = _sanitize(f"{type(exc).__name__}: {exc}", secrets)
            log.exception("Job source %s failed", key)
            entry["status"] = "error"
            entry["error"] = message
            warnings.append(f"{label} failed: {message}")
            _emit(on_event, "source_done", key, label=label, count=0, error=message)
            continue

        jobs = jobs or []
        entry["status"] = "ok"
        entry["count"] = len(jobs)
        all_jobs.extend(jobs)
        _emit(on_event, "source_done", key, label=label, count=len(jobs), error=None)

    return all_jobs, report, warnings
