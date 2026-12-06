"""DOCX export used by the web dashboard."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from doc_writer import write_jobs_to_docx
from services import config_service

EXPORT_DIR = config_service.DATA_DIR / "exports"
EXPORT_PATH = EXPORT_DIR / "quaero_matched_jobs.docx"


def export_results(jobs: list[dict]) -> Path:
    """Write a clean DOCX snapshot of the given public job dicts."""
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = Path(write_jobs_to_docx(jobs, str(EXPORT_PATH), append=False))
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def download_name() -> str:
    return f"quaero-matched-jobs-{datetime.now().strftime('%Y-%m-%d')}.docx"
