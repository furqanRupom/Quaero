"""
job_sources package
--------------------
Adapters for tech job portals and ATS platforms:
- LinkedIn (linkedin_api.py)
- Wellfound (wellfound_api.py)
- Greenhouse ATS (greenhouse_api.py)
- Lever ATS (lever_api.py)
- Ashby ATS (ashby_api.py)
- Workable public job search (workable_api.py)
- We Work Remotely RSS (weworkremotely_api.py)
- Jobicy public remote jobs API (jobicy_api.py)
- Simplify New Grad Positions (simplify_api.py)
- Simplify Summer Internships (simplify_api.py)
- Remote OK public API (remoteok_api.py)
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
    "source": str,          # e.g. "LinkedIn", "Wellfound", "Greenhouse (gitlab)", "Ashby (linear)"
    "posted_date": str,     # ISO date string or ""
    "description_available": bool,  # optional; False when a source publishes no description
}
"""
