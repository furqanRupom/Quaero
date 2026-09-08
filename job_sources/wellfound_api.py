"""
job_sources/wellfound_api.py
----------------------------
Adapter for Wellfound (formerly AngelList Talent).
Extracts live remote startup tech jobs and descriptions directly without requiring an API key.
"""

import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
import requests

WELLFOUND_JOBS_URL = "https://wellfound.com/jobs"
WELLFOUND_DETAIL_TEMPLATE = "https://wellfound.com/jobs/{job_id}-{slug}"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_JOB_TYPE_KEYWORDS = {
    "internship": ["intern", "internship", "co-op"],
    "part-time": ["part-time", "part time"],
    "contract": ["contract", "contractor", "freelance"],
}

_COMMON_TECH_KEYWORDS = {
    "developer", "engineer", "software", "programmer", "frontend", "front-end",
    "backend", "back-end", "fullstack", "full-stack", "full stack", "web",
    "intern", "internship", "sde", "swe", "devops", "cloud", "data", "ui"
}

_SENIOR_TITLE_TOKENS = {
    "senior", "sr", "staff", "principal", "lead", "director", "manager", "head", "vp"
}


def _strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    text = html.unescape(raw_html)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_relevant_role(title: str, profile: dict) -> bool:
    title_lower = title.lower()
    title_tokens = set(re.sub(r"[^\w\s]", " ", title_lower).split())

    # Discard senior roles for junior profiles
    if profile.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        if _SENIOR_TITLE_TOKENS.intersection(title_tokens):
            return False

    target_words = set()
    for t in profile.get("target_titles", []) + [profile.get("role_title", "")]:
        target_words.update(re.sub(r"[^\w\s]", " ", t.lower()).split())
    target_words.difference_update({"and", "or", "in", "at", "for", "to", "the", "a", "an", "i", "ii", "iii"})

    if any(w in title_lower for w in target_words if len(w) > 2):
        return True

    return any(k in title_lower for k in _COMMON_TECH_KEYWORDS)


def _fetch_wellfound_detail(job_info: dict) -> str:
    job_id = job_info.get("id")
    slug = job_info.get("slug")
    if not job_id or not slug:
        return ""

    url = WELLFOUND_DETAIL_TEMPLATE.format(job_id=job_id, slug=slug)
    try:
        res = requests.get(url, headers=_HEADERS, timeout=8)
        if res.status_code == 200:
            scripts = re.findall(r"<script type=\"application/ld\+json\">(.*?)</script>", res.text, re.DOTALL)
            for s in scripts:
                try:
                    data = json.loads(s)
                    if data.get("@type") == "JobPosting":
                        desc = data.get("description", "")
                        return _strip_html(desc)
                except Exception:
                    pass
    except Exception:
        pass
    return ""


def fetch_jobs(profile: dict, limit: int = 30) -> list:
    """
    Fetch live 100% remote tech jobs from Wellfound matching candidate profile and skills.
    """
    try:
        res = requests.get(WELLFOUND_JOBS_URL, headers=_HEADERS, timeout=10)
        if res.status_code != 200:
            print(f"[Wellfound] Request returned status {res.status_code}")
            return []
    except Exception as exc:
        print(f"[Wellfound] Request failed: {exc}")
        return []

    next_data = re.search(r"<script id=\"__NEXT_DATA__\"[^>]*>(.*?)</script>", res.text)
    if not next_data:
        return []

    try:
        data = json.loads(next_data.group(1))
        apollo = data.get("props", {}).get("pageProps", {}).get("apolloState", {}).get("data", {})
    except Exception:
        return []

    candidate_jobs = []
    for k, v in apollo.items():
        if not (isinstance(v, dict) and v.get("title")):
            continue

        # Prioritize 100% remote
        is_remote = bool(v.get("remote", False))
        if not is_remote:
            continue

        title = v.get("title", "").strip()
        if not _is_relevant_role(title, profile):
            continue

        sref = v.get("startup", {}).get("__ref")
        sobj = apollo.get(sref, {}) if sref else {}
        company = sobj.get("name", "Tech Startup")
        slug = v.get("slug", "")
        job_id = v.get("id", "")

        candidate_jobs.append({
            "id": job_id,
            "slug": slug,
            "title": title,
            "company": company,
            "compensation": v.get("compensation", ""),
            "locations": v.get("locationNames", []) or ["Remote / Worldwide"],
        })
        if len(candidate_jobs) >= limit:
            break

    if not candidate_jobs:
        return []

    # Fetch full descriptions concurrently
    with ThreadPoolExecutor(max_workers=5) as executor:
        descriptions = list(executor.map(_fetch_wellfound_detail, candidate_jobs))

    normalized = []
    for job, desc in zip(candidate_jobs, descriptions):
        title = job["title"]
        job_id = job["id"]
        slug = job["slug"]
        url = WELLFOUND_DETAIL_TEMPLATE.format(job_id=job_id, slug=slug) if job_id and slug else "https://wellfound.com/jobs"

        # Determine job type
        haystack = f"{title} {desc[:300]}".lower()
        job_type = "full-time"
        for jt, kws in _JOB_TYPE_KEYWORDS.items():
            if any(kw in haystack for kw in kws):
                job_type = jt
                break

        comp = f" | Comp: {job['compensation']}" if job.get("compensation") else ""
        full_desc = f"{desc}\n\nLocations: {', '.join(job['locations'])}{comp}".strip()

        normalized.append({
            "title": title,
            "company": job["company"],
            "location": "Remote / Worldwide",
            "job_type": job_type,
            "work_mode": "remote",
            "description": full_desc,
            "url": url,
            "source": "Wellfound",
            "posted_date": "",
        })

    return normalized
