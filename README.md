<div align="center">

# ⚡ Quaero

### High-Speed Automated Tech Job Aggregator, ATS Scraper & Intelligent Matching Engine

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/furqanRupom/Quaero/pulls)
[![Supported Portals](https://img.shields.io/badge/ATS-Greenhouse%20%7C%20Lever%20%7C%20Ashby%20%7C%20LinkedIn-purple.svg)](#supported-job-portals)

*Stop wasting hours manually checking career pages and getting spammed by stale aggregators. Quaero queries official ATS REST APIs and job portals in parallel, screens out disguised senior roles, scores tech-stack relevance, and compiles your matches into a clean `.docx` log.*

[Features](#-key-features) • [Quickstart](#-quickstart-in-60-seconds) • [Configuration](#-configuration-guide) • [How Matching Works](#-how-matching--scoring-works) • [Supported Portals](#-supported-job-portals) • [Roadmap](#-roadmap)

</div>

---

## 💡 Why Quaero?

Most job aggregators suffer from three major problems:
1. **Outdated postings**: Listings stay up on boards weeks after they are closed.
2. **Brittle scraping**: Heavy web scrapers rely on Selenium/Playwright that frequently break or get blocked by Cloudflare and CAPTCHAs.
3. **Keyword mismatch & disguised seniority**: "Junior" positions often sneak in "5+ years required" or "Senior Architect" requirements in the fine print.

**Quaero solves this at the root:**
* **Direct ATS API Access**: Instead of scraping HTML, Quaero queries the **official public REST APIs** of **Greenhouse**, **Lever**, and **Ashby** concurrently. You get fresh, verified, first-party data directly from the hiring company.
* **LinkedIn Guest Search**: Fetches active listings and full descriptions from LinkedIn without requiring user logins or credentials.
* **Intelligent Experience Guardrails**: Automatically detects and excludes roles exceeding your allowed years of experience, or roles containing disguised senior title tokens (`senior`, `staff`, `principal`, `lead`, `director`, `manager`).
* **Multi-Factor Scoring**: Ranks opportunities using a weighted composite score (tech stack overlap, title relevance, and work preference).
* **Running Document Log**: Appends matches to a formatted `.docx` log with company name, match score, requirements summary, and direct apply links.

---

## 🚀 Key Features

* ⚡ **High Concurrency**: Uses `concurrent.futures` to query dozens of company boards simultaneously in under 5 seconds.
* 🛡️ **Zero Heavy Dependencies**: Pure Python using standard libraries plus `requests` and `python-docx`—no headless browsers, no Puppeteer, no Docker setup.
* 🎯 **Smart Seniority Filtering**: Strict title and description heuristics protect early-career and mid-level developers from wasting time on mislabeled senior roles.
* 📊 **Score Breakdown & Near-Miss Analytics**: If listings are rejected, Quaero prints an exact breakdown of reasons (experience mismatch, work arrangement, missing keywords) plus the closest near-misses.
* 📝 **Audit-Ready Output**: Formats each run with timestamps into a styled `.docx` report, ready for review.

---

## 🏗️ Architecture

```text
                                  +---------------------------------------+
                                  |            config.py                  |
                                  |  (Profile, Titles, Skills, Companies) |
                                  +---------------------------------------+
                                                      |
                                                      v
  +-----------------------------------------------------------------------------------------------+
  |                                   Concurrent Fetchers (main.py)                               |
  +-----------------------+-----------------------+-----------------------+-----------------------+
  |    Greenhouse API     |       Lever API       |       Ashby API       |    LinkedIn Guest     |
  | (boards-api.greenhouse| (api.lever.co/postings| (api.ashbyhq.com/post | (jobs-guest/api/see   |
  |      .io/v1/...)      |        /v0/...)       |        ing-...)       |      More...)         |
  +-----------------------+-----------------------+-----------------------+-----------------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        | Cross-Source Dedup Engine |
                                        +---------------------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        |   Hard Filtering Layer    |
                                        | - Work Mode (Remote/Site) |
                                        | - Senior Title Exclusion  |
                                        | - Max Years of Experience |
                                        +---------------------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        |  Weighted Scoring Engine  |
                                        | - 65% Skills Match        |
                                        | - 20% Title Match         |
                                        | - 15% Job Type Match      |
                                        +---------------------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        | quaero_matched_jobs.docx  |
                                        +---------------------------+
```

---

## ⚡ Quickstart in 60 Seconds

### 1. Clone the repository
```bash
git clone https://github.com/furqanRupom/Quaero.git
cd Quaero
```

### 2. Create virtual environment & install dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Run Quaero
```bash
python main.py
```

Matches will be logged to your terminal and saved into `quaero_matched_jobs.docx`.

---

## ⚙️ Configuration Guide

All settings live in [config.py](config.py). Modify them to match your background and search criteria:

### 1. Define Your Profile & Skills
```python
PROFILE = {
    "role_title": "Full-Stack Developer",
    # Proficiency: "Intern", "Entry-Level", "Junior", "Mid-Level"
    "proficiency_level": "Junior",
    # Job arrangements: "remote", "on-site", "hybrid"
    "work_preferences": ["remote", "on-site", "hybrid"],
    # Job types: "internship", "full-time", "part-time", "contract"
    "target_job_types": ["internship", "full-time", "part-time", "contract"],
    # Target tech stack keywords to evaluate
    "target_skills": [
        "typescript", "javascript", "react", "node.js",
        "express", "nestjs", "mongodb", "postgresql",
        "rest api", "git"
    ],
    "location": "Worldwide",
}
```

### 2. Select Portals & Target Companies
Add or remove company slugs you want to monitor:
```python
ENABLE_GREENHOUSE = True
ENABLE_LEVER = True
ENABLE_ASHBY = True
ENABLE_LINKEDIN = True

# Target companies using Greenhouse (boards.greenhouse.io/{slug})
GREENHOUSE_COMPANIES = [
    "gitlab", "stripe", "figma", "twitch", "reddit", "datadog",
    "mongodb", "instacart", "gusto", "cloudflare", "affirm",
    "hashicorp", "coinbase", "dropbox", "elastic", "discord",
    "brex", "carta", "plaid", "anduril", "doordash", "scale"
]

# Target companies using Lever (jobs.lever.co/{slug})
LEVER_COMPANIES = [
    "palantir", "spotify", "atlassian", "postman", "auth0",
    "lever", "deliveroo", "ironclad", "eventbrite", "webflow"
]

# Target companies using Ashby (jobs.ashbyhq.com/{slug})
ASHBY_COMPANIES = [
    "linear", "retool", "ramp", "openai", "sentry", "posthog",
    "perplexity", "superhuman", "clerk", "dub", "resend"
]
```

### 3. Tuning Experience Guardrails
Protect yourself from mislabeled roles:
```python
# Maximum years of experience allowed based on your target level
MAX_YEARS_EXPERIENCE_BY_LEVEL = {
    "Intern": 0,
    "Entry-Level": 1,
    "Junior": 2,
    "Mid-Level": 4,
}

# Auto-exclude postings with explicit high-seniority phrases
SENIOR_EXCLUSION_PHRASES = [
    "senior engineer", "senior developer", "staff engineer",
    "principal engineer", "lead engineer", "10+ years",
    "8+ years", "7+ years", "6+ years", "5+ years"
]
```

---

## 🎯 How Matching & Scoring Works

The matching pipeline processes listings in two stages:

### Stage 1: Hard Filters (Pass / Fail)
A listing is immediately rejected if:
1. `job_type` is not in `target_job_types`.
2. `work_mode` is not in `work_preferences`.
3. **Senior Title Heuristic**: For `Intern`, `Entry-Level`, and `Junior` profiles, any title containing senior tokens (`senior`, `sr`, `staff`, `principal`, `lead`, `director`, `manager`, `head`) is dropped.
4. **Experience Requirement**: Description demands more years of experience than `MAX_YEARS_EXPERIENCE_BY_LEVEL`.

### Stage 2: Soft Scoring (0–100)
Listings that survive hard filters receive a composite score:
* **65% — Skill Alignment**: Measures target skill matches. Matching `SKILL_MATCH_TARGET` (default: 4) skills awards full points.
* **20% — Title Relevance**: Evaluates lexical overlap against your target titles list.
* **15% — Job Type Match**: Confirms compatibility with your preferred employment type.

Only listings meeting or exceeding `MIN_MATCH_SCORE` (default: 35) are written to the `.docx` report.

---

## 📊 Sample Terminal Output

```bash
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
  [ 84] Software Engineer II, Search Visibility @ Instacart [Greenhouse (instacart)] (remote, full-time)
  [ 77] Solutions Engineer, Growth @ Linear [Ashby (linear)] (remote, full-time)
  [ 68] Backend Engineer - Ingestion @ Posthog [Ashby (posthog)] (remote, full-time)
  [ 51] Backend Software Engineer @ Palantir [Lever (palantir)] (hybrid, full-time)

Why the rest were excluded:
   57  title indicates high seniority (senior)
   19  matched a senior-level exclusion phrase
    9  title indicates high seniority (staff)
    5  title indicates high seniority (manager)
    4  requires 4+ years (max allowed: 2)

Done. Results written to: quaero_matched_jobs.docx
```

---

## 🌐 Supported Job Portals

| Portal | Source Type | Rate Limits / Auth | Strengths |
| :--- | :--- | :--- | :--- |
| **[Greenhouse](https://boards.greenhouse.io)** | Direct Official REST API | None / No API key needed | Enterprise tech leaders (Stripe, Figma, GitLab, Datadog) |
| **[Lever](https://jobs.lever.co)** | Direct Official REST API | None / No API key needed | Mid-to-large tech (Palantir, Spotify, Atlassian) |
| **[Ashby](https://jobs.ashbyhq.com)** | Direct Official REST API | None / No API key needed | Modern high-growth startups & AI companies (OpenAI, Linear, Retool, Ramp) |
| **[LinkedIn](https://linkedin.com/jobs)** | Public Guest Search | Public / No login required | Broad worldwide job coverage across all industries |
| **[Adzuna](https://developer.adzuna.com)** | Aggregator API | Free tier (App ID + Key) | Regional on-site / hybrid listings |

---

## ⏰ Automated Daily Run (Cron)

Set up a daily cron job to automatically aggregate new matches every morning:

```bash
crontab -e
```

Add the following line (runs Monday–Friday at 9:00 AM):
```bash
0 9 * * 1-5 cd /path/to/Quaero && .venv/bin/python main.py >> run.log 2>&1
```

---

## 🗺️ Roadmap

- [ ] **Semantic AI Scoring**: Integrate local SLMs (via Ollama / `sentence-transformers`) for semantic embedding matches instead of keyword matching.
- [ ] **Automated Webhooks**: Instant notifications via Discord, Telegram, or Slack for matches scoring 90+.
- [ ] **Resume Fit Analysis**: Upload your PDF resume to automatically extract skills and tailor the match score.
- [ ] **Google Sheets / Notion Sync**: Direct synchronization of matches into Notion job tracking boards.

---

## 🤝 Contributing

Contributions are warmly welcomed! Whether it's adding new company boards, improving parser accuracy, or building new export integrations:

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'feat: add Workable ATS adapter'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for more details.

---

<div align="center">
  <sub>Built with care for tech job seekers. Star ⭐ this repository if it helped your job hunt!</sub>
</div>
