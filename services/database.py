"""SQLite persistence for accounts and completed search runs.

Every account owns its settings file and its search runs. Each finished search
is stored once in ``search_runs`` with one row per matched or near-miss listing
in ``search_jobs``. The module opens a short-lived connection per operation
instead of sharing a global connection, so it is safe to call from Flask
requests and from background search threads at the same time.

SQLite is part of the Python standard library, so this adds no dependency.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from services import config_service
from services.storage import read_json

log = logging.getLogger(__name__)

DB_PATH = Path(
    os.environ.get("QUAERO_DB_PATH", config_service.DATA_DIR / "quaero.db")
).expanduser()

SCHEMA_VERSION = 2
JSON_MIGRATION_KEY = "results_json_migrated"

SCHEMA = """
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS search_runs (
    id TEXT PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    started_at TEXT,
    finished_at TEXT NOT NULL,
    duration_seconds REAL,
    role_title TEXT NOT NULL DEFAULT '',
    proficiency_level TEXT NOT NULL DEFAULT '',
    work_preferences TEXT NOT NULL DEFAULT '[]',
    locations TEXT NOT NULL DEFAULT '[]',
    target_titles TEXT NOT NULL DEFAULT '[]',
    target_skills TEXT NOT NULL DEFAULT '[]',
    target_job_types TEXT NOT NULL DEFAULT '[]',
    skill_count INTEGER NOT NULL DEFAULT 0,
    stats TEXT NOT NULL DEFAULT '{}',
    rejection_log TEXT NOT NULL DEFAULT '{}',
    sources TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS search_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES search_runs(id) ON DELETE CASCADE,
    job_key TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    job_type TEXT NOT NULL DEFAULT '',
    work_mode TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    source_group TEXT NOT NULL DEFAULT '',
    posted_date TEXT NOT NULL DEFAULT '',
    match_score INTEGER NOT NULL DEFAULT 0,
    matched_skills TEXT NOT NULL DEFAULT '[]',
    match_summary TEXT NOT NULL DEFAULT '',
    score_breakdown TEXT NOT NULL DEFAULT '{}',
    is_near_miss INTEGER NOT NULL DEFAULT 0,
    UNIQUE(run_id, job_key, is_near_miss)
);

