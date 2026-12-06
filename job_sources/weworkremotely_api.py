"""
job_sources/weworkremotely_api.py

Adapter for We Work Remotely's public RSS feeds. WWR is a curated remote-only
board for tech roles and publishes every listing through RSS — no API key,
account, or scraping of individual job pages is required.

  https://weworkremotely.com/remote-jobs.rss
  https://weworkremotely.com/categories/remote-front-end-programming-jobs.rss

The all-jobs feed is always read. One category feed is added on top when the
profile's role points at a specific WWR category (frontend, backend, full
stack, DevOps, or design), which improves recall for that specialty. Feeds are
parsed with the standard library and normalized to Quaero's shared schema.
"""

from __future__ import annotations

import html
import re
from datetime import timezone
from email.utils import parsedate_to_datetime

import requests
import xml.etree.ElementTree as ET

WWR_BASE_URL = "https://weworkremotely.com"
WWR_ALL_JOBS_FEED = f"{WWR_BASE_URL}/remote-jobs.rss"
WWR_CATEGORY_FEEDS = {
    "programming": "remote-programming-jobs",
    "frontend": "remote-front-end-programming-jobs",
    "backend": "remote-back-end-programming-jobs",
    "fullstack": "remote-full-stack-programming-jobs",
    "devops": "remote-devops-sysadmin-jobs",
    "design": "remote-design-jobs",
}

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5",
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


def _clean(value: str) -> str:
    return " ".join(str(value or "").split()).strip()


def _is_relevant_role(title: str, profile: dict) -> bool:
    """Keep titles that resemble one of the profile's target roles."""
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


def _is_relevant_category(category: str) -> bool:
    """Guard against non-technical items that slip into a broad feed."""
    value = category.lower()
    return any(
        marker in value
        for marker in ("programming", "developer", "devops", "sysadmin", "design", "product")
    )


def _infer_job_type(title: str, description: str) -> str:
    haystack = f"{title} {description[:800]}".lower()
    for job_type, keywords in _JOB_TYPE_KEYWORDS.items():
        if any(_has_keyword(haystack, keyword) for keyword in keywords):
            return job_type
    return "full-time"


def _posted_iso(pub_date: str) -> str:
    """Convert the feed's RFC 2822 date to the ISO format matcher expects."""
    raw = _clean(pub_date)
    if not raw:
        return ""
    try:
        parsed = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError):
        return ""
    if parsed is None:
        return ""
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _split_title(raw_title: str) -> tuple[str, str]:
    """WWR titles look like ``Company: Job title``; split them accordingly."""
    title = _clean(raw_title)
    if ": " not in title:
        return "We Work Remotely employer", title
    company, job_title = title.split(": ", 1)
    company = _clean(company) or "We Work Remotely employer"
    job_title = _clean(job_title)
    return company, job_title or title


def _select_category_feed(profile: dict) -> str:
    haystack = " ".join(
        [str(profile.get("role_title", ""))] + list(profile.get("target_titles", []))
    ).lower()
    if any(word in haystack for word in ("frontend", "front-end", "front end", "react")):
        return WWR_CATEGORY_FEEDS["frontend"]
    if any(word in haystack for word in ("backend", "back-end", "back end", "node")):
        return WWR_CATEGORY_FEEDS["backend"]
    if any(
        word in haystack
        for word in ("devops", "sre", "sysadmin", "cloud", "infrastructure")
    ):
        return WWR_CATEGORY_FEEDS["devops"]
    if any(word in haystack for word in ("designer", "design", "ux", "ui ")):
        return WWR_CATEGORY_FEEDS["design"]
    if any(word in haystack for word in ("full stack", "full-stack", "fullstack")):
        return WWR_CATEGORY_FEEDS["fullstack"]
    return WWR_CATEGORY_FEEDS["programming"]


def _feed_urls(profile: dict) -> list[str]:
    category = _select_category_feed(profile)
    return [WWR_ALL_JOBS_FEED, f"{WWR_BASE_URL}/categories/{category}.rss"]


def _fetch_feed(url: str) -> list[ET.Element]:
    try:
        response = requests.get(url, headers=_HEADERS, timeout=20)
    except requests.RequestException as exc:
        raise RuntimeError(f"We Work Remotely request failed: {exc}") from exc
    if response.status_code != 200:
        raise RuntimeError(f"We Work Remotely returned HTTP {response.status_code}")
    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as exc:
        raise RuntimeError("We Work Remotely returned an invalid RSS feed") from exc
    return root.findall("./channel/item")


def fetch_jobs(profile: dict, limit: int = 30) -> list:
    """Read WWR's public RSS feeds and return normalized remote listings."""
    preferences = profile.get("work_preferences") or ["remote"]
    if "remote" not in preferences:
        return []

    jobs: list[dict] = []
    seen: set[str] = set()
    errors: list[str] = []
    parsed_any_feed = False

    for feed_url in _feed_urls(profile):
        try:
            items = _fetch_feed(feed_url)
            parsed_any_feed = True
        except RuntimeError as exc:
            errors.append(str(exc))
            continue

        for item in items:
            raw_title = item.findtext("title") or ""
            company, title = _split_title(raw_title)
            if not title or not _is_relevant_role(title, profile):
                continue

            category = _clean(item.findtext("category") or "")
            if category and not _is_relevant_category(category):
                continue

            link = _clean(item.findtext("link") or item.findtext("guid") or "")
            link = link.split("?", 1)[0]
            if not link.startswith("http"):
                continue

            job_key = _clean(item.findtext("guid") or link)
            if job_key in seen:
                continue

            description = _strip_html(item.findtext("description") or "")
            region = _clean(item.findtext("region") or "") or "Remote"

            seen.add(job_key)
            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "location": region,
                    "job_type": _infer_job_type(title, description),
                    "work_mode": "remote",
                    "description": description,
                    "url": link,
                    "source": "We Work Remotely",
                    "posted_date": _posted_iso(item.findtext("pubDate") or ""),
                }
            )
            if len(jobs) >= limit:
                return jobs[:limit]

    if not parsed_any_feed and errors:
        raise RuntimeError(errors[0])

    return jobs[:limit]
