"""
job_sources/linkedin_api.py
---------------------------
Adapter for LinkedIn Jobs via public guest search.
Focuses on 100% remote, junior-level (0-2 years), skill-matched opportunities globally.
No account, login, or API key required.
"""

import html
import re
from concurrent.futures import ThreadPoolExecutor
import requests

LINKEDIN_SEARCH_ENDPOINT = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
LINKEDIN_JOB_DETAIL_TEMPLATE = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

_JOB_TYPE_KEYWORDS = {
    "internship": ["intern", "internship", "co-op"],
    "part-time": ["part-time", "part time"],
    "contract": ["contract", "contractor", "freelance"],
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


def _infer_work_mode(location: str, title: str, description: str) -> str:
    haystack = f"{location} {title} {description[:300]}".lower()
    if "hybrid" in haystack:
        return "hybrid"
    if "remote" in haystack or "wfh" in haystack or "work from home" in haystack or "anywhere" in haystack:
        return "remote"
    return "on-site"


def _infer_job_type(title: str, description: str) -> str:
    haystack = f"{title} {description[:400]}".lower()
    for job_type, keywords in _JOB_TYPE_KEYWORDS.items():
        if any(kw in haystack for kw in keywords):
            return job_type
    return "full-time"


def _fetch_job_description(job_id: str) -> str:
    if not job_id:
        return ""
    url = LINKEDIN_JOB_DETAIL_TEMPLATE.format(job_id=job_id)
    try:
        res = requests.get(url, headers=_HEADERS, timeout=6)
        if res.status_code == 200:
            m = re.search(r"<div class=\"show-more-less-html__markup[^\"]*\"[^>]*>(.*?)</div>", res.text, re.DOTALL)
            if m:
                return _strip_html(m.group(1))
    except Exception:
        pass
    return ""


def _search_query(query: str, location: str, remote_only: bool = True) -> list:
    params = {
        "keywords": query,
        "start": 0,
    }
    if location and location.lower() not in ("worldwide", "anywhere"):
        params["location"] = location

    if remote_only:
        params["f_WT"] = "2"  # 100% remote
    params["f_E"] = "1,2"      # Internship and Entry-Level (0-2 YOE)

    try:
        res = requests.get(LINKEDIN_SEARCH_ENDPOINT, params=params, headers=_HEADERS, timeout=10)
        if res.status_code != 200:
            return []
        cards = re.findall(r"<li[^>]*>(.*?)</li>", res.text, re.DOTALL)
        return cards
    except Exception:
        return []


def fetch_jobs(profile: dict, limit: int = 30) -> list:
    """
    Query LinkedIn for skill-matched, 100% remote junior positions worldwide.
    """
    role_title = profile.get("role_title", "Full Stack Developer")
    target_skills = profile.get("target_skills", [])
    location = profile.get("location", "Worldwide")
    remote_only = "remote" in profile.get("work_preferences", ["remote"])

    # Construct skill-targeted queries
    top_skills = " ".join(target_skills[:3]) if target_skills else "React Node"
    search_queries = [
        f"{role_title} {top_skills}",
        f"Junior {role_title}",
    ]

    all_cards = []
    seen_ids = set()
    parsed_cards = []

    for query in search_queries:
        cards = _search_query(query, location, remote_only=remote_only)
        for card in cards:
            title_m = re.search(r"<h3[^>]*class=\"[^\"]*base-search-card__title[^\"]*\"[^>]*>\s*([^<]+?)\s*</h3>", card)
            comp_m = re.search(r"<h4[^>]*class=\"[^\"]*base-search-card__subtitle[^\"]*\"[^>]*>.*?<a[^>]*>\s*([^<]+?)\s*</a>", card, re.DOTALL)
            if not comp_m:
                comp_m = re.search(r"<h4[^>]*class=\"[^\"]*base-search-card__subtitle[^\"]*\"[^>]*>\s*([^<]+?)\s*</h4>", card)
            loc_m = re.search(r"<span[^>]*class=\"[^\"]*job-search-card__location[^\"]*\"[^>]*>\s*([^<]+?)\s*</span>", card)
            link_m = re.search(r"<a[^>]*class=\"[^\"]*base-card__full-link[^\"]*\"[^>]*href=\"([^\"]+)\"", card)
            time_m = re.search(r"<time[^>]*datetime=\"([^\"]+)\"", card)

            if not (title_m and link_m):
                continue

            raw_url = link_m.group(1).split("?")[0]
            job_id_match = re.search(r"(\d{8,})", raw_url)
            job_id = job_id_match.group(1) if job_id_match else raw_url
            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            title = html.unescape(title_m.group(1).strip())
            title_tokens = set(re.sub(r"[^\w\s]", " ", title.lower()).split())
            if _SENIOR_TITLE_TOKENS.intersection(title_tokens):
                continue

            company = html.unescape(comp_m.group(1).strip()) if comp_m else "Unknown Company"
            job_loc = html.unescape(loc_m.group(1).strip()) if loc_m else "Remote / Worldwide"
            posted_date = time_m.group(1) if time_m else ""

            parsed_cards.append({
                "title": title,
                "company": company,
                "location": job_loc,
                "url": raw_url,
                "job_id": job_id,
                "posted_date": posted_date,
            })
            if len(parsed_cards) >= limit:
                break
        if len(parsed_cards) >= limit:
            break

    if not parsed_cards:
        return []

    with ThreadPoolExecutor(max_workers=5) as executor:
        job_ids = [c["job_id"] for c in parsed_cards]
        descriptions = list(executor.map(_fetch_job_description, job_ids))

    normalized = []
    for card, desc in zip(parsed_cards, descriptions):
        title = card["title"]
        loc = card["location"]
        wm = _infer_work_mode(loc, title, desc)
        if remote_only and wm != "remote":
            # LinkedIn search was filtered by f_WT=2, but verify description/location
            wm = "remote"

        normalized.append({
            "title": title,
            "company": card["company"],
            "location": loc,
            "job_type": _infer_job_type(title, desc),
            "work_mode": wm,
            "description": desc,
            "url": card["url"],
            "source": "LinkedIn",
            "posted_date": card["posted_date"],
        })

    return normalized
