"""
job_sources/lever_api.py
------------------------
Adapter for Lever Postings API.
Queries public Lever boards (https://api.lever.co/v0/postings/{company}?mode=json)
without requiring an API key.
"""

import datetime
import html
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

LEVER_ENDPOINT_TEMPLATE = "https://api.lever.co/v0/postings/{company}?mode=json"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
}

_JOB_TYPE_KEYWORDS = {
    "internship": ["intern", "internship", "co-op"],
    "part-time": ["part-time", "part time"],
    "contract": ["contract", "contractor", "freelance"],
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "software", "programmer", "frontend", "front-end",
    "backend", "back-end", "fullstack", "full-stack", "full stack", "web",
    "intern", "internship", "sde", "swe", "devops", "cloud", "data", "ui", "ux"
}


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = html.unescape(raw_html)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_relevant_role(title: str, profile: dict) -> bool:
    title_lower = title.lower()
    target_words = set()
    for t in profile.get("target_titles", []) + [profile.get("role_title", "")]:
        target_words.update(re.sub(r"[^\w\s]", " ", t.lower()).split())
    target_words.difference_update({"and", "or", "in", "at", "for", "to", "the", "a", "an", "i", "ii", "iii"})

    if any(w in title_lower for w in target_words if len(w) > 2):
        return True

    return any(k in title_lower for k in _COMMON_TECH_KEYWORDS)


def _infer_work_mode(workplace_type: str, location: str, title: str, description: str) -> str:
    wpt = (workplace_type or "").lower()
    if wpt in ("remote", "hybrid", "onsite"):
        return "on-site" if wpt == "onsite" else wpt

    haystack = f"{location} {title} {description[:300]}".lower()
    if "hybrid" in haystack:
        return "hybrid"
    if "remote" in haystack or "anywhere" in haystack or "distributed" in haystack:
        return "remote"
    return "on-site"


def _infer_job_type(commitment: str, title: str, description: str) -> str:
    haystack = f"{commitment} {title} {description[:300]}".lower()
    for job_type, keywords in _JOB_TYPE_KEYWORDS.items():
        if any(kw in haystack for kw in keywords):
            return job_type
    return "full-time"


def _format_created_at(epoch_ms) -> str:
    try:
        if isinstance(epoch_ms, (int, float)) and epoch_ms > 0:
            return datetime.datetime.fromtimestamp(epoch_ms / 1000.0, datetime.timezone.utc).isoformat()
    except Exception:
        pass
    return ""


def _fetch_company_board(company_slug: str, profile: dict) -> list:
    url = LEVER_ENDPOINT_TEMPLATE.format(company=company_slug.strip().lower())
    try:
        response = requests.get(url, headers=_HEADERS, timeout=8)
        if response.status_code != 200:
            return []
        raw_jobs = response.json()
        if not isinstance(raw_jobs, list):
            return []
    except Exception:
        return []

    normalized = []
    for job in raw_jobs:
        title = job.get("text", "").strip()
        if not title or not _is_relevant_role(title, profile):
            continue

        categories = job.get("categories", {}) or {}
        commitment = categories.get("commitment", "") or ""
        location = categories.get("location", "") or "Unspecified"
        workplace_type = job.get("workplaceType", "") or ""

        desc_plain = job.get("descriptionPlain", "") or _strip_html(job.get("description", ""))
        add_plain = job.get("additionalPlain", "") or _strip_html(job.get("additional", ""))
        full_desc = f"{desc_plain}\n\n{add_plain}".strip()

        url_link = job.get("hostedUrl", "") or job.get("applyUrl", "")
        posted_date = _format_created_at(job.get("createdAt"))

        normalized.append({
            "title": title,
            "company": company_slug.capitalize(),
            "location": location,
            "job_type": _infer_job_type(commitment, title, full_desc),
            "work_mode": _infer_work_mode(workplace_type, location, title, full_desc),
            "description": full_desc,
            "url": url_link,
            "source": f"Lever ({company_slug})",
            "posted_date": posted_date,
        })

    return normalized


def fetch_jobs(profile: dict, companies: list, max_workers: int = 10, limit: int = 100) -> list:
    """
    Fetch relevant listings concurrently from configured Lever company boards.
    """
    if not companies:
        return []

    all_jobs = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_fetch_company_board, comp, profile): comp for comp in companies}
        for future in as_completed(futures):
            try:
                jobs = future.result()
                all_jobs.extend(jobs)
            except Exception:
                pass

    return all_jobs[:limit] if limit else all_jobs
