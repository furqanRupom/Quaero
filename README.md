<div align="center">

<img src="quaero.png" alt="Quaero — Automated Tech Job Search" width="140" />

# Quaero

**Stop searching jobs manually. Let your skills do the hunting.**

Quaero is a local-first, self-hostable job search dashboard for tech roles. It
aggregates listings from LinkedIn, Wellfound, Greenhouse, Lever, Ashby,
Workable, We Work Remotely, Jobicy, Simplify's new-grad and internship boards,
Remote OK, and optionally Adzuna, removes the noise, and ranks every remaining
listing against your skills and experience guardrails.

Every account gets a private profile, Adzuna credentials, live search, and saved
history. Run Quaero locally from the web dashboard or the command line, or
deploy it with the included Render Blueprint.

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
- Shows the matches in the dashboard and exports them to a clean DOCX.

Everything can run on your machine. The web server binds to `127.0.0.1` by
default, and no profile data, results, or API credentials are sent anywhere
except the job boards you choose to query. When you deploy it, each person who
signs up gets a private profile, credentials, search run, and history.

## Features

- **Private accounts** — register, sign in, and keep your profile, Adzuna
  credentials, live search, and saved history separate from everyone else.
- **Web dashboard** — start searches, watch live progress per source, and see
  the top matches appear without reloading the page.
- **Dynamic settings** — edit target titles, skills, experience level, work
  modes, employment types, locations, source toggles, limits, thresholds, and
  guardrails from the browser. Changes persist per account.
- **Filterable results** — search by text, set a minimum score, filter by source,
  employment type, or inferred career level (internship, entry-level, junior,
  mid, senior), and sort by score, date, company, or title.
- **DOCX export** — download the current match set from the dashboard or results
  page. The CLI still appends to its document as before.
- **Background searches** — network requests run in a daemon thread per account,
  so the UI stays responsive and the last successful results remain available
  if a run fails.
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

Open <http://127.0.0.1:5000> in your browser. Register the first account, open
**Settings**, adjust your profile, and save. Then press **Start search**.

The first account created inherits any settings and search history from the old
single-user version of the app, including `data/user_config.json` and
`data/search_results.json`. Later accounts start with defaults and empty
history.

## Using the dashboard

The sidebar shows the signed-in account and a **Sign out** button. Each account
has its own settings, live search, and history, so two people can use the same
deployment without seeing each other's data.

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

The original CLI still works and uses the same search pipeline:

```bash
python main.py
```

Matches print to the terminal and are appended to `quaero_matched_jobs.docx`
(the path is set by `OUTPUT_DOCX_PATH` in `config.py`). The CLI reads
`data/user_config.json` and the built-in defaults; each web account stores its
own settings under `data/users/<id>/`, so dashboard changes do not rewrite the
CLI profile.

### Optional US search with The [Jobs API](https://thejobsapi.com/)

**Try with free sample jobs** using `python main.py --thejobsapi sample`. Quaero scores a
shared sample of 500 US jobs refreshed daily at midnight UTC. No key or profile data is sent.
This preview leaves your DOCX untouched. With narrow filters there may be no matches.

**Connect your account** by setting `THEJOBSAPI_KEY` in your shell and running
`python main.py --thejobsapi account`. This sends your role title in one US search
for up to 30 listings and writes matches to your usual DOCX. Full search has a free
14-day trial, then requires a subscription.

Both commands use just this source for one run. Neither changes the dashboard or saved settings.

## Configuration precedence

The CLI layers configuration in this order:

1. **`config.py`** — the built-in defaults, including your profile, source
   limits, guardrails, and scoring thresholds.
2. **`data/user_config.json`** — optional local overrides used by the CLI.

