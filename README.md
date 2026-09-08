# Quaero — Automated Tech Job Search & Filtering

A lightweight, modular Python tool that aggregates listings from top tech hiring portals and ATS boards (**Greenhouse**, **Lever**, **Ashby**, and **LinkedIn**), filters them against your skills and experience level, scores each match, and appends formatted results into a running `.docx` log.

## How it's organized

```
Quaero/
├── config.py              # ALL your settings & target companies live here
├── main.py                # Entry point — orchestrates pipeline
├── matcher.py             # Filtering + scoring engine (pure logic, no network)
├── doc_writer.py          # Formats matches into .docx
├── job_sources/
│   ├── __init__.py        # Shared schema docs for all adapters
│   ├── greenhouse_api.py  # Free Greenhouse ATS API (Stripe, Figma, GitLab, etc.)
│   ├── lever_api.py       # Free Lever ATS API (Palantir, Spotify, etc.)
│   ├── ashby_api.py       # Free Ashby ATS API (Linear, Notion, Ramp, OpenAI, etc.)
│   ├── linkedin_api.py    # Public LinkedIn guest search & descriptions
│   └── adzuna_api.py      # Optional free aggregator
├── requirements.txt
└── README.md
```

Each job source is a self-contained adapter that returns listings in one shared format. Adding or customizing company boards is as simple as updating the company lists in `config.py`.

## 1. Install dependencies

Requires Python 3.9+.

```bash
pip install -r requirements.txt
```

Installed packages:
- `requests` — for concurrent HTTP calls to job APIs
- `python-docx` — for generating Word documents

## 2. Configure your search

Open `config.py` and customize:

### Profile & Skills
```python
PROFILE = {
    "role_title": "Full-Stack Developer",
    "proficiency_level": "Junior",  # Intern / Entry-Level / Junior / Mid-Level
    "target_job_types": ["internship", "full-time", "part-time", "contract"],
    "work_preferences": ["remote", "on-site", "hybrid"],
    "target_skills": ["react", "node.js", "typescript", ...],
    "location": "Worldwide",
}
```

### Target Companies & ATS Portals
You can enable/disable portals and add any target companies you want to track:
```python
ENABLE_GREENHOUSE = True
ENABLE_LEVER = True
ENABLE_ASHBY = True
ENABLE_LINKEDIN = True

# Add any company slug on Greenhouse (e.g. boards.greenhouse.io/{slug})
GREENHOUSE_COMPANIES = ["gitlab", "stripe", "figma", "datadog", "instacart", ...]

# Add any company slug on Lever (e.g. jobs.lever.co/{slug})
LEVER_COMPANIES = ["palantir", "spotify", "atlassian", "postman", ...]

# Add any company slug on Ashby (e.g. jobs.ashbyhq.com/{slug})
ASHBY_COMPANIES = ["linear", "retool", "ramp", "openai", "sentry", "posthog", ...]
```

## 3. Run it

```bash
python main.py
```

Console output:
```
=== Quaero — searching for 'Full-Stack Developer' (Junior) ===

Fetching from Greenhouse (23 companies)...
  -> 100 listing(s) retrieved.
Fetching from Lever (10 companies)...
  -> 50 listing(s) retrieved.
Fetching from Ashby (12 companies)...
  -> 50 listing(s) retrieved.
Fetching from LinkedIn (guest search)...
  -> 10 listing(s) retrieved.

Total raw listings before dedup: 210
Unique listings after dedup:     163
Matches passing filters/score:   37

  [100] Software Engineer - Full Stack @ Figma [Greenhouse (figma)] (on-site, full-time)
  [100] Full Stack Developer @ Uptech Studio [LinkedIn] (on-site, full-time)
  [ 77] Solutions Engineer, Growth @ Linear [Ashby (linear)] (remote, full-time)
  ...

Done. Results written to: quaero_matched_jobs.docx
```

Each run **appends** a new dated section to `quaero_matched_jobs.docx`, giving you a running log over time.

## 4. How matching & filtering works

1. **Hard filters**:
   - `job_type` must be in `target_job_types`
   - `work_mode` must be in `work_preferences`
   - Role seniority: For `Intern`, `Entry-Level`, and `Junior` profiles, high-seniority title tokens (`senior`, `sr`, `staff`, `principal`, `lead`, `director`, `manager`, `head`) and senior exclusion phrases are automatically filtered out.
   - Years of experience: Rejects listings requiring more years of experience than allowed for your proficiency level.

2. **Soft scoring (0–100)**:
   - 65% — target skills overlap in job description
   - 20% — title relevance against `target_titles`
   - 15% — job-type match

3. Listings scoring below `MIN_MATCH_SCORE` are excluded; matching jobs are sorted best-first.
