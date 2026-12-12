"""Service layer for Quaero.

The modules in this package hold the pieces of the application that are shared
by the CLI (``main.py``) and the local web interface (``app.py``):

- ``config_service``  — merges defaults with per-account configuration overrides
- ``auth_service``    — hashes passwords and creates accounts
- ``job_fetcher``     — queries every enabled job source
- ``search_service``  — runs per-account searches in the background
- ``database``        — stores accounts and completed searches in SQLite
- ``export_service``  — creates a downloadable DOCX snapshot
- ``storage``        — atomic, permission-restricted JSON reads and writes
"""
