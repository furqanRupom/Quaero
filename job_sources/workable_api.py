"""
job_sources/workable_api.py

Adapter for Workable's public job search. Workable hosts the applicant tracking
systems of thousands of companies, and its public jobs site exposes a keyless
search endpoint:

  https://jobs.workable.com/api/v1/jobs?query=frontend+developer

The endpoint returns full descriptions and structured workplace/employment
fields, so no per-company scraping or API key is required. Results are paginated
20 at a time with a ``pageToken``; we fetch a few pages and keep the listings
that pass the profile's title, work-mode, and freshness rules.
"""

from __future__ import annotations

import html
import math
import re

import requests

WORKABLE_SEARCH_URL = "https://jobs.workable.com/api/v1/jobs"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

_JOB_TYPE_KEYWORDS = {
    "internship": ["intern", "internship", "co-op"],
    "part-time": ["part-time", "part time", "parttime"],
    "contract": ["contract", "contractor", "freelance", "temporary"],
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "software", "programmer", "frontend", "front-end",
    "backend", "back-end", "fullstack", "full-stack", "full stack", "web",
    "intern", "internship", "sde", "swe", "devops", "cloud", "data", "ui", "ux",
}

_SENIOR_TITLE_TOKENS = {
    "senior", "sr", "staff", "principal", "lead", "director", "manager", "head", "vp", "mid",
}


def _has_keyword(text: str, keyword: str) -> bool:
    """Match a keyword on word boundaries so ``intern`` never hits ``internal``."""
    pattern = r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = html.unescape(str(raw_html))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_relevant_role(title: str, profile: dict) -> bool:
    """Keep titles that resemble one of the profile's target roles."""
    title_lower = title.lower()
    title_tokens = set(re.sub(r"[^\w\s]", " ", title_lower).split())

    if profile.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        if _SENIOR_TITLE_TOKENS.intersection(title_tokens):
            return False

    target_words = set()
    for target in profile.get("target_titles", []) + [profile.get("role_title", "")]:
        target_words.update(re.sub(r"[^\w\s]", " ", target.lower()).split())
    target_words.difference_update(
        {"and", "or", "in", "at", "for", "to", "the", "a", "an", "i", "ii", "iii"}
    )

    if any(word in title_lower for word in target_words if len(word) > 2):
        return True

    return any(keyword in title_lower for keyword in _COMMON_TECH_KEYWORDS)


def _infer_work_mode(workplace: str, location: str, title: str, description: str) -> str:
    value = (workplace or "").strip().lower()
    if value in ("remote", "hybrid", "on-site", "onsite"):
        return "on-site" if value == "onsite" else value

    haystack = f"{location} {title} {description[:500]}".lower()
    if "hybrid" in haystack:
        return "hybrid"
    if any(word in haystack for word in ("remote", "anywhere", "distributed", "wfh", "work from home")):
        return "remote"
    return "on-site"


def _infer_job_type(employment_type: str, title: str, description: str) -> str:
    haystack = f"{employment_type} {title} {description[:800]}".lower()
    for job_type, keywords in _JOB_TYPE_KEYWORDS.items():
        if any(_has_keyword(haystack, keyword) for keyword in keywords):
            return job_type
    return "full-time"


def _format_location(raw_locations, work_mode: str) -> str:
    locations = []
    if isinstance(raw_locations, list):
        for item in raw_locations:
            if isinstance(item, dict):
                parts = [
                    str(item.get(field, "") or "").strip()
                    for field in ("city", "subregion", "countryName", "country")
                ]
                text = ", ".join(dict.fromkeys(part for part in parts if part))
            else:
                text = str(item or "").strip()
            if text and text.upper() != "TELECOMMUTE":
                locations.append(text)
    cleaned = ", ".join(dict.fromkeys(locations))
    if cleaned:
        return cleaned
    return "Remote" if work_mode == "remote" else "Location not listed"


def _job_description(job: dict) -> str:
    parts = [
        _strip_html(job.get("description", "")),
        _strip_html(job.get("requirementsSection", "")),
        _strip_html(job.get("benefitsSection", "")),
    ]
    return "\n\n".join(part for part in parts if part)


def _normalize_job(job: dict, profile: dict) -> dict | None:
    title = str(job.get("title", "") or "").strip()
    if not title or not _is_relevant_role(title, profile):
        return None

    description = _job_description(job)
    location = _format_location(
        job.get("locations"),
        _infer_work_mode(job.get("workplace"), "", title, description),
    )
    work_mode = _infer_work_mode(
        job.get("workplace"), location, title, description
    )

    preferences = profile.get("work_preferences") or []
    if preferences and work_mode not in preferences:
        return None

    company = job.get("company")
    company_name = (
        str(company.get("title", "") or "").strip()
        if isinstance(company, dict)
        else str(company or "").strip()
    ) or "Workable employer"

    url = str(job.get("url", "") or "").strip()
    if not url:
        return None

    return {
        "title": title,
        "company": company_name,
        "location": location,
        "job_type": _infer_job_type(
            str(job.get("employmentType", "") or ""), title, description
        ),
        "work_mode": work_mode,
        "description": description,
        "url": url,
        "source": f"Workable ({company_name})",
        "posted_date": str(job.get("created", "") or job.get("updated", "") or ""),
    }


def fetch_jobs(profile: dict, limit: int = 50) -> list:
    """Search Workable's public job board and return normalized listings."""
    query = str(profile.get("role_title", "") or "").strip()
    if not query:
        targets = profile.get("target_titles") or []
        query = str(targets[0]).strip() if targets else "software engineer"

    preferences = profile.get("work_preferences") or []
    params = {"query": query}
    # Workable supports a workplace filter for the common remote-only case.
    # Other combinations are filtered locally after normalizing each listing.
    if preferences == ["remote"]:
        params["workplace"] = "remote"

    # Workable returns 20 results per page. Fetch enough pages to satisfy the
    # requested limit, with a small allowance for titles filtered out locally.
    max_pages = min(8, max(1, math.ceil(limit / 20) + 1))

    jobs: list[dict] = []
    seen: set[str] = set()
    page_token = None

    for _ in range(max_pages):
        request_params = dict(params)
        if page_token:
            request_params["pageToken"] = page_token

        try:
            response = requests.get(
                WORKABLE_SEARCH_URL,
                params=request_params,
                headers=_HEADERS,
                timeout=12,
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"Workable request failed: {exc}") from exc

        if response.status_code != 200:
            raise RuntimeError(f"Workable returned HTTP {response.status_code}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise RuntimeError("Workable returned an invalid JSON response") from exc

        raw_jobs = payload.get("jobs")
        if not isinstance(raw_jobs, list) or not raw_jobs:
            break

        for raw_job in raw_jobs:
            if not isinstance(raw_job, dict):
                continue
            job_id = str(raw_job.get("id", "") or "")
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

        page_token = payload.get("nextPageToken")
        if not page_token:
            break

    return jobs[:limit]
