"""Service layer for Quaero.

The modules in this package hold the pieces of the application that are shared
by the CLI (``main.py``) and the local web interface (``app.py``):

- ``config_service``  — merges ``config.py`` defaults with ``data/user_config.json``
- ``job_fetcher``     — queries every enabled job source
- ``search_service``  — runs searches in the background and persists results
- ``export_service``  — creates a downloadable DOCX snapshot
- ``storage``        — atomic, permission-restricted JSON reads and writes
"""
