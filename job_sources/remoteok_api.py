"""
job_sources/remoteok_api.py

Adapter for Remote OK's public JSON API:

  https://remoteok.com/api

Remote OK is a curated remote-only board for tech roles. The API is keyless and
returns the latest 100 listings, each with a full description, tags, location,
salary range, and posting date. Their API terms ask sites to link back to the
Remote OK posting and credit Remote OK as the source, so listings keep the
``remoteok.com`` URL and are labelled ``RemoteOK``.

The feed is broad (marketing, sales, design, engineering), so the adapter filters
titles against the profile's target roles and, for early-career profiles, drops
titles that advertise seniority.
"""

from __future__ import annotations

import html
import re

import requests

REMOTEOK_API_URL = "https://remoteok.com/api"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "engineering", "software", "programmer",
    "frontend", "front-end", "front end", "backend", "back-end", "back end",
    "fullstack", "full-stack", "full stack", "web", "intern", "internship",
    "co-op", "sde", "swe", "devops", "cloud", "data", "ui", "ux", "qa",
    "python", "react", "node", "javascript", "typescript", "api",
    "machine learning", "artificial intelligence", "security",
}

_SENIOR_TITLE_TOKENS = {
    "senior", "sr", "staff", "principal", "lead", "director", "manager", "head",
    "vp", "chief", "mid",
}

_GENERIC_TARGET_WORDS = {
    "and", "or", "in", "at", "for", "to", "the", "a", "an", "i", "ii", "iii",
    "intern", "internship", "junior", "entry", "level", "new", "grad",
    "graduate", "associate", "development", "research", "analyst", "specialist",
    "representative", "sales", "marketing", "operations", "support",
    "consultant", "coordinator", "assistant", "full", "solutions",
}


def _clean(value) -> str:
    if isinstance(value, (list, tuple)):
        value = " ".join(str(item) for item in value if item)
    return " ".join(str(value or "").split()).strip()


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = html.unescape(str(raw_html))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_keyword(text: str, keyword: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def _is_relevant_role(title: str, profile: dict) -> bool:
    title_lower = title.lower()
    # Normalise separators so "Full-Stack" and "Full Stack" compare equally.
    title_search = re.sub(r"[-_/]", " ", title_lower)
    title_tokens = set(re.sub(r"[^\w\s]", " ", title_lower).split())

    if profile.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        if _SENIOR_TITLE_TOKENS.intersection(title_tokens):
            return False

    target_words: set[str] = set()
    for target in profile.get("target_titles", []) + [profile.get("role_title", "")]:
        target_words.update(re.sub(r"[^\w\s]", " ", str(target).lower()).split())
    target_words.difference_update(_GENERIC_TARGET_WORDS)

    if any(
        _has_keyword(title_search, word) for word in target_words if len(word) > 2
    ):
        return True

    return any(
        _has_keyword(title_search, re.sub(r"[-_/]", " ", keyword))
        for keyword in _COMMON_TECH_KEYWORDS
    )


def _infer_job_type(title: str, tags: list[str]) -> str:
    haystack = f"{title} {' '.join(tags)}".lower()
    for keyword in ("intern", "internship", "co-op"):
        if _has_keyword(haystack, keyword):
            return "internship"
    if _has_keyword(haystack, "part-time") or _has_keyword(haystack, "part time"):
        return "part-time"
    if _has_keyword(haystack, "contract") or _has_keyword(haystack, "contractor"):
        return "contract"
    return "full-time"


def _normalize_job(job: dict, profile: dict) -> dict | None:
    title = _clean(job.get("position"))
    if not title or not _is_relevant_role(title, profile):
        return None

    url = _clean(job.get("url"))
    if not url.startswith("http"):
        return None

    tags = [str(tag) for tag in (job.get("tags") or []) if tag]
    description = _strip_html(job.get("description"))

    # Remote OK reports the region rather than a city ("US Only", "Europe").
    location = _clean(job.get("location")) or "Remote"

    return {
        "title": title,
        "company": _clean(job.get("company")) or "Remote OK employer",
        "location": location,
        "job_type": _infer_job_type(title, tags),
        "work_mode": "remote",
        "description": description,
        "url": url,
        "source": "RemoteOK",
        "posted_date": _clean(job.get("date")),
        "tags": tags,
    }


def fetch_jobs(profile: dict, limit: int = 30) -> list:
    """Read Remote OK's public API and return normalized remote listings."""
    if "remote" not in (profile.get("work_preferences") or ["remote"]):
        return []

    try:
        response = requests.get(REMOTEOK_API_URL, headers=_HEADERS, timeout=20)
    except requests.RequestException as exc:
        raise RuntimeError(f"RemoteOK request failed: {exc}") from exc

    if response.status_code != 200:
        raise RuntimeError(f"RemoteOK returned HTTP {response.status_code}")

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("RemoteOK returned an invalid JSON response") from exc

    if not isinstance(payload, list):
        raise RuntimeError("RemoteOK returned an unexpected response shape")

    jobs: list[dict] = []
    seen: set[str] = set()
    for raw_job in payload:
        if not isinstance(raw_job, dict):
            continue
        # The first record is an API terms/metadata object with no position.
        if not raw_job.get("position"):
            continue
        job_id = _clean(raw_job.get("id") or raw_job.get("slug"))
        if job_id and job_id in seen:
            continue
        normalized = _normalize_job(raw_job, profile)
        if normalized is None:
            continue
        if job_id:
            seen.add(job_id)
        jobs.append(normalized)
        if len(jobs) >= limit:
            break

    return jobs[:limit]
