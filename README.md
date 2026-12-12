<div align="center">

<img src="quaero.png" alt="Quaero — Automated Tech Job Search" width="140" />

# Quaero

**Stop searching jobs manually. Let your skills do the hunting.**

Quaero is a local-first job search tool for tech roles. It aggregates listings from
LinkedIn, Wellfound, Greenhouse, Lever, Ashby, Workable, We Work Remotely,
Jobicy, Simplify's new-grad and internship boards, Remote OK, and optionally
Adzuna, removes the noise, and ranks every remaining listing against your skills
and experience guardrails. Use it from a clean web dashboard or the original
command line.

[![Python Version](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Portals](https://img.shields.io/badge/Portals-LinkedIn%20%7C%20Wellfound%20%7C%20Greenhouse%20%7C%20Lever%20%7C%20Ashby%20%7C%20Workable%20%7C%20WWR%20%7C%20Jobicy%20%7C%20Simplify%20%7C%20RemoteOK-purple.svg)](#supported-sources)

</div>

## What Quaero does

Most job boards have the same problems: duplicate listings, stale postings,
"junior" roles that secretly require five years of experience, and remote jobs
that turn out to be on-site. Quaero goes straight to the source and filters
before you ever see a listing:

- Queries every enabled job source and removes duplicate postings.
- Drops listings outside your work modes and employment types.
- Removes senior titles, stale postings, and roles above your experience ceiling.
- Scores the rest against your target titles and technical skills.
- Shows the matches in a local dashboard and exports them to a clean DOCX.

Everything runs on your machine. The web server binds to `127.0.0.1` by default,
and no profile data, results, or API credentials are sent anywhere except the
job boards you choose to query.

## Features

- **Web dashboard** — start searches, watch live progress per source, and see
  the top matches appear without reloading the page.
- **Dynamic settings** — edit target titles, skills, experience level, work
  modes, employment types, locations, source toggles, limits, thresholds, and
  guardrails from the browser. Changes persist locally.
- **Filterable results** — search by text, set a minimum score, filter by source,
  employment type, or inferred career level (internship, entry-level, junior,
  mid, senior), and sort by score, date, company, or title.
- **DOCX export** — download the current match set from the dashboard or results
  page. The CLI still appends to its document as before.
- **Background searches** — network requests run in a daemon thread, so the UI
  stays responsive and the last successful results remain available if a run
  fails.
- **Dark and light themes** — dark by default, with the preference stored in the
  browser.

## Supported sources

| Source         | How Quaero accesses it         | Best for                                                     |
| :------------- | :----------------------------- | :----------------------------------------------------------- |
| **LinkedIn**   | Public guest search (no login) | Broad global reach, diverse companies                        |
| **Wellfound**  | Live job feed (no API key)     | Seed to Series C tech startups                               |
| **Ashby**      | Official public REST API       | AI companies and dev tooling (Linear, OpenAI, PostHog, Sentry) |
| **Greenhouse** | Official public REST API       | Mid-to-large engineering companies (Stripe, Figma, Coinbase) |
| **Lever**      | Official public REST API       | Tech enterprises and scaling startups (Spotify, Palantir)    |
| **Workable**   | Official public job search API | Thousands of employers, with remote/employment metadata     |
| **We Work Remotely** | Public RSS feeds         | Curated remote-only tech roles                              |
| **Jobicy**     | Official public JSON API       | Curated remote jobs with type and seniority metadata        |
| **Simplify New Grad** | Community GitHub JSON board | Curated new-grad software, AI/ML, and data roles          |
| **Simplify Internships** | Community GitHub JSON board | Curated tech internships, updated continuously         |
| **RemoteOK**   | Official public JSON API       | Curated remote tech roles, with full descriptions           |
| **Adzuna**     | Official REST API (optional)   | Broader aggregator coverage; requires free API credentials   |

Every source above except Adzuna needs no API keys. Adzuna is disabled by
default and only runs after you add an App ID and App key in **Settings**.

Simplify's boards do not publish long descriptions, so those listings are
scored on title and employment type alone rather than being penalised for a
missing skills section. The JSON feeds are cached under `data/cache/` for 30
minutes to avoid re-downloading them on every search.

## Requirements

- Python 3.9 or newer
- Network access to the job sources you enable

Search history uses Python's built-in SQLite module, so there is no database
server to install. No Node.js runtime, Docker, or external UI framework is
required either. The compiled CSS is committed to the repository, so the
dashboard works out of the box.

## Quick start

```bash
git clone https://github.com/furqanRupom/Quaero.git
cd Quaero
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000> in your browser.

The first visit creates `data/user_config.json` as an empty override file. Open
**Settings**, adjust your profile, and save. Then press **Start search**.

## Using the dashboard

### Dashboard

Shows your active profile, live search progress, per-source status, search
statistics, and the latest matches. **Start search** runs the pipeline in the
background; **Export DOCX** downloads the current match set.

### Results

Lists every matched listing from the selected search run. Filter by keyword,
minimum score, source, or employment type; sort by best match, newest posting,
company, or title. Each card links to the original posting and shows the match
score, matched skills, and score breakdown.

Every completed run is stored in SQLite and listed under **Search history**. Use
**View** to reopen an earlier run or the trash button to delete just that run.
Results survive a failed or interrupted search. If a new run fails, the previous
successful results stay visible and the error is shown in the UI.

### Settings

All configuration lives here:

- Primary role title and target job titles
- Technical skills
- Experience level and per-level experience ceilings
- Remote, hybrid, and on-site preferences
- Internship, full-time, part-time, and contract types
- Preferred locations (LinkedIn searches up to five; Adzuna uses the first)
- Source toggles and per-source listing limits
- Adzuna country code and optional API credentials
- Maximum posting age and senior-exclusion phrases
- Minimum match score, minimum skills and title percentages, skill target
- Advanced score weights (must add up to `1.0`)
- Optional custom Greenhouse, Lever, and Ashby company slugs

**Restore defaults** removes your saved overrides, so `config.py` becomes
authoritative again.

## Command-line usage

The original CLI still works and uses the same effective configuration as the
web dashboard:

```bash
python main.py
```

Matches print to the terminal and are appended to `quaero_matched_jobs.docx`
(the path is set by `OUTPUT_DOCX_PATH` in `config.py`). If you save settings in
the dashboard, the CLI picks them up immediately.

## Configuration precedence

Quaero layers configuration in this order:

1. **`config.py`** — the built-in defaults, including your profile, source
   limits, guardrails, and scoring thresholds.
2. **`data/user_config.json`** — local overrides saved from the Settings page.

The merged result is the effective configuration used by both the web app and
the CLI. The file starts as `{}` so edits to `config.py` remain live until you
save settings in the dashboard. After that, the saved file takes precedence.
Delete it (or use **Restore defaults**) to return to `config.py` values.

Example of a minimal override file is available at
`data/user_config.example.json`.

## How matching works

Every listing passes through two stages before it reaches your results.

**Stage 1 — Hard filters.** A listing is dropped immediately if any of these are
true:

- Its work mode is not in your selected work preferences.
- Its employment type is not in your selected job types.
- Its title contains a seniority word such as `senior`, `staff`, `principal`,
  `lead`, `director`, `manager`, `head`, or `vp`.
- Its description matches one of your senior-exclusion phrases.
- Its description requires more experience than your level allows.
- It is older than your maximum posting age.

**Stage 2 — Scoring.** Surviving listings get a 0–100 match score:

- **50%** — how many of your target skills appear in the listing.
- **35%** — how closely the title matches your target titles.
- **15%** — whether the employment type matches your targets.

A listing must also meet your minimum skills percentage and minimum title
relevance, then reach the overall minimum score. The defaults are `60` for all
three thresholds, with four matched skills counting as a full skills score. All
of these values are editable in **Settings**.

## Data files

| Path                          | Purpose                                                        |
| :---------------------------- | :------------------------------------------------------------- |
| `data/user_config.json`       | Local configuration overrides, including Adzuna credentials    |
| `data/quaero.db`              | SQLite search history: runs, listings, stats, and sources      |
| `data/search_state.json`      | Current or last search progress and per-source status          |
| `data/search_results.json`    | Legacy result snapshot, imported into SQLite once              |
| `data/exports/`               | Generated DOCX snapshots                                       |
| `quaero_matched_jobs.docx`    | CLI output document (appended on each run)                     |

`data/user_config.json`, the SQLite database, and the generated result files are
ignored by Git and written with owner-only permissions. API credentials are
never returned to the browser: the Settings API exposes only whether a value is
set.

### Search history

Completed searches are stored in `data/quaero.db` with the standard-library
`sqlite3` module. The schema keeps one row per run in `search_runs` and one row
per matched or near-miss listing in `search_jobs`, linked by a cascading foreign
key. Per-source reports and score breakdowns are stored as JSON columns because
they are run-specific metadata rather than values used in queries.

On first startup, an existing `data/search_results.json` snapshot is imported
once and the original file is left untouched. A marker in the `app_meta` table
prevents the same snapshot from being re-imported after you clear history.

The JSON API exposes the history as well:

| Endpoint                        | Purpose                                      |
| :------------------------------ | :------------------------------------------- |
| `GET /api/history`              | List recent runs (`limit`, `offset`)         |
| `GET /api/history/<run_id>`     | Read one run with its listings               |
| `DELETE /api/history/<run_id>`  | Delete one run and its listings              |
| `GET /api/results?run_id=<id>`  | Load a specific run for the results page     |
| `POST /api/results/clear`       | Clear all saved runs                         |

## Project structure

```
Quaero/
├── app.py                     ← Local Flask application
├── main.py                    ← Original CLI entry point
├── config.py                  ← Default configuration
├── matcher.py                 ← Hard filters and scoring engine
├── doc_writer.py              ← DOCX formatting
├── routes/
│   ├── pages.py               ← Dashboard, results, and settings pages
│   └── api.py                 ← JSON API
├── services/
│   ├── config_service.py      ← Merge, validate, persist configuration
│   ├── job_fetcher.py         ← Query every enabled source
│   ├── search_service.py      ← Background search manager and result loading
│   ├── database.py            ← SQLite schema, CRUD, and JSON migration
│   ├── export_service.py      ← DOCX snapshots for the web app
│   └── storage.py             ← Atomic JSON helpers
├── job_sources/
│   ├── linkedin_api.py        ← LinkedIn guest search adapter
│   ├── wellfound_api.py       ← Wellfound startup jobs adapter
│   ├── ashby_api.py           ← Ashby ATS adapter
│   ├── greenhouse_api.py      ← Greenhouse ATS adapter
│   ├── lever_api.py           ← Lever ATS adapter
│   ├── workable_api.py        ← Workable public job search adapter
│   ├── weworkremotely_api.py  ← We Work Remotely RSS adapter
│   ├── jobicy_api.py          ← Jobicy public remote jobs adapter
│   ├── simplify_api.py        ← Simplify new-grad + internship boards
│   ├── remoteok_api.py        ← Remote OK public remote jobs adapter
│   └── adzuna_api.py          ← Optional Adzuna aggregator
├── templates/                 ← Jinja2 pages and icons
├── static/
│   ├── css/main.css           ← Compiled stylesheet
│   ├── scss/main.scss         ← Source styles
│   └── js/                    ← Dashboard, results, and settings logic
├── data/                      ← Local config and results (ignored, except the example)
├── requirements.txt
└── .gitignore
```

## Environment variables

| Variable           | Default     | Purpose                                      |
| :----------------- | :---------- | :------------------------------------------- |
| `QUAERO_HOST`      | `127.0.0.1` | Bind address. Keep the default for local use. |
| `QUAERO_PORT`      | `5000`      | HTTP port                                    |
| `QUAERO_DEBUG`     | `0`         | Set to `1` for Flask debug output            |
| `QUAERO_DATA_DIR`  | `./data`    | Location for config, state, and results      |
| `QUAERO_DB_PATH`   | `./data/quaero.db` | SQLite search history database         |
| `QUAERO_LOG_LEVEL` | `INFO`      | Python logging level                         |

Example:

```bash
QUAERO_PORT=5050 python app.py
```

The app has no authentication because it listens only on the loopback interface.
Do not bind it to a public address without putting an authenticated reverse proxy
in front of it.

## Development

The stylesheet is generated from SCSS. After editing
`static/scss/main.scss`, rebuild it:

```bash
npx --yes sass@1.77.8 static/scss/main.scss static/css/main.css --style=compressed --no-source-map
```

The frontend is plain HTML, CSS, and JavaScript. There is no bundler and no
JavaScript build step.

## Troubleshooting

**The page does not load.** Make sure `python app.py` is still running and that
you opened <http://127.0.0.1:5000>. If the port is busy, set
`QUAERO_PORT` to another value.

**A source fails.** Job boards occasionally rate-limit or change their markup.
The other sources still run, and the source breakdown in the dashboard shows
which one failed. Try again later or disable that source in Settings.

**No matches.** Loosen the guardrails: lower the minimum match score, lower the
skills or title percentage, add more target skills or title variants, or increase
the maximum posting age. The dashboard shows a rejection breakdown for the last
run.

**Adzuna is skipped.** Enable it in Settings and add both an App ID and App key.
If it is the only enabled source, a search will not start without credentials.

**Settings changes are not reflected in the CLI.** Both use the same effective
configuration. Check that `data/user_config.json` exists and that the app can
write to the `data/` directory.

## License

MIT — see [LICENSE](LICENSE).

<div align="center">

If Quaero saved you time, a ⭐ on GitHub goes a long way. Thanks for checking it out!

</div>