The web dashboard keeps a private override file per account at
`data/users/<account_id>/user_config.json`, merged over the same defaults. A
new account's file starts as `{}` so edits to `config.py` stay live until that
account saves settings. **Restore defaults** in the dashboard resets only the
signed-in account.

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
| `data/quaero.db`              | SQLite accounts and per-account search history                 |
| `data/users/<id>/user_config.json` | One account's private settings and Adzuna credentials      |
| `data/user_config.json`       | Legacy/CLI configuration overrides                             |
| `data/search_state/<id>.json` | One account's current or last search progress                  |
| `data/search_state.json`      | Legacy single-user search progress                             |
| `data/search_results.json`    | Legacy result snapshot, imported into the first account once   |
| `data/secret_key`             | Generated Flask session secret when `QUAERO_SECRET_KEY` is unset |
| `data/exports/`               | Generated DOCX snapshots                                       |
| `quaero_matched_jobs.docx`    | CLI output document (appended on each run)                     |

Account settings, the SQLite database, session secrets, and generated result
files are ignored by Git and written with owner-only permissions. API
credentials are never returned to the browser: the Settings API exposes only
whether a value is set. Passwords are stored as scrypt hashes, never in plain
text.

### Accounts and search history

Registration is open to anyone who can reach the app. Usernames are 3–32
letters, numbers, dots, dashes, or underscores, and passwords must be at least
8 characters. Sign-in and registration are rate-limited per client address.
The session cookie is HTTP-only and `SameSite=Lax`; set
`QUAERO_COOKIE_SECURE=1` when serving over HTTPS.

Completed searches are stored in `data/quaero.db` with the standard-library
`sqlite3` module. The schema keeps accounts in `users`, one row per run in
`search_runs`, and one row per matched or near-miss listing in `search_jobs`.
Every run is tied to the account that started it, and history API calls only
read or delete that account's rows. Per-source reports and score breakdowns are
stored as JSON columns because they are run-specific metadata rather than values
used in queries.

