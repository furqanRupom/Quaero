# Contributing to Quaero

> **Anyone can contribute to Quaero!** We'd love to have your contributions — every fix, feature, and idea helps make job searching easier for everyone.

Everyone is welcome here, whether you are fixing a typo, improving the UI, adding a job source, tightening the matcher, or proposing a bigger feature.

Quaero is a local-first, open-source job search dashboard for tech roles. The goal is simple: help people find relevant jobs with less noise and more control.

## Ways to contribute

- Report bugs or confusing behavior
- Suggest features or improvements
- Improve documentation
- Fix bugs
- Add or improve a job source
- Improve matching, filtering, or scoring
- Polish the dashboard UI/UX
- Add tests

If you are not sure where to start, open an issue describing what you want to work on. Small, focused contributions are very welcome.

## Before you start

- Please be respectful and constructive in issues, discussions, and pull requests.
- For larger changes, open an issue first so we can align on the approach before you spend a lot of time building it.
- Keep pull requests focused. Smaller PRs are easier to review and faster to merge.

## Local setup

### Requirements

- Python 3.9 or newer
- Node.js (only needed if you change `static/scss/main.scss`, because CI checks the compiled CSS)
- Network access to the job sources you enable

### Run the project

```bash
git clone https://github.com/furqanRupom/Quaero.git
cd Quaero
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>.

The CLI still works too:

```bash
python main.py
```

## Project structure

```text
Quaero/
├── app.py                  # Flask app entry point
├── main.py                 # CLI entry point
├── config.py               # Default configuration
├── matcher.py              # Filtering and scoring
├── doc_writer.py           # DOCX export
├── routes/                 # Web routes (pages, auth, API)
├── services/               # App logic (search, config, storage, DB, export)
├── job_sources/            # One adapter per job source
├── templates/              # Jinja2 templates
├── static/
│   ├── scss/main.scss      # Styles source
│   ├── css/main.css        # Compiled stylesheet (committed)
│   └── js/                 # Frontend JavaScript
├── tests/                  # Test suite
└── data/                   # Local runtime data (ignored)
```

## Making changes

1. Fork the repository and create a branch from `main`.
2. Make your changes.
3. Run the checks below.
4. Open a pull request with a clear description of what changed and why.

Example branch names:

- `fix/linkedin-timeout`
- `feat/add-new-source`
- `docs/improve-setup`

## Running checks

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Compile the Python modules (same check CI runs):

```bash
python -m compileall -q app.py config.py doc_writer.py main.py matcher.py routes services job_sources
```

Check JavaScript syntax:

```bash
for file in static/js/*.js; do node --check "$file"; done
```

If you changed `static/scss/main.scss`, rebuild the compiled CSS:

```bash
npx --yes sass@1.77.8 static/scss/main.scss static/css/main.css --style=compressed --no-source-map
```

CI verifies that `static/css/main.css` is up to date, so please include the compiled CSS when you change the SCSS source.

## Adding a new job source

New source adapters are one of the most useful contributions. A good starting point is to look at existing adapters in `job_sources/`.

When adding a source:

- Keep the adapter focused on fetching and normalizing listings.
- Follow the shape/fields used by existing sources so the matcher and UI can handle the results consistently.
- Handle network failures and unexpected responses gracefully (a failing source should not break the whole search).
- Respect the source's public API/RSS/feed behavior and avoid unnecessary requests.
- Add or update configuration/defaults and UI wiring as needed (`config.py`, settings/service wiring, and source registration).
- Add tests when practical, especially for parsing/normalization logic.

## Style and guidelines

- Keep changes consistent with the existing code style and project structure.
- Prefer clear, readable code over clever code.
- Avoid unrelated refactors in the same PR.
- Do not commit local/runtime data from `data/` (configs, DB, secrets, exports, caches, results).
- Do not commit credentials or personal API keys.
- If you change behavior or configuration, update the documentation (`README.md` and/or examples) as needed.

## Reporting bugs

When reporting a bug, please include:

- What you expected to happen
- What actually happened
- Steps to reproduce
- Your OS and Python version
- Relevant logs or error messages
- Which job source(s) were enabled (if the issue is source-specific)

If the issue is security-sensitive (for example, credentials or account exposure), please avoid posting secrets in a public issue. Share only the minimum safe details needed to reproduce the problem.

## Pull request checklist

Before opening a PR, please make sure:

- [ ] The change is focused and easy to review
- [ ] Tests pass locally
- [ ] Python compile check passes
- [ ] JS syntax check passes (if JS changed)
- [ ] Compiled CSS is updated (if SCSS changed)
- [ ] Docs/config examples are updated when needed
- [ ] No secrets or local `data/` files are included

## License

By contributing to Quaero, you agree that your contributions will be licensed under the [MIT License](LICENSE).

## Thank you

Every contribution matters. Thanks for helping make Quaero better for the community.
