"""Account registration and authentication helpers.

Passwords are hashed with Werkzeug's ``generate_password_hash`` (scrypt by
default) and never stored or returned in plain text. The first account created
inherits the settings and search history from the old single-user version of the
app.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import threading

from werkzeug.security import check_password_hash, generate_password_hash

from services import config_service, database

log = logging.getLogger(__name__)

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

_register_lock = threading.Lock()


class RegistrationError(ValueError):
    """Raised when an account cannot be created."""


class UsernameTakenError(RegistrationError):
    """Raised when the chosen username already exists."""


def validate_registration(
    username: str, password: str, confirm_password: str
) -> list[str]:
    errors: list[str] = []
    if not USERNAME_PATTERN.fullmatch(username or ""):
        errors.append(
            "Use 3-32 characters: letters, numbers, dots, dashes, or underscores."
        )
    if len(password or "") < PASSWORD_MIN_LENGTH:
        errors.append(f"Use a password with at least {PASSWORD_MIN_LENGTH} characters.")
    if len(password or "") > PASSWORD_MAX_LENGTH:
        errors.append(f"Use a password with at most {PASSWORD_MAX_LENGTH} characters.")
    if password != confirm_password:
        errors.append("The two passwords do not match.")
    return errors


def register_user(username: str, password: str) -> dict:
    """Create an account, claiming legacy data for the very first one."""
    username = (username or "").strip()
    errors = validate_registration(username, password, password)
    if errors:
        raise RegistrationError(errors[0])

    password_hash = generate_password_hash(password)
    with _register_lock:
        is_first = database.count_users() == 0
        try:
            user = database.create_user(username, password_hash)
        except sqlite3.IntegrityError as exc:
            raise UsernameTakenError("That username is already taken.") from exc

        if is_first:
            try:
                database.claim_unowned_runs(user["id"])
                database.migrate_json_results(
                    config_service.LEGACY_RESULTS_PATH, user["id"]
                )
            except Exception:  # pragma: no cover - depends on local files
                log.exception("Could not migrate legacy search history")
            config_service.adopt_legacy_config(user["id"])
        else:
            config_service.ensure_user_config(user["id"])

    return user


def authenticate(username: str, password: str) -> dict | None:
    """Return the public account fields when the password is correct."""
    record = database.get_user_by_username((username or "").strip())
    if record is None:
        return None
    if not check_password_hash(record["password_hash"], password or ""):
        return None
    return {
        "id": record["id"],
        "username": record["username"],
        "created_at": record["created_at"],
    }
