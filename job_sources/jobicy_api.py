"""
job_sources/jobicy_api.py

Adapter for Jobicy's public remote-jobs API. Jobicy is a curated remote-only
board with a keyless JSON feed and per-tag filtering:

  https://jobicy.com/api/jobs?tag=frontend&count=100

Each listing includes a full description, geography, employment type, and
seniority metadata. We use the profile's role to pick a tag when possible, then
filter locally so only titles that fit the profile survive.
"""

from __future__ import annotations

import html
import re

import requests

JOBICY_API_URL = "https://jobicy.com/api/jobs"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

_JOB_TYPE_MAP = {
    "full-time": "full-time",
    "full_time": "full-time",
    "fulltime": "full-time",
    "part-time": "part-time",
    "part_time": "part-time",
    "parttime": "part-time",
    "contract": "contract",
    "contractor": "contract",
    "freelance": "contract",
    "temporary": "contract",
    "internship": "internship",
    "intern": "internship",
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "software", "programmer", "frontend", "front-end",
    "backend", "back-end", "fullstack", "full-stack", "full stack", "web",
    "intern", "internship", "sde", "swe", "devops", "cloud", "data", "ui", "ux",
}

_SENIOR_TITLE_TOKENS = {
    "senior", "sr", "staff", "principal", "lead", "director", "manager", "head", "vp", "mid",
}

_SENIOR_LEVEL_SLUGS = {
    "senior", "staff", "principal", "lead", "director", "executive", "manager", "head",
}


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = html.unescape(str(raw_html))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _clean(value) -> str:
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return " ".join(str(value or "").split()).strip()


def _has_keyword(text: str, keyword: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def _is_relevant_role(title: str, profile: dict) -> bool:
    title_lower = title.lower()
    title_tokens = set(re.sub(r"[^\w\s]", " ", title_lower).split())

    if profile.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        if _SENIOR_TITLE_TOKENS.intersection(title_tokens):
            return False

    target_words = set()
    for target in profile.get("target_titles", []) + [profile.get("role_title", "")]:
        target_words.update(re.sub(r"[^\w\s]", " ", str(target).lower()).split())
    target_words.difference_update(
        {"and", "or", "in", "at", "for", "to", "the", "a", "an", "i", "ii", "iii"}
    )

    if any(word in title_lower for word in target_words if len(word) > 2):
        return True

    return any(keyword in title_lower for keyword in _COMMON_TECH_KEYWORDS)


def _tag_for_profile(profile: dict) -> str:
    haystack = " ".join(
        [str(profile.get("role_title", ""))] + list(profile.get("target_titles", []))
    ).lower()
    if any(word in haystack for word in ("frontend", "front-end", "front end", "react")):
        return "frontend"
    if any(word in haystack for word in ("backend", "back-end", "back end", "node")):
        return "backend"
    if any(word in haystack for word in ("full stack", "full-stack", "fullstack")):
        return "fullstack"
    if any(
        word in haystack
        for word in ("devops", "sre", "sysadmin", "cloud", "infrastructure")
    ):
        return "devops"
    if any(word in haystack for word in ("python", "django", "flask")):
        return "python"
    if any(word in haystack for word in ("javascript", "typescript")):
        return "javascript"
    if any(word in haystack for word in ("designer", "design", "ux", "ui ")):
        return "design"
    return ""


def _as_list(value) -> list:
    if isinstance(value, (list, tuple)):
        return list(value)
    if value in (None, ""):
        return []
    return [value]


def _infer_job_type(job: dict, title: str, description: str) -> str:
    for slug in _as_list(job.get("jobTypeSlugs")):
        mapped = _JOB_TYPE_MAP.get(str(slug).strip().lower())
        if mapped:
            return mapped
    for value in _as_list(job.get("jobType")):
        mapped = _JOB_TYPE_MAP.get(str(value).strip().lower())
        if mapped:
            return mapped
    haystack = f"{title} {description[:600]}".lower()
    for keyword, mapped in (
        ("internship", "internship"),
        ("part-time", "part-time"),
        ("contract", "contract"),
    ):
        if _has_keyword(haystack, keyword):
            return mapped
    return "full-time"


def _normalize_job(job: dict, profile: dict) -> dict | None:
    title = _clean(job.get("jobTitle"))
    if not title or not _is_relevant_role(title, profile):
        return None

    if profile.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        level_slugs = {
            str(slug).lower() for slug in _as_list(job.get("jobLevelSlugs"))
        }
        if _SENIOR_LEVEL_SLUGS.intersection(level_slugs):
            return None

    description = _strip_html(job.get("jobDescription")) or _strip_html(
        job.get("jobExcerpt")
    )
    url = _clean(job.get("url"))
    if not url.startswith("http"):
        return None

    return {
        "title": title,
        "company": _clean(job.get("companyName")) or "Jobicy employer",
        "location": _clean(job.get("jobGeo")) or "Remote",
        "job_type": _infer_job_type(job, title, description),
        "work_mode": "remote",
        "description": description,
        "url": url,
        "source": "Jobicy",
        "posted_date": _clean(job.get("pubDate")),
    }


def _request_page(tag: str, count: int, cursor: str | None) -> dict:
    params = {"count": count}
    if tag:
        params["tag"] = tag
    if cursor:
        params["cursor"] = cursor
    try:
        response = requests.get(
            JOBICY_API_URL, params=params, headers=_HEADERS, timeout=15
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Jobicy request failed: {exc}") from exc
    if response.status_code != 200:
        raise RuntimeError(f"Jobicy returned HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError("Jobicy returned an invalid JSON response") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise RuntimeError("Jobicy returned an unexpected response shape")
    return payload


def _collect(profile: dict, tag: str, limit: int) -> list[dict]:
    jobs: list[dict] = []
    seen: set[str] = set()
    cursor = None
    count = min(100, max(50, limit * 2))

    for _ in range(3):
        payload = _request_page(tag, count, cursor)
        raw_jobs = payload.get("jobs") or []
        for raw_job in raw_jobs:
            if not isinstance(raw_job, dict):
                continue
            job_id = _clean(raw_job.get("id"))
            if job_id and job_id in seen:
                continue
            normalized = _normalize_job(raw_job, profile)
            if normalized is None:
                continue
            if job_id:
                seen.add(job_id)
            jobs.append(normalized)
            if len(jobs) >= limit:
                return jobs[:limit]

        cursor = payload.get("nextCursor")
        if not cursor or not raw_jobs:
            break

    return jobs[:limit]


def fetch_jobs(profile: dict, limit: int = 30) -> list:
    """Read Jobicy's public API and return normalized remote listings."""
    if "remote" not in (profile.get("work_preferences") or ["remote"]):
        return []

    tag = _tag_for_profile(profile)
    jobs = _collect(profile, tag, limit)
    if not jobs and tag:
        # A tag that no longer exists shouldn't silently disable the source.
        jobs = _collect(profile, "", limit)
    return jobs[:limit]