CREATE INDEX IF NOT EXISTS idx_search_runs_finished
    ON search_runs(finished_at DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_search_jobs_run
    ON search_jobs(run_id, is_near_miss, match_score DESC);
"""

INSERT_RUN = """
INSERT INTO search_runs (
    id, user_id, started_at, finished_at, duration_seconds, role_title,
    proficiency_level, work_preferences, locations, target_titles,
    target_skills, target_job_types, skill_count, stats, rejection_log,
    sources, created_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
    user_id = excluded.user_id,
    started_at = excluded.started_at,
    finished_at = excluded.finished_at,
    duration_seconds = excluded.duration_seconds,
    role_title = excluded.role_title,
    proficiency_level = excluded.proficiency_level,
    work_preferences = excluded.work_preferences,
    locations = excluded.locations,
    target_titles = excluded.target_titles,
    target_skills = excluded.target_skills,
    target_job_types = excluded.target_job_types,
    skill_count = excluded.skill_count,
    stats = excluded.stats,
    rejection_log = excluded.rejection_log,
    sources = excluded.sources
"""

INSERT_JOB = """
INSERT OR REPLACE INTO search_jobs (
    run_id, job_key, title, company, location, job_type, work_mode, url,
    source, source_group, posted_date, match_score, matched_skills,
    match_summary, score_breakdown, is_near_miss
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    """Open one configured connection to the history database."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(DB_PATH), timeout=10.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


@contextmanager
def _connection() -> Iterator[sqlite3.Connection]:
    connection = connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _restrict_permissions() -> None:
    """Keep the local database private, like the JSON files it replaces."""
    for suffix in ("", "-wal", "-shm"):
        try:
            os.chmod(Path(f"{DB_PATH}{suffix}"), 0o600)
        except OSError:
            pass


def init_db() -> None:
    """Create the schema if needed and upgrade older history databases."""
    with _connection() as connection:
        connection.executescript(SCHEMA)
        # Databases created before accounts existed have no ``user_id`` column.
        # The column stays nullable so those rows can be claimed by the first
        # account instead of being deleted.
        columns = {
            str(row["name"])
            for row in connection.execute("PRAGMA table_info(search_runs)")
        }
        if "user_id" not in columns:
            connection.execute(
                "ALTER TABLE search_runs ADD COLUMN user_id INTEGER "
                "REFERENCES users(id) ON DELETE CASCADE"
            )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_runs_user_finished "
            "ON search_runs(user_id, finished_at DESC, created_at DESC)"
        )
        connection.execute(
            "INSERT INTO app_meta (key, value) VALUES ('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(SCHEMA_VERSION),),
        )
    _restrict_permissions()


def _dump(value: Any, fallback: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        return json.dumps(fallback, ensure_ascii=False, separators=(",", ":"))


def _decode(text: str, fallback: Any) -> Any:
    try:
        value = json.loads(text) if text else fallback
    except (TypeError, ValueError):
        return fallback
    return value if isinstance(value, type(fallback)) else fallback


def _get_meta(key: str) -> str | None:
    with _connection() as connection:
        row = connection.execute(
            "SELECT value FROM app_meta WHERE key = ?", (key,)
        ).fetchone()
    return str(row["value"]) if row else None


def _set_meta(key: str, value: str) -> None:
    with _connection() as connection:
        connection.execute(
            "INSERT INTO app_meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------


def count_users() -> int:
    with _connection() as connection:
        row = connection.execute("SELECT COUNT(*) FROM users").fetchone()
    return int(row[0]) if row else 0


def create_user(username: str, password_hash: str) -> dict:
    """Insert one account and return its public fields.

    Raises ``sqlite3.IntegrityError`` when the username is already taken.
    """
    created_at = _now()
    with _connection() as connection:
        cursor = connection.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, password_hash, created_at),
        )
        user_id = int(cursor.lastrowid)
    return {"id": user_id, "username": username, "created_at": created_at}


def get_user(user_id: int) -> dict | None:
    """Return public account fields without the password hash."""
    with _connection() as connection:
        row = connection.execute(
            "SELECT id, username, created_at FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return None
    return {
        "id": int(row["id"]),
        "username": row["username"],
        "created_at": row["created_at"],
    }


def get_user_by_username(username: str) -> dict | None:
    """Return an account including its password hash for authentication."""
    with _connection() as connection:
        row = connection.execute(
            "SELECT id, username, password_hash, created_at FROM users "
            "WHERE username = ? COLLATE NOCASE",
            (username,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": int(row["id"]),
        "username": row["username"],
        "password_hash": row["password_hash"],
        "created_at": row["created_at"],
    }


def claim_unowned_runs(user_id: int) -> int:
    """Attach runs saved before accounts existed to the first account."""
    with _connection() as connection:
        cursor = connection.execute(
            "UPDATE search_runs SET user_id = ? WHERE user_id IS NULL",
            (int(user_id),),
        )
        claimed = cursor.rowcount
    return max(0, claimed)


def _job_key(job: dict) -> str:
    key = str(job.get("id") or "").strip()
    if key:
        return key
    raw = "|".join(
        str(job.get(field, ""))
        for field in ("title", "company", "url", "source")
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _job_row(run_id: str, job: dict, is_near_miss: int) -> tuple:
    return (
        run_id,
        _job_key(job),
        str(job.get("title") or ""),
        str(job.get("company") or ""),
        str(job.get("location") or ""),
        str(job.get("job_type") or ""),
        str(job.get("work_mode") or ""),
        str(job.get("url") or ""),
        str(job.get("source") or ""),
        str(job.get("source_group") or ""),
        str(job.get("posted_date") or ""),
        int(job.get("match_score", 0) or 0),
        _dump(list(job.get("matched_skills") or []), []),
        str(job.get("match_summary") or ""),
        _dump(dict(job.get("score_breakdown") or {}), {}),
        is_near_miss,
    )


def _run_values(payload: dict, user_id: int) -> tuple:
    run = payload.get("run")
    if not isinstance(run, dict):
        raise ValueError("Search run metadata is missing.")
    run_id = str(run.get("id") or "").strip()
    if not run_id:
        raise ValueError("Search run is missing an id.")

    profile = run.get("profile") if isinstance(run.get("profile"), dict) else {}
    duration = run.get("duration_seconds")
    try:
        duration = float(duration) if duration is not None else None
    except (TypeError, ValueError):
        duration = None

    try:
        skill_count = int(profile.get("skill_count", 0) or 0)
    except (TypeError, ValueError):
        skill_count = 0

    return (
        run_id,
        int(user_id),
        str(run.get("started_at") or "") or None,
        str(run.get("finished_at") or "") or _now(),
        duration,
        str(profile.get("role_title") or ""),
        str(profile.get("proficiency_level") or ""),
        _dump(list(profile.get("work_preferences") or []), []),
        _dump(list(profile.get("locations") or []), []),
        _dump(list(profile.get("target_titles") or []), []),
        _dump(list(profile.get("target_skills") or []), []),
        _dump(list(profile.get("target_job_types") or []), []),
        skill_count,
        _dump(dict(payload.get("stats") or {}), {}),
        _dump(dict(payload.get("rejection_log") or {}), {}),
        _dump(dict(payload.get("sources") or {}), {}),
        _now(),
    )


def save_run(payload: dict, user_id: int) -> str:
    """Insert or replace one completed search and its listings for one account."""
    values = _run_values(payload, user_id)
    run_id = values[0]
    jobs = payload.get("jobs") if isinstance(payload.get("jobs"), list) else []
    near_misses = (
        payload.get("near_misses")
        if isinstance(payload.get("near_misses"), list)
        else []
    )

    rows = [_job_row(run_id, job, 0) for job in jobs if isinstance(job, dict)]
    rows.extend(
        _job_row(run_id, job, 1) for job in near_misses if isinstance(job, dict)
    )

    with _connection() as connection:
        connection.execute(INSERT_RUN, values)
        connection.execute("DELETE FROM search_jobs WHERE run_id = ?", (run_id,))
        connection.executemany(INSERT_JOB, rows)
    return run_id


def run_exists(run_id: str, user_id: int | None = None) -> bool:
    with _connection() as connection:
        if user_id is None:
            row = connection.execute(
                "SELECT 1 FROM search_runs WHERE id = ?", (run_id,)
            ).fetchone()
        else:
            row = connection.execute(
                "SELECT 1 FROM search_runs WHERE id = ? AND user_id = ?",
                (run_id, int(user_id)),
            ).fetchone()
    return row is not None


def _job_from_row(row: sqlite3.Row) -> dict:
    return {
        "id": row["job_key"],
        "title": row["title"],
        "company": row["company"],
        "location": row["location"],
        "job_type": row["job_type"],
        "work_mode": row["work_mode"],
        "url": row["url"],
        "source": row["source"],
        "source_group": row["source_group"],
        "posted_date": row["posted_date"],
        "match_score": int(row["match_score"]),
        "matched_skills": _decode(row["matched_skills"], []),
        "match_summary": row["match_summary"],
        "score_breakdown": _decode(row["score_breakdown"], {}),
    }


def _payload_from_row(connection: sqlite3.Connection, row: sqlite3.Row) -> dict:
    run_id = row["id"]
    jobs = connection.execute(
        "SELECT * FROM search_jobs WHERE run_id = ? AND is_near_miss = 0 "
        "ORDER BY match_score DESC, id ASC",
        (run_id,),
    ).fetchall()
    near_misses = connection.execute(
        "SELECT * FROM search_jobs WHERE run_id = ? AND is_near_miss = 1 "
        "ORDER BY match_score DESC, id ASC",
        (run_id,),
    ).fetchall()

    return {
        "version": 1,
        "run": {
            "id": run_id,
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "duration_seconds": row["duration_seconds"],
            "profile": {
                "role_title": row["role_title"],
                "proficiency_level": row["proficiency_level"],
                "work_preferences": _decode(row["work_preferences"], []),
                "locations": _decode(row["locations"], []),
                "target_titles": _decode(row["target_titles"], []),
                "target_skills": _decode(row["target_skills"], []),
                "target_job_types": _decode(row["target_job_types"], []),
                "skill_count": int(row["skill_count"]),
            },
        },
        "jobs": [_job_from_row(job) for job in jobs],
        "stats": _decode(row["stats"], {}),
        "rejection_log": _decode(row["rejection_log"], {}),
        "near_misses": [_job_from_row(job) for job in near_misses],
        "sources": _decode(row["sources"], {}),
    }


def get_run(run_id: str, user_id: int) -> dict | None:
    with _connection() as connection:
        row = connection.execute(
            "SELECT * FROM search_runs WHERE id = ? AND user_id = ?",
            (run_id, int(user_id)),
        ).fetchone()
        return _payload_from_row(connection, row) if row else None


def get_latest_run(user_id: int) -> dict | None:
    with _connection() as connection:
        row = connection.execute(
            "SELECT * FROM search_runs WHERE user_id = ? "
            "ORDER BY finished_at DESC, created_at DESC, id DESC LIMIT 1",
            (int(user_id),),
        ).fetchone()
        return _payload_from_row(connection, row) if row else None


def list_runs(user_id: int, limit: int = 20, offset: int = 0) -> list[dict]:
    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT
                r.id,
                r.started_at,
                r.finished_at,
                r.duration_seconds,
                r.role_title,
                r.proficiency_level,
                r.skill_count,
                (
                    SELECT COUNT(*) FROM search_jobs j
                    WHERE j.run_id = r.id AND j.is_near_miss = 0
                ) AS matched_jobs,
                (
                    SELECT COUNT(*) FROM search_jobs j
                    WHERE j.run_id = r.id AND j.is_near_miss = 1
                ) AS near_misses
            FROM search_runs r
            WHERE r.user_id = ?
            ORDER BY r.finished_at DESC, r.created_at DESC, r.id DESC
            LIMIT ? OFFSET ?
            """,
            (int(user_id), limit, offset),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "duration_seconds": row["duration_seconds"],
            "role_title": row["role_title"],
            "proficiency_level": row["proficiency_level"],
            "skill_count": int(row["skill_count"]),
            "matched_jobs": int(row["matched_jobs"]),
            "near_misses": int(row["near_misses"]),
        }
        for row in rows
    ]


def count_runs(user_id: int) -> int:
    with _connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM search_runs WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
    return int(row[0]) if row else 0


def delete_run(run_id: str, user_id: int) -> bool:
    with _connection() as connection:
        cursor = connection.execute(
            "DELETE FROM search_runs WHERE id = ? AND user_id = ?",
            (run_id, int(user_id)),
        )
        removed = cursor.rowcount > 0
    return removed


def clear_runs(user_id: int) -> int:
    with _connection() as connection:
        cursor = connection.execute(
            "DELETE FROM search_runs WHERE user_id = ?", (int(user_id),)
        )
        removed = cursor.rowcount
    return max(0, removed)


def mark_json_migrated(value: str = "cleared") -> None:
    _set_meta(JSON_MIGRATION_KEY, value)


def json_migration_done() -> bool:
    return bool(_get_meta(JSON_MIGRATION_KEY))


def migrate_json_results(path: Path, user_id: int) -> str | None:
    """Import the legacy ``search_results.json`` snapshot for one account.

    The original file is never modified or deleted. A marker in ``app_meta``
    ensures the same snapshot is imported only once.
    """
    if _get_meta(JSON_MIGRATION_KEY):
        return None

    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("run"), dict):
        return None

    run_id = str(data["run"].get("id") or "").strip()
    if not run_id:
        return None

    if not run_exists(run_id):
        save_run(data, user_id)
        log.info("Migrated search history from %s", path)
    mark_json_migrated(run_id)
    return run_id
