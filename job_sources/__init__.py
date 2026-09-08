"""
job_sources package
--------------------
Adapters for tech job portals and ATS boards:
- Greenhouse (greenhouse_api.py)
- Lever (lever_api.py)
- Ashby (ashby_api.py)
- LinkedIn (linkedin_api.py)
- Adzuna (adzuna_api.py)

Every adapter returns job listings normalized to this shared schema:

{
    "title": str,
    "company": str,
    "location": str,
    "job_type": str,        # "internship" | "full-time" | "part-time" | "contract" | "unknown"
    "work_mode": str,       # "remote" | "on-site" | "hybrid" | "unknown"
    "description": str,     # plain text, HTML stripped
    "url": str,
    "source": str,          # e.g. "Greenhouse (gitlab)", "Lever (palantir)", "Ashby (linear)", "LinkedIn"
    "posted_date": str,     # ISO date string or ""
}
"""
