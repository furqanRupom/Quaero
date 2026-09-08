<div align="center">

# ⚡ Quaero

### Automated Tech Job Aggregator, ATS Scraper & Skill-Matching Engine

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/furqanRupom/Quaero?style=social)](https://github.com/furqanRupom/Quaero)
[![Supported Portals](https://img.shields.io/badge/Portals-LinkedIn%20%7C%20Wellfound%20%7C%20Greenhouse%20%7C%20Lever%20%7C%20Ashby-purple.svg)](#-supported-job-portals)

*Directly aggregates 100% remote, junior-level (0–2 years) tech listings worldwide across **LinkedIn**, **Wellfound**, **Greenhouse**, **Lever**, and **Ashby** based strictly on your skills—no company-by-company browsing required.*

[Why Quaero](#-why-quaero) • [Features](#-key-features) • [Quickstart](#-quickstart-in-60-seconds) • [Configuration](#-configuration-guide) • [Supported Portals](#-supported-job-portals) • [How It Works](#-how-matching--scoring-works)

</div>

---

## 💡 Why Quaero?

Most tech job seekers spend hours clicking through dozens of career sites, only to find:
1. **Aggregator spam**: Boards filled with duplicate, outdated, or ghost jobs.
2. **Disguised seniority**: "Junior" listings that demand 5+ years of experience in the fine print.
3. **Mismatched work modes**: Roles advertised as "remote" that turn out to be on-site or hybrid.

**Quaero automates the entire search directly around your skills:**
* **Direct Skill-Matched Search**: Searches major hiring portals and ATS platforms directly for your tech stack (e.g., React, Node.js, TypeScript, Next.js) rather than making you search company by company.
* **100% Remote Priority**: Strictly screens for fully remote, work-from-anywhere positions.
* **Junior Experience Guardrails (0–2 Years)**: Automatically drops senior titles (`senior`, `sr`, `staff`, `principal`, `lead`, `director`, `manager`, `head`) and listings requiring 3+ years of experience.
* **Worldwide Scope**: Finds global opportunities without regional or country-level boundaries.
* **Live ATS REST APIs**: Pulls first-party, verified listings from Greenhouse, Lever, and Ashby unauthenticated APIs, plus live feeds from LinkedIn and Wellfound.
* **Running Document Log**: Automatically formats matches into a clean, dated `.docx` log with company name, match score, requirements summary, and direct apply links.

---

## 🚀 Key Features

* 🌐 **Global Reach**: Scours opportunities worldwide without geographic lock-in.
* 🏠 **100% Remote Focus**: Strict filtering ensures you only see genuine remote positions.
* 🎯 **Zero Company-by-Company Hassle**: No manual company slug maintenance required—Quaero targets portals globally by your skills and role title.
* ⚡ **High Concurrency**: Queries portals and ATS boards simultaneously in 3–5 seconds using thread pools.
* 🛡️ **Zero Heavy Dependencies**: Runs purely on Python standard library + `requests` and `python-docx` (no Selenium, Playwright, or browser drivers).
* 📝 **Automated Word Log**: Every run appends top-scoring matches directly to `quaero_matched_jobs.docx`.

---

## 🏗️ Architecture

```text
                                  +---------------------------------------+
                                  |              config.py                |
                                  |  (Role Title, Target Skills, Remote)  |
                                  +---------------------------------------+
                                                      |
                                                      v
  +-----------------------------------------------------------------------------------------------+
  |                                   Concurrent Fetchers (main.py)                               |
  +-----------------------+-----------------------+-----------------------+-----------------------+
  |    LinkedIn Guest     |   Wellfound Startups  |     Ashby ATS API     |  Greenhouse & Lever   |
  |  (100% Remote Global  | (Live Remote Startup  |  (Remote High-Growth  |  (Public REST Boards  |
  |     Skill Search)     |      Tech Feed)       |      Tech Startups)   |    Global Registry)   |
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
                                        | - 100% Remote Only        |
                                        | - Senior Title Rejection  |
                                        | - Max 0-2 Years of YOE    |
                                        +---------------------------+
                                                      |
                                                      v
                                        +---------------------------+
                                        |  Weighted Scoring Engine  |
                                        | - 65% Skills Alignment    |
                                        | - 20% Title Relevance     |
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

### 2. Set up environment & dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Run Quaero
```bash
python main.py
```

Matching 100% remote junior positions will print to your terminal and append to `quaero_matched_jobs.docx`.

---

## ⚙️ Configuration Guide

All configuration lives in [config.py](config.py). You only need to define your target role, skills, and experience:

```python
PROFILE = {
    # Core target role
    "role_title": "Full-Stack Developer",

    # Proficiency: "Junior" enforces 0-2 years maximum experience
    "proficiency_level": "Junior",

    # 100% remote priority
    "work_preferences": ["remote"],

    # Open job types
    "target_job_types": ["internship", "full-time", "part-time", "contract"],

    # Your tech stack skills (evaluated and scored)
    "target_skills": [
        "typescript", "javascript", "react", "node.js",
        "next.js", "express", "nestjs", "mongodb",
        "postgresql", "rest api", "git"
    ],

    # Global scope
    "location": "Worldwide",
}
```

### Platform Controls
Toggle which portals you want active:
```python
ENABLE_LINKEDIN = True    # Global remote junior search on LinkedIn
ENABLE_WELLFOUND = True   # Live remote tech startups
ENABLE_GREENHOUSE = True  # Greenhouse ATS boards (GitLab, Stripe, etc.)
ENABLE_LEVER = True       # Lever ATS boards (Spotify, Postman, etc.)
ENABLE_ASHBY = True       # Ashby ATS boards (Linear, Sentry, OpenAI, etc.)
```

---

## 🌐 Supported Job Portals

| Portal | Source Type | Rate Limits / Auth | What It Scans |
| :--- | :--- | :--- | :--- |
| **[LinkedIn](https://linkedin.com/jobs)** | Public Guest Search | Public / No login needed | Global 100% remote junior tech roles |
| **[Wellfound](https://wellfound.com/jobs)** | Direct Live Feed | Public / No login needed | Seed-to-Series C tech startup roles |
| **[Ashby](https://jobs.ashbyhq.com)** | Official Public REST API | None / No API key needed | Modern high-growth AI and developer tooling startups |
| **[Greenhouse](https://boards.greenhouse.io)** | Official Public REST API | None / No API key needed | Leading engineering and tech firms |
| **[Lever](https://jobs.lever.co)** | Official Public REST API | None / No API key needed | Tech enterprises and scaling startups |

---

## 🎯 How Matching & Scoring Works

### Hard Filters (Pass / Fail)
Listings are immediately dropped if:
1. `work_mode` is not 100% remote.
2. **Senior Title Heuristic**: Any title containing `senior`, `sr`, `staff`, `principal`, `lead`, `director`, `manager`, `head`, or `vp` is rejected.
3. **Experience Requirement**: Description demands more than 2 years of experience.
4. `job_type` is not in `target_job_types`.

### Soft Scoring (0–100)
Surviving listings are scored based on:
* **65% — Skill Alignment**: Counts matches of your target skills in the job description.
* **20% — Title Relevance**: Evaluates lexical overlap against `target_titles`.
* **15% — Job Type Match**: Confirms compatibility with preferred employment type.

Only listings meeting or exceeding `MIN_MATCH_SCORE` (default: 35) are saved to the `.docx` document.

---

## 📊 Sample Terminal Output

```bash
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

  [100] Node-React Full Stack Web Application Developer @ Social Security Administration [LinkedIn] (remote, full-time)
  [100] Software Engineer - TypeScript @ Rollstack [LinkedIn] (remote, full-time)
  [100] Full Stack Engineer - Junior @ Breeze [LinkedIn] (remote, full-time)
  [100] Software Engineer @ Ewith.me [Wellfound] (remote, full-time)
  [ 93] Design Engineer, Site @ Infisical [Wellfound] (remote, full-time)
  [ 84] Junior/Mid full-stack Developer @ Spreadmonitor [LinkedIn] (remote, full-time)
  [ 77] Solutions Engineer, Growth @ Linear [Ashby (linear)] (remote, full-time)
  [ 68] Junior Full Stack Developer @ Options Consulting Solutions [LinkedIn] (remote, full-time)
  [ 68] Backend Engineer - Ingestion @ Posthog [Ashby (posthog)] (remote, full-time)
  [ 68] Software Engineer I, Fullstack @ Affirm [Greenhouse (affirm)] (remote, internship)
  [ 51] Software Engineer, Blockchain Platform Nodes @ Coinbase [Greenhouse (coinbase)] (remote, full-time)
  [ 35] Fullstack Engineer - Subscriptions @ Spotify [Lever (spotify)] (remote, full-time)

Done. Results written to: quaero_matched_jobs.docx
```

---

## ⏰ Automated Daily Run (Cron)

Schedule Quaero to automatically find fresh matches every weekday morning:

```bash
crontab -e
```

Add this line (runs Monday–Friday at 9:00 AM):
```bash
0 9 * * 1-5 cd /path/to/Quaero && .venv/bin/python main.py >> run.log 2>&1
```

---

## 📄 License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for details.

---

<div align="center">

Quaero is provided as a free utility for the developer community.
If it saves you time in your job search, consider giving it a ⭐ star on GitHub!

</div>
