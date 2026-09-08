<div align="center">

<img src="quaero.jpg" alt="Quaero — Automated Tech Job Search" width="140" />

# Quaero ⚡

**Stop searching jobs manually. Let your skills do the hunting.**

Quaero is a lightweight Python tool that directly aggregates **100% remote**, **junior-level** tech jobs worldwide from the portals that actually matter — LinkedIn, Wellfound, Greenhouse, Lever, and Ashby — filtered strictly around your skill set. No company-by-company browsing. No irrelevant senior listings. Just matches.

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/furqanRupom/Quaero?style=social)](https://github.com/furqanRupom/Quaero)
[![Portals](https://img.shields.io/badge/Portals-LinkedIn%20%7C%20Wellfound%20%7C%20Greenhouse%20%7C%20Lever%20%7C%20Ashby-purple.svg)](#supported-portals)

</div>

## The problem Quaero solves

Most job boards and aggregators have the same frustrating issues — duplicate listings, ghost jobs that closed weeks ago, "junior" roles hiding a "5+ years required" requirement in the description, and remote jobs that quietly turn out to be on-site. You end up spending more time filtering than actually applying.

Quaero cuts through all of that by going straight to the source. It queries the official REST APIs of Greenhouse, Lever, and Ashby directly, pulls live startup jobs from Wellfound, and runs a skill-targeted search on LinkedIn — all at the same time. Then it applies hard experience guardrails and a skills-based scoring system before writing your top matches into a clean Word document, ready to review.

## What it covers

| Portal         | How Quaero accesses it         | Best for                                                     |
| :------------- | :----------------------------- | :----------------------------------------------------------- |
| **LinkedIn**   | Public guest search (no login) | Broad global reach, diverse companies                        |
| **Wellfound**  | Live job feed (no API key)     | Seed to Series C tech startups                               |
| **Ashby**      | Official public REST API       | AI companies, dev tooling (Linear, OpenAI, PostHog, Sentry)  |
| **Greenhouse** | Official public REST API       | Mid-to-large engineering companies (Stripe, Figma, Coinbase) |
| **Lever**      | Official public REST API       | Tech enterprises and scaling startups (Spotify, Palantir)    |

All free. No API keys required for any of these.

## Getting started

```bash
git clone https://github.com/furqanRupom/Quaero.git
cd Quaero
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

That's it. Matches print to your terminal and get saved to `quaero_matched_jobs.docx`.

## Configuring your search

Everything is set in [`config.py`](config.py). Tell Quaero who you are and what you're looking for:

```python
PROFILE = {
    "role_title": "Full-Stack Developer",

    # "Junior" means the engine enforces a hard 0-2 year experience ceiling
    "proficiency_level": "Junior",

    # 100% remote — no on-site or hybrid listings will appear
    "work_preferences": ["remote"],

    # Job arrangements you're open to
    "target_job_types": ["internship", "full-time", "part-time", "contract"],

    # Your actual tech stack — this is what gets matched and scored
    "target_skills": [
        "typescript", "javascript", "react", "node.js",
        "next.js", "express", "nestjs", "mongodb",
        "postgresql", "rest api", "git"
    ],

    # Worldwide — no location filter applied
    "location": "Worldwide",
}
```

You can also toggle which portals run and customize limits:

```python
ENABLE_LINKEDIN = True
ENABLE_WELLFOUND = True
ENABLE_GREENHOUSE = True
ENABLE_LEVER = True
ENABLE_ASHBY = True

LINKEDIN_LIMIT = 25    # How many LinkedIn cards to fetch
GREENHOUSE_LIMIT = 50  # How many Greenhouse listings per run
```

## How matching works

Every listing that comes in goes through two stages before it makes it into your document.

**Stage 1 — Hard filters.** A job is dropped immediately if any of these are true:

- It's not 100% remote
- The title contains a seniority word (`senior`, `sr`, `staff`, `principal`, `lead`, `director`, `manager`, `head`, `vp`)
- The description requires more than 2 years of experience
- The job type isn't in your target list

**Stage 2 — Skills scoring.** Jobs that survive get a 0–100 score:

- 65% comes from how many of your target skills appear in the description
- 20% comes from how well the job title matches your target titles
- 15% comes from job type alignment

Only listings that score 35 or above make it into the `.docx`. You can raise or lower that threshold in `config.py`.

## What a typical run looks like

```
=== Quaero — Searching for 'Full-Stack Developer' (Junior, 100% Remote, Worldwide) ===

Fetching from LinkedIn (Global Remote)...
  -> 16 listing(s) retrieved.
Fetching from Wellfound (Remote Tech Startups)...
  -> 11 listing(s) retrieved.
Fetching from Ashby ATS (Remote High-Growth Tech)...
  -> 30 listing(s) retrieved.
Fetching from Greenhouse ATS (Global Remote Tech)...
  -> 50 listing(s) retrieved.
Fetching from Lever ATS (Global Remote Tech)...
  -> 3 listing(s) retrieved.

Total raw listings before dedup: 110
Unique listings after dedup:     99
Matches passing filters/score:   34

  [100] Node-React Full Stack Web Application Developer @ Social Security Administration [LinkedIn]
  [100] Software Engineer - TypeScript @ Rollstack [LinkedIn]
  [100] Full Stack Engineer - Junior @ Breeze [LinkedIn]
  [100] Software Engineer @ Ewith.me [Wellfound]
  [ 93] Design Engineer, Site @ Infisical [Wellfound]
  [ 84] Junior/Mid full-stack Developer @ Spreadmonitor [LinkedIn]
  [ 77] Solutions Engineer, Growth @ Linear [Ashby (linear)]
  [ 68] Junior Full Stack Developer @ Options Consulting Solutions [LinkedIn]
  [ 68] Backend Engineer - Ingestion @ Posthog [Ashby (posthog)]
  [ 68] Software Engineer I, Fullstack @ Affirm [Greenhouse (affirm)]

Done. Results written to: quaero_matched_jobs.docx
```

## Automate it with cron

You can run Quaero on a schedule so new listings show up in your document automatically each morning. Edit your crontab:

```bash
crontab -e
```

Add this to run every weekday at 9 AM:

```bash
0 9 * * 1-5 cd /path/to/Quaero && .venv/bin/python main.py >> run.log 2>&1
```

## Project structure

```
Quaero/
├── config.py              ← Your profile, skills, and portal settings
├── main.py                ← Entry point — runs the full pipeline
├── matcher.py             ← Filtering logic and scoring engine
├── doc_writer.py          ← Formats results into .docx
├── job_sources/
│   ├── linkedin_api.py    ← LinkedIn guest search adapter
│   ├── wellfound_api.py   ← Wellfound startup jobs adapter
│   ├── ashby_api.py       ← Ashby ATS adapter
│   ├── greenhouse_api.py  ← Greenhouse ATS adapter
│   ├── lever_api.py       ← Lever ATS adapter
│   └── adzuna_api.py      ← Optional Adzuna aggregator
├── requirements.txt
└── .gitignore
```

## License

MIT — see [LICENSE](LICENSE).

<div align="center">

If Quaero saved you time, a ⭐ on GitHub goes a long way. Thanks for checking it out!

</div>
