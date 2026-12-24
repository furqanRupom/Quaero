"""One-off US searches for the local CLI. The dashboard never receives the key."""

from __future__ import annotations

from urllib.parse import urlparse

import requests

from job_sources.adzuna_api import _infer_job_type

BASE = "https://api.thejobsapi.com/v1"
TYPES = {
    "FULL_TIME": "full-time",
    "PART_TIME": "part-time",
    "CONTRACTOR": "contract",
    "INTERN": "internship",
}


def normalize(row: dict, sample: bool) -> dict | None:
    if not isinstance(row, dict) or row.get("country", "US") != "US":
        return None
    if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("title", "organization", "url")):
        return None
    try:
        url = urlparse(row["url"])
    except ValueError:
        return None
    if url.scheme != "https" or not url.hostname or not isinstance(row.get("locations"), list):
        return None
    places = [
        p["label"] for p in row["locations"]
        if isinstance(p, dict) and p.get("country") == "US" and isinstance(p.get("label"), str)
    ]
    if not places:
        return None
    types = row.get("employment_types")
    kind = next((t for t in TYPES if t in types), None) if isinstance(types, list) else None
    mode = row.get("work_arrangement")
    if mode in ("on_site", "onsite"):
        mode = "on-site"
    if mode not in ("remote", "hybrid", "on-site"):
        mode = "remote" if row.get("remote") is True else "unknown"
    return {
        "title": row["title"].strip(),
        "company": row["organization"].strip(),
        "location": "; ".join(places),
        "job_type": TYPES[kind] if kind else _infer_job_type(row["title"]),
        "work_mode": mode,
        "description": str(row.get("description_text") or ""),
        "url": row["url"],
        "source": "The Jobs API (US sample)" if sample else "The Jobs API",
        "posted_date": str(row.get("posted_at") or ""),
    }


def fetch_jobs(role: str, sample: bool, api_key: str = "") -> list:
    if not sample and not api_key.strip():
        raise ValueError("Set THEJOBSAPI_KEY in your shell for account searches.")
    path = "/demo/jobs" if sample else "/jobs"
    params = {} if sample else {"country": "US", "title": role, "description": "text"}
    headers = {} if sample else {"Authorization": f"Bearer {api_key.strip()}"}
    jobs = []
    cursors = set()
    remaining = 500 if sample else 30
    for _ in range(5 if sample else 1):
        params["limit"] = min(100, remaining)
        try:
            response = requests.get(BASE + path, params=params.copy(), headers=headers,
                                    timeout=15, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError(f"The Jobs API returned HTTP {response.status_code}.")
            page = response.json()
        except requests.RequestException:
            raise ValueError("Could not read The Jobs API response.") from None
        if not isinstance(page, dict) or not isinstance(page.get("jobs"), list):
            raise ValueError("The Jobs API returned an invalid jobs list.")
        if sample and not cursors and isinstance(page.get("sample"), dict):
            size = page["sample"].get("size")
            if isinstance(size, int) and size > 0:
                remaining = min(remaining, size)
        rows = page["jobs"][:min(100, remaining)]
        jobs.extend(job for row in rows if (job := normalize(row, sample)))
        remaining -= len(rows)
        cursor = page.get("next_cursor")
        if remaining <= 0 or not isinstance(cursor, str) or not cursor or cursor in cursors:
            break
        cursors.add(cursor)
        params["cursor"] = cursor
    return jobs
