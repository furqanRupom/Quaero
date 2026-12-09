"""
job_sources/simplify_api.py

Adapter for Simplify's public new-grad and internship listings. Simplify
publishes these community-maintained boards as open JSON on GitHub, with no API
key, account, or scraping of individual job pages required:

  https://github.com/SimplifyJobs/New-Grad-Positions
  https://github.com/SimplifyJobs/Summer2026-Internships

Each record carries a title, company, category, location list, term, degree,
and an ``active`` flag, but no long description. Because of that, the matcher
scores these listings on title and employment type only (the adapter flags them
with ``description_available=False``) instead of penalising them for a missing
stack-overlap section.

The JSON files are large (roughly 12 MB each), so a 30-minute on-disk cache is
used. If GitHub is unreachable, a stale cache is still served rather than
failing the whole search.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

_BASE_DIR = Path(__file__).resolve().parent.parent
_DATA_DIR = Path(os.environ.get("QUAERO_DATA_DIR", _BASE_DIR / "data")).expanduser()
_CACHE_DIR = _DATA_DIR / "cache"
_CACHE_TTL_SECONDS = 30 * 60
_TIMEOUT = 30

FEEDS = {
    "newgrad": {
        "url": "https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/dev/.github/scripts/listings.json",
        "cache": "simplify_newgrad.json",
        "source": "Simplify New Grad",
    },
    "internships": {
        "url": "https://raw.githubusercontent.com/SimplifyJobs/Summer2026-Internships/dev/.github/scripts/listings.json",
        "cache": "simplify_internships.json",
        "source": "Simplify Internships",
    },
}

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "engineering", "software", "programmer",
    "frontend", "front-end", "front end", "backend", "back-end", "back end",
    "fullstack", "full-stack", "full stack", "web", "intern", "internship",
    "sde", "swe", "devops", "cloud", "data", "ui", "ux", "qa", "python",
    "react", "node", "javascript", "typescript", "api", "machine learning",
    "artificial intelligence", "site reliability", "security",
}

_SENIOR_TITLE_TOKENS = {
    "senior", "sr", "staff", "principal", "lead", "director", "manager",
    "head", "vp", "mid",
}

# Words that show up in target titles but are too generic to decide whether a
# listing is tech-related on their own (e.g. "Sales Development Representative"
# should not match on "development").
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


def _clean_list(value) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value if _clean(item)]
    cleaned = _clean(value)
    return [cleaned] if cleaned else []


def _epoch_to_iso(value) -> str:
    """Convert a Unix timestamp (seconds or milliseconds) to an ISO datetime."""
    if value in (None, ""):
        return ""
    try:
        timestamp = float(value)
    except (TypeError, ValueError):
        return _clean(value)
    if timestamp > 10_000_000_000:  # milliseconds
        timestamp /= 1000.0
    try:
        return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return ""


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
        target_words.update(
            re.sub(r"[^\w\s]", " ", str(target).lower()).split()
        )
    target_words.difference_update(_GENERIC_TARGET_WORDS)

    if any(
        _has_keyword(title_search, word) for word in target_words if len(word) > 2
    ):
        return True

    return any(
        _has_keyword(title_search, re.sub(r"[-_/]", " ", keyword))
        for keyword in _COMMON_TECH_KEYWORDS
    )


def _infer_work_mode(locations: list[str]) -> str:
    text = " ".join(locations).lower()
    if "remote" in text:
        return "remote"
    if "hybrid" in text:
        return "hybrid"
    return "on-site"


def _infer_job_type(title: str) -> str:
    title_lower = title.lower()
    if re.search(r"(?<![a-z0-9])(intern|internship|co-?op)(?![a-z0-9])", title_lower):
        return "internship"
    if _has_keyword(title_lower, "part-time") or _has_keyword(title_lower, "part time"):
        return "part-time"
    if _has_keyword(title_lower, "contract") or _has_keyword(title_lower, "contractor"):
        return "contract"
    return "full-time"


def _normalize_job(record: dict, profile: dict, feed_key: str) -> dict | None:
    if record.get("active") is not True:
        return None
    if record.get("is_visible") is False:
        return None

    title = _clean(record.get("title"))
    if not title or not _is_relevant_role(title, profile):
        return None

    locations = _clean_list(record.get("locations"))
    work_mode = _infer_work_mode(locations)
    preferences = profile.get("work_preferences") or []
    if preferences and work_mode not in preferences:
        return None

    company = _clean(record.get("company_name")) or "Unknown company"
    url = _clean(record.get("url"))
    if not url.startswith("http"):
        return None

    terms = _clean_list(record.get("terms"))
    degrees = _clean_list(record.get("degrees"))
    sponsorship = _clean(record.get("sponsorship"))
    category = _clean(record.get("category"))
    location = ", ".join(locations) if locations else "Location not listed"

    details = [f"{title} at {company}."]
    if category:
        details.append(f"Category: {category}.")
    details.append(f"Location: {location}.")
    if terms:
        details.append("Term: " + ", ".join(terms) + ".")
    if degrees:
        details.append("Degree: " + ", ".join(degrees) + ".")
    if sponsorship:
        details.append(f"Sponsorship: {sponsorship}.")
    details.append(
        "This source does not publish a full description; the match score uses "
        "the title and employment type."
    )

    return {
        "title": title,
        "company": company,
        "location": location,
        "job_type": _infer_job_type(title),
        "work_mode": work_mode,
        "description": " ".join(details),
        "description_available": False,
        "url": url,
        "source": FEEDS[feed_key]["source"],
        "posted_date": _epoch_to_iso(
            record.get("date_posted") or record.get("date_updated")
        ),
        "category": category,
        "terms": terms,
        "degrees": degrees,
        "sponsorship": sponsorship,
    }


def _read_cache(path: Path) -> list | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, list) else None


def _write_cache(path: Path, payload: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _load_feed(feed_key: str) -> list:
    spec = FEEDS[feed_key]
    cache_path = _CACHE_DIR / spec["cache"]

    if cache_path.exists():
        try:
            age = time.time() - cache_path.stat().st_mtime
        except OSError:
            age = _CACHE_TTL_SECONDS + 1
        if age < _CACHE_TTL_SECONDS:
            cached = _read_cache(cache_path)
            if cached is not None:
                return cached

    try:
        response = requests.get(spec["url"], headers=_HEADERS, timeout=_TIMEOUT)
    except requests.RequestException as exc:
        cached = _read_cache(cache_path) if cache_path.exists() else None
        if cached is not None:
            return cached
        raise RuntimeError(f"Simplify request failed: {exc}") from exc

    if response.status_code != 200:
        cached = _read_cache(cache_path) if cache_path.exists() else None
        if cached is not None:
            return cached
        raise RuntimeError(f"Simplify returned HTTP {response.status_code}")

    try:
        payload = response.json()
    except ValueError as exc:
        cached = _read_cache(cache_path) if cache_path.exists() else None
        if cached is not None:
            return cached
        raise RuntimeError("Simplify returned an invalid JSON response") from exc

    if not isinstance(payload, list):
        raise RuntimeError("Simplify returned an unexpected response shape")

    try:
        _write_cache(cache_path, payload)
    except Exception:
        # A read-only or full data directory must not break the search.
        pass
    return payload


def _collect(feed_key: str, profile: dict, limit: int) -> list[dict]:
    records = _load_feed(feed_key)
    candidates = [
        record
        for record in records
        if isinstance(record, dict)
        and record.get("active") is True
        and record.get("is_visible") is not False
    ]
    candidates.sort(
        key=lambda record: record.get("date_posted")
        or record.get("date_updated")
        or 0,
        reverse=True,
    )

    jobs: list[dict] = []
    seen: set[str] = set()
    for record in candidates:
        normalized = _normalize_job(record, profile, feed_key)
        if normalized is None:
            continue
        key = normalized["url"] or f"{normalized['title']}|{normalized['company']}"
        if key in seen:
            continue
        seen.add(key)
        jobs.append(normalized)
        if len(jobs) >= limit:
            break
    return jobs[:limit]


def fetch_newgrad_jobs(profile: dict, limit: int = 30) -> list:
    """Return curated new-grad listings normalized to Quaero's schema."""
    return _collect("newgrad", profile, limit)


def fetch_internship_jobs(profile: dict, limit: int = 30) -> list:
    """Return curated internship listings normalized to Quaero's schema."""
    return _collect("internships", profile, limit)
