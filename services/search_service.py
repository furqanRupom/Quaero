"""Background search runner and local result persistence.

Only one search runs at a time. The HTTP layer starts a daemon thread and polls
the state exposed by :class:`SearchManager`; the browser therefore stays
responsive while network requests to the job boards are in flight.

Completed runs are stored in SQLite through :mod:`services.database`, so the
latest results survive a failed run, a restart, or a cleared browser session.
Only the live progress state remains a small JSON file.
"""

from __future__ import annotations

import copy
import hashlib
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

from matcher import deduplicate_jobs, filter_and_score_jobs
from services import config_service, database
from services.job_fetcher import fetch_all_jobs
from services.storage import read_json, write_json_atomic

log = logging.getLogger(__name__)

RESULTS_PATH = config_service.DATA_DIR / "search_results.json"
STATE_PATH = config_service.DATA_DIR / "search_state.json"

STAT_KEYS = (
    "raw_jobs",
    "unique_jobs",
    "matched_jobs",
    "near_misses",
    "rejected_jobs",
    "sources_enabled",
    "sources_succeeded",
    "sources_failed",
    "sources_skipped",
)


class SearchInProgress(RuntimeError):
    """Raised when a second search is started before the first one finishes."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _empty_results() -> dict:
    return {
        "version": 1,
        "run": None,
        "jobs": [],
        "stats": {key: 0 for key in STAT_KEYS},
        "rejection_log": {},
        "near_misses": [],
        "sources": {},
    }


def _idle_state() -> dict:
    return {
        "status": "idle",
        "phase": "Ready",
        "progress": 0,
        "run_id": None,
        "started_at": None,
        "finished_at": None,
        "duration_seconds": None,
        "error": None,
        "warnings": [],
        "stats": {key: 0 for key in STAT_KEYS},
        "sources": {},
    }


def _source_slots(source_settings: dict) -> dict[str, dict]:
    slots = {}
    for key in config_service.SOURCE_KEYS:
        enabled = bool(source_settings.get(key, {}).get("enabled", False))
        slots[key] = {
            "label": config_service.SOURCE_LABELS.get(key, key.title()),
            "status": "pending" if enabled else "disabled",
            "count": 0,
            "error": None,
        }
    return slots


def _is_http_url(value: str) -> bool:
    try:
        parsed = urlparse(value or "")
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _job_id(job: dict) -> str:
    raw = "|".join(
        [
            str(job.get("title", "")),
            str(job.get("company", "")),
            str(job.get("url", "")),
            str(job.get("source", "")),
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def public_job(job: dict) -> dict:
    """Trim an internal job dict down to the fields the browser needs."""
    url = str(job.get("url", "") or "")
    source = str(job.get("source", "") or "Unknown source")
    return {
        "id": _job_id(job),
        "title": str(job.get("title", "") or "Untitled role"),
        "company": str(job.get("company", "") or "Unknown company"),
        "location": str(job.get("location", "") or "Location not listed"),
        "job_type": str(job.get("job_type", "") or "unknown"),
        "work_mode": str(job.get("work_mode", "") or "unknown"),
        "url": url if _is_http_url(url) else "",
        "source": source,
        "source_group": source.split(" (")[0].strip(),
        "posted_date": str(job.get("posted_date", "") or ""),
        "match_score": int(job.get("match_score", 0) or 0),
        "matched_skills": list(job.get("matched_skills", []) or []),
        "match_summary": str(job.get("match_summary", "") or ""),
        "score_breakdown": dict(job.get("score_breakdown", {}) or {}),
    }


def _sanitize_config_error(message: str, cfg: dict) -> str:
    text = str(message)
    adzuna = cfg.get("sources", {}).get("adzuna", {})
    for secret in (adzuna.get("app_id", ""), adzuna.get("app_key", "")):
        if secret:
            text = text.replace(str(secret), "***")
    return text


class SearchManager:
    """Owns the search thread, its current state, and the last good results."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        try:
            database.init_db()
            database.migrate_json_results(RESULTS_PATH)
        except Exception:  # pragma: no cover - depends on the local filesystem
            log.exception("Could not initialize the search history database")
        self._results = self._load_results()
        self._state = self._load_state()
        if self._state.get("status") == "running":
            # A previous process stopped before it could finish. Keep the last
            # good results on disk but make the interrupted state explicit.
            self._state.update(
                {
                    "status": "failed",
                    "phase": "Search interrupted",
                    "finished_at": _now(),
                    "error": "The server restarted before the search finished. Start a new search to try again.",
                }
            )
            self._persist_state()

    # ------------------------------------------------------------------
    # Loading and persistence
    # ------------------------------------------------------------------

    def _load_results(self) -> dict:
        try:
            data = database.get_latest_run()
        except Exception:  # pragma: no cover - depends on the local filesystem
            log.exception("Could not read search history from SQLite")
            # Last-resort fallback so an unreadable database does not hide the
            # results that are still sitting in the legacy JSON snapshot.
            legacy = read_json(RESULTS_PATH)
            if isinstance(legacy, dict) and isinstance(legacy.get("jobs"), list):
                base = _empty_results()
                base.update(legacy)
                return base
            return _empty_results()

        if isinstance(data, dict):
            base = _empty_results()
            base.update(data)
            return base

        # An empty database is authoritative once migration has completed or
        # the user deliberately cleared the history. Before that, keep serving
        # the legacy snapshot so a failed import does not hide saved results.
        if not database.json_migration_done():
            legacy = read_json(RESULTS_PATH)
            if isinstance(legacy, dict) and isinstance(legacy.get("jobs"), list):
                base = _empty_results()
                base.update(legacy)
                return base
        return _empty_results()

    def _load_state(self) -> dict:
        data = read_json(STATE_PATH)
        if isinstance(data, dict) and data.get("status") in {
            "idle",
            "running",
            "completed",
            "failed",
        }:
            state = _idle_state()
            state.update(data)
            if not isinstance(state.get("sources"), dict):
                state["sources"] = {}
            if not isinstance(state.get("stats"), dict):
                state["stats"] = {key: 0 for key in STAT_KEYS}
            return state

        run = self._results.get("run")
        if run:
            return {
                **_idle_state(),
                "status": "completed",
                "phase": "Completed",
                "progress": 100,
                "run_id": run.get("id"),
                "started_at": run.get("started_at"),
                "finished_at": run.get("finished_at"),
                "duration_seconds": run.get("duration_seconds"),
                "stats": dict(self._results.get("stats") or {}),
                "sources": copy.deepcopy(self._results.get("sources") or {}),
            }
        return _idle_state()

    def _persist_state(self) -> None:
        try:
            write_json_atomic(STATE_PATH, self._state)
        except OSError:
            log.exception("Could not persist search state")

    def _change(self, run_id: str, **changes) -> None:
        with self._lock:
            if self._state.get("run_id") != run_id:
                return
            self._state.update(changes)
            self._persist_state()

    def _change_source(self, run_id: str, key: str, **changes) -> None:
        with self._lock:
            if self._state.get("run_id") != run_id:
                return
            slot = self._state["sources"].setdefault(
                key,
                {
                    "label": config_service.SOURCE_LABELS.get(key, key.title()),
                    "status": "pending",
                    "count": 0,
                    "error": None,
                },
            )
            slot.update(changes)
            self._persist_state()

    # ------------------------------------------------------------------
    # Public reads
    # ------------------------------------------------------------------

    def get_state(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._state)

    def get_results(self, run_id: str | None = None) -> dict | None:
        """Return the latest results, or one saved run when ``run_id`` is set."""
        if run_id:
            try:
                payload = database.get_run(run_id)
            except Exception:
                log.exception("Could not read saved search %s", run_id)
                raise
            if payload is None:
                return None
            payload["search"] = self.get_state()
            return payload

        with self._lock:
            payload = copy.deepcopy(self._results)
            payload["search"] = copy.deepcopy(self._state)
            return payload

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def start(self) -> dict:
        with self._lock:
            if self._state.get("status") == "running" or (
                self._thread is not None and self._thread.is_alive()
            ):
                raise SearchInProgress("A search is already running.")

            cfg = config_service.get_effective_config()
            profile = config_service.build_profile(cfg)
            sources = cfg["sources"]
            enabled = [key for key in config_service.SOURCE_KEYS if sources[key]["enabled"]]

            if not enabled:
                raise ValueError("Enable at least one job source before starting a search.")
            if not profile["target_titles"]:
                raise ValueError("Add at least one target job title before starting a search.")
            if not profile["target_skills"]:
                raise ValueError("Add at least one technical skill before starting a search.")

            adzuna = sources["adzuna"]
            if enabled == ["adzuna"] and not (
                adzuna.get("app_id") and adzuna.get("app_key")
            ):
                raise ValueError(
                    "Adzuna is the only enabled source but its API credentials are missing."
                )

            run_id = uuid.uuid4().hex
            started_at = _now()
            self._state = {
                **_idle_state(),
                "status": "running",
                "phase": "Preparing search",
                "progress": 2,
                "run_id": run_id,
                "started_at": started_at,
                "stats": {
                    **_idle_state()["stats"],
                    "sources_enabled": len(enabled),
                },
                "sources": _source_slots(sources),
            }
            self._persist_state()

            thread = threading.Thread(
                target=self._run,
                args=(cfg, run_id, started_at, time.monotonic()),
                name="quaero-search",
                daemon=True,
            )
            self._thread = thread

        thread.start()
        return self.get_state()

    def clear_results(self) -> None:
        with self._lock:
            if self._state.get("status") == "running" or (
                self._thread is not None and self._thread.is_alive()
            ):
                raise SearchInProgress("Wait for the running search to finish first.")
            database.clear_runs()
            # A cleared history must not be re-imported from the legacy JSON
            # snapshot on the next restart.
            database.mark_json_migrated()
            self._results = _empty_results()
            self._state = _idle_state()
            self._persist_state()

    # ------------------------------------------------------------------
    # Worker
    # ------------------------------------------------------------------

    def _run(self, cfg: dict, run_id: str, started_at: str, started_monotonic: float) -> None:
        warnings: list[str] = []
        try:
            profile = config_service.build_profile(cfg)
            sources = cfg["sources"]
            company_lists = cfg["company_lists"]
            enabled = [key for key in config_service.SOURCE_KEYS if sources[key]["enabled"]]
            positions = {key: index for index, key in enumerate(enabled)}
            total_enabled = max(1, len(enabled))

            def progress_for(key: str) -> float:
                return 5 + 70 * ((positions.get(key, 0) + 1) / total_enabled)

            def on_event(event: str, key: str, data: dict) -> None:
                label = data.get("label") or config_service.SOURCE_LABELS.get(
                    key, key.title()
                )
                if event == "source_start":
                    self._change_source(run_id, key, status="running", error=None)
                    self._change(
                        run_id,
                        phase=f"Fetching {label}",
                        progress=max(5, int(5 + 70 * positions.get(key, 0) / total_enabled)),
                    )
                elif event == "source_done":
                    error = data.get("error")
                    self._change_source(
                        run_id,
                        key,
                        status="error" if error else "ok",
                        count=int(data.get("count", 0) or 0),
                        error=error,
                    )
                    self._change(run_id, progress=min(75, int(progress_for(key))))
                elif event == "source_skipped":
                    reason = data.get("reason") or "Skipped"
                    self._change_source(
                        run_id, key, status="skipped", count=0, error=reason
                    )
                    self._change(run_id, progress=min(75, int(progress_for(key))))

            self._change(
                run_id,
                phase="Contacting job sources",
                progress=5,
            )
            raw_jobs, source_report, fetch_warnings = fetch_all_jobs(
                profile,
                sources,
                company_lists=company_lists,
                on_event=on_event,
            )
            warnings.extend(fetch_warnings)

            stats = dict(self._state.get("stats") or {})
            stats.update(
                {
                    "raw_jobs": len(raw_jobs),
                    "sources_enabled": len(enabled),
                    "sources_succeeded": sum(
                        1 for item in source_report.values() if item["status"] == "ok"
                    ),
                    "sources_failed": sum(
                        1 for item in source_report.values() if item["status"] == "error"
                    ),
                    "sources_skipped": sum(
                        1 for item in source_report.values() if item["status"] == "skipped"
                    ),
                }
            )
            if not raw_jobs:
                warnings.append("No listings were returned by the enabled job sources.")

            self._change(
                run_id,
                phase="Removing duplicate listings",
                progress=78,
                sources=copy.deepcopy(source_report),
                stats=stats,
                warnings=list(warnings),
            )

            unique_jobs = deduplicate_jobs(raw_jobs)
            stats["unique_jobs"] = len(unique_jobs)
            self._change(
                run_id,
                phase="Scoring matches",
                progress=86,
                stats=dict(stats),
                warnings=list(warnings),
            )

            rejection_log: dict[str, int] = {}
            near_misses: list[dict] = []
            matched = filter_and_score_jobs(
                unique_jobs,
                profile,
                max_years_by_level=cfg["guardrails"]["max_years_by_level"],
                senior_exclusion_phrases=cfg["guardrails"]["senior_exclusion_phrases"],
                score_weights=cfg["scoring"]["weights"],
                min_score=cfg["scoring"]["min_match_score"],
                rejection_log=rejection_log,
                near_miss_collector=near_misses,
                skill_match_target=cfg["scoring"]["skill_match_target"],
                max_posting_age_days=cfg["guardrails"]["max_posting_age_days"],
                min_skills_pct=cfg["scoring"]["min_skills_pct"],
                min_title_pct=cfg["scoring"]["min_title_pct"],
            )

            if not matched:
                warnings.append(
                    "No listings passed the current filters and score thresholds."
                )

            jobs = [public_job(job) for job in matched]
            near_misses.sort(key=lambda item: item.get("match_score", 0), reverse=True)
            near_misses_public = [public_job(job) for job in near_misses[:12]]

            finished_at = _now()
            duration = round(time.monotonic() - started_monotonic, 2)
            stats.update(
                {
                    "matched_jobs": len(jobs),
                    "near_misses": len(near_misses),
                    "rejected_jobs": max(0, len(unique_jobs) - len(matched)),
                }
            )

            run = {
                "id": run_id,
                "started_at": started_at,
                "finished_at": finished_at,
                "duration_seconds": duration,
                "profile": {
                    "role_title": profile["role_title"],
                    "proficiency_level": profile["proficiency_level"],
                    "work_preferences": list(profile["work_preferences"]),
                    "locations": list(profile["locations"]),
                    "target_titles": list(profile["target_titles"]),
                    "target_skills": list(profile["target_skills"]),
                    "target_job_types": list(profile["target_job_types"]),
                    "skill_count": len(profile["target_skills"]),
                },
            }
            results = {
                "version": 1,
                "run": run,
                "jobs": jobs,
                "stats": dict(stats),
                "rejection_log": dict(rejection_log),
                "near_misses": near_misses_public,
                "sources": copy.deepcopy(source_report),
            }

            self._change(run_id, phase="Saving results", progress=95)
            try:
                database.save_run(results)
            except Exception:  # pragma: no cover - depends on the local filesystem
                log.exception("Could not save search results to SQLite")
                warnings.append(
                    "The search finished, but its results could not be saved to "
                    "the search history database."
                )
            with self._lock:
                self._results = results

            self._change(
                run_id,
                status="completed",
                phase="Search complete",
                progress=100,
                finished_at=finished_at,
                duration_seconds=duration,
                stats=dict(stats),
                sources=copy.deepcopy(source_report),
                warnings=list(warnings),
                error=None,
            )
            log.info(
                "Search finished: %s raw, %s unique, %s matched in %.2fs",
                stats["raw_jobs"],
                stats["unique_jobs"],
                stats["matched_jobs"],
                duration,
            )
        except Exception as exc:  # pragma: no cover - exercised via API failures
            message = _sanitize_config_error(f"{type(exc).__name__}: {exc}", cfg)
            log.exception("Search failed")
            duration = round(time.monotonic() - started_monotonic, 2)
            self._change(
                run_id,
                status="failed",
                phase="Search failed",
                finished_at=_now(),
                duration_seconds=duration,
                error=message,
                warnings=list(warnings),
            )
        finally:
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