When the first account is created, runs saved before accounts existed are
attached to it, and an existing `data/search_results.json` snapshot is imported
once. The original JSON file is left untouched. A marker in the `app_meta` table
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
│   ├── auth.py                ← Register, sign-in, and sign-out
│   └── api.py                 ← JSON API
├── services/
│   ├── auth_service.py        ← Password hashing and account creation
│   ├── config_service.py      ← Merge, validate, persist per-account configuration
│   ├── job_fetcher.py         ← Query every enabled source
│   ├── search_service.py      ← Per-account background search manager
│   ├── database.py            ← SQLite schema, accounts, CRUD, and JSON migration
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
├── tests/test_app.py          ← Flask, auth, and SQLite smoke tests
├── data/                      ← Local config and results (ignored, except the example)
├── .github/workflows/ci.yml   ← CI tests and Render deploy hook
├── render.yaml                ← Render Blueprint
├── requirements.txt
└── .gitignore
```

## Environment variables

| Variable                 | Default            | Purpose                                      |
| :----------------------- | :----------------- | :------------------------------------------- |
| `QUAERO_HOST`            | `127.0.0.1`        | Bind address. Keep the default for local use. |
| `QUAERO_PORT`            | `5000`             | HTTP port                                    |
| `QUAERO_DEBUG`           | `0`                | Set to `1` for Flask debug output            |
| `QUAERO_DATA_DIR`        | `./data`           | Location for settings, state, and history    |
| `QUAERO_DB_PATH`         | `./data/quaero.db` | SQLite accounts and history database         |
| `QUAERO_SECRET_KEY`      | generated          | Flask session signing key. Set a stable value in production. |
| `QUAERO_COOKIE_SECURE`   | `0`                | Set to `1` to mark the session cookie HTTPS-only |
| `QUAERO_LOG_LEVEL`       | `INFO`             | Python logging level                         |

Example:

```bash
QUAERO_PORT=5050 python app.py
```

The app listens on the loopback interface by default and requires an account to
use. Keep it on localhost for personal use, or deploy it with HTTPS and
`QUAERO_COOKIE_SECURE=1` when other people will sign in.

## Deploy on Render

### Blueprint (recommended)

The repository includes a Render Blueprint (`render.yaml`) and a GitHub Actions
workflow (`.github/workflows/ci.yml`). The Blueprint sets the build command, the
single-worker start command, the health check, the Python version, and the
session environment variables.

1. In Render, choose **New → Blueprint**, select this repository, and apply
   `render.yaml`.
2. Copy the service's **Deploy Hook** URL, then add it in GitHub under
   **Settings → Secrets and variables → Actions** as `RENDER_DEPLOY_HOOK_URL`.
3. Push to `main`. GitHub Actions runs the test suite first, then calls the
   Render deploy hook only if the tests pass.

### Manual web service

If you use Render's **New → Web Service** form instead, set:

| Setting | Value |
| :--- | :--- |
| Name | `Quaero` |
| Environment | `Production` |
| Language | `Python 3` |
| Branch | `main` |
| Region | Your preferred region |
| Root Directory | Leave blank |
| Build Command | `python -m pip install --upgrade pip && pip install -r requirements.txt` |
| Start Command | `gunicorn --workers 1 --threads 8 --timeout 120 --bind 0.0.0.0:$PORT app:app` |
| Health Check Path | `/healthz` |
| Auto-Deploy | `No`, if deploying through the GitHub Actions hook |

Add these environment variables:

| Key | Value |
| :--- | :--- |
| `PYTHON_VERSION` | `3.12.8` |
| `QUAERO_LOG_LEVEL` | `INFO` |
| `QUAERO_COOKIE_SECURE` | `1` |
| `QUAERO_SECRET_KEY` | Generate a long random value |

The autofilled `gunicorn your_application.wsgi` start command is not correct for
Quaero. Keep **one worker**: the background search manager lives inside the
process and multiple workers would not share its state.

Render starts the app with a single Gunicorn worker because the background
search thread lives inside the process. The app binds to Render's `$PORT` and
exposes `/healthz` for health checks.

The service is public: anyone with the Render URL can register an account.
Accounts are isolated from each other, but registration is open, so treat the
URL as you would any small public web app. Passwords are hashed and sessions are
signed with `QUAERO_SECRET_KEY` (generated by the Blueprint).

The default configuration uses Render's free plan, whose filesystem is
ephemeral. **Accounts, saved settings, search history, cached source data, and
exports reset whenever the service redeploys or spins down after inactivity.**
Stable sessions also require a stable secret; Render generates one per service,
but the temporary filesystem still loses the database and account records. To
keep them, change `plan` to `starter` in `render.yaml`, add a persistent disk,
and mount it at a writable path such as `/var/data`; then set `QUAERO_DATA_DIR`
to that mount path. Set `QUAERO_SECRET_KEY` to a fixed secret as well. Job
sources are also rate-limited from shared datacenter IPs, so a search may return
fewer results than it does locally.

If you prefer Render's own auto-deploy, set `autoDeploy: true` in `render.yaml`
and remove or keep the deploy job as you like.

## Development

The stylesheet is generated from SCSS. After editing
`static/scss/main.scss`, rebuild it:

```bash
npx --yes sass@1.77.8 static/scss/main.scss static/css/main.css --style=compressed --no-source-map
```

The frontend is plain HTML, CSS, and JavaScript. There is no bundler and no
JavaScript build step.

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```

Tests use a temporary data directory. They cover the public health check,
login-gated pages and API, registration/login/logout, CSRF, account isolation
for settings and history, legacy-data migration, and SQLite history
save/read/delete/clear behavior.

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

**Settings changes are not reflected in the CLI.** The CLI reads
`data/user_config.json`, while each web account has its own file under
`data/users/<id>/`. Edit the CLI file or `config.py` if you want both to use the
same profile.

**I forgot my password.** Quaero has no email delivery, so there is no
self-service reset. Delete the account and register again, or remove its row
from `data/quaero.db` and let the person create a new account. On Render's free
plan, redeploying also resets all accounts.

## License

MIT — see [LICENSE](LICENSE).

<div align="center">

If Quaero saved you time, a ⭐ on GitHub goes a long way. Thanks for checking it out!

</div>
