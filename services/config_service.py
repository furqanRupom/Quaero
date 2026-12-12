"""Configuration loading, validation, and persistence.

``config.py`` remains the source of default values. The CLI layers the legacy
``data/user_config.json`` on top of those defaults. Each web account has a
private override file under ``data/users/<id>/user_config.json`` instead. The
merged result is that account's *effective* configuration.

The public JSON sent to the browser never contains API credentials.
"""

from __future__ import annotations

import copy
import logging
import os
import threading
from pathlib import Path
from typing import Any

import config as default_config
from services.storage import read_json, write_json_atomic

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("QUAERO_DATA_DIR", BASE_DIR / "data")).expanduser()
USER_CONFIG_PATH = DATA_DIR / "user_config.json"
LEGACY_RESULTS_PATH = DATA_DIR / "search_results.json"

PROFICIENCY_LEVELS = ["Intern", "Entry-Level", "Junior", "Mid-Level"]
WORK_MODES = ["remote", "hybrid", "on-site"]
JOB_TYPES = ["internship", "full-time", "part-time", "contract"]
SOURCE_KEYS = [
    "linkedin",
    "wellfound",
    "greenhouse",
    "lever",
    "ashby",
    "workable",
    "weworkremotely",
    "jobicy",
    "simplify_newgrad",
    "simplify_internships",
    "remoteok",
    "adzuna",
]
ATS_SOURCE_KEYS = ["greenhouse", "lever", "ashby"]

SOURCE_LABELS = {
    "linkedin": "LinkedIn",
    "wellfound": "Wellfound",
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "ashby": "Ashby",
    "workable": "Workable",
    "weworkremotely": "We Work Remotely",
    "jobicy": "Jobicy",
    "simplify_newgrad": "Simplify New Grad",
    "simplify_internships": "Simplify Internships",
    "remoteok": "RemoteOK",
    "adzuna": "Adzuna",
}

SOURCE_DESCRIPTIONS = {
    "linkedin": "Public guest search across global job listings.",
    "wellfound": "Remote-first roles at startups and scale-ups.",
    "greenhouse": "Public ATS boards from product and engineering companies.",
    "lever": "Public ATS boards from enterprises and growing startups.",
    "ashby": "Public ATS boards, especially modern AI and dev-tool companies.",
    "workable": "Public Workable job search across thousands of employers.",
    "weworkremotely": "Curated remote tech jobs from public RSS feeds.",
    "jobicy": "Curated remote jobs from Jobicy's public API.",
    "simplify_newgrad": "Curated new-grad roles from Simplify's community GitHub board.",
    "simplify_internships": "Curated tech internships from Simplify's community GitHub board.",
    "remoteok": "Curated remote tech jobs from Remote OK's public API.",
    "adzuna": "Optional aggregator. Requires free Adzuna API credentials.",
}

_lock = threading.RLock()


class ConfigValidationError(ValueError):
    """Raised when a submitted configuration is not usable."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("Configuration is invalid.")


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------


def _default_locations(profile: dict) -> list[str]:
    locations = profile.get("locations")
    cleaned = _clean_string_list(locations) if isinstance(locations, list) else []
    if cleaned:
        return cleaned
    single = str(profile.get("location") or "").strip()
    return [single] if single else ["Worldwide"]


def _default_config() -> dict:
    profile = copy.deepcopy(getattr(default_config, "PROFILE", {}))

    return {
        "profile": {
            "role_title": profile.get("role_title", "Full Stack Developer"),
            "target_titles": list(profile.get("target_titles", [])),
            "proficiency_level": profile.get("proficiency_level", "Junior"),
            "work_preferences": list(profile.get("work_preferences", ["remote"])),
            "target_job_types": list(profile.get("target_job_types", JOB_TYPES)),
            "target_skills": list(profile.get("target_skills", [])),
            "locations": _default_locations(profile),
        },
        "sources": {
            "linkedin": {
                "enabled": bool(getattr(default_config, "ENABLE_LINKEDIN", True)),
                "limit": getattr(default_config, "LINKEDIN_LIMIT", 25),
            },
            "wellfound": {
                "enabled": bool(getattr(default_config, "ENABLE_WELLFOUND", True)),
                "limit": getattr(default_config, "WELLFOUND_LIMIT", 25),
            },
            "greenhouse": {
                "enabled": bool(getattr(default_config, "ENABLE_GREENHOUSE", True)),
                "limit": getattr(default_config, "GREENHOUSE_LIMIT", 50),
            },
            "lever": {
                "enabled": bool(getattr(default_config, "ENABLE_LEVER", True)),
                "limit": getattr(default_config, "LEVER_LIMIT", 30),
            },
            "ashby": {
                "enabled": bool(getattr(default_config, "ENABLE_ASHBY", True)),
                "limit": getattr(default_config, "ASHBY_LIMIT", 30),
            },
            "workable": {
                "enabled": bool(getattr(default_config, "ENABLE_WORKABLE", True)),
                "limit": getattr(default_config, "WORKABLE_LIMIT", 30),
            },
            "weworkremotely": {
                "enabled": bool(
                    getattr(default_config, "ENABLE_WEWORKREMOTELY", True)
                ),
                "limit": getattr(default_config, "WEWORKREMOTELY_LIMIT", 30),
            },
            "jobicy": {
                "enabled": bool(getattr(default_config, "ENABLE_JOBICY", True)),
                "limit": getattr(default_config, "JOBICY_LIMIT", 30),
            },
            "simplify_newgrad": {
                "enabled": bool(
                    getattr(default_config, "ENABLE_SIMPLIFY_NEWGRAD", True)
                ),
                "limit": getattr(default_config, "SIMPLIFY_NEWGRAD_LIMIT", 30),
            },
            "simplify_internships": {
                "enabled": bool(
                    getattr(default_config, "ENABLE_SIMPLIFY_INTERNSHIPS", True)
                ),
                "limit": getattr(default_config, "SIMPLIFY_INTERNSHIPS_LIMIT", 30),
            },
            "remoteok": {
                "enabled": bool(getattr(default_config, "ENABLE_REMOTEOK", True)),
                "limit": getattr(default_config, "REMOTEOK_LIMIT", 30),
            },
            "adzuna": {
                "enabled": bool(getattr(default_config, "ENABLE_ADZUNA", False)),
                "limit": getattr(
                    default_config,
                    "ADZUNA_LIMIT",
                    getattr(default_config, "RESULTS_PER_SOURCE", 30),
                ),
                "country_code": getattr(default_config, "ADZUNA_COUNTRY_CODE", "us"),
                "app_id": getattr(default_config, "ADZUNA_APP_ID", ""),
                "app_key": getattr(default_config, "ADZUNA_APP_KEY", ""),
            },
        },
        "guardrails": {
            "max_years_by_level": dict(
                getattr(
                    default_config,
                    "MAX_YEARS_EXPERIENCE_BY_LEVEL",
                    {"Intern": 0, "Entry-Level": 1, "Junior": 2, "Mid-Level": 4},
                )
            ),
            "senior_exclusion_phrases": list(
                getattr(default_config, "SENIOR_EXCLUSION_PHRASES", [])
            ),
            "max_posting_age_days": getattr(default_config, "MAX_POSTING_AGE_DAYS", 30),
        },
        "scoring": {
            "min_match_score": getattr(default_config, "MIN_MATCH_SCORE", 60),
            "min_skills_pct": getattr(default_config, "MIN_SKILLS_MATCH_PCT", 60),
            "min_title_pct": getattr(default_config, "MIN_TITLE_MATCH_PCT", 60),
            "skill_match_target": getattr(default_config, "SKILL_MATCH_TARGET", 4),
            "weights": dict(
                getattr(
                    default_config,
                    "SCORE_WEIGHTS",
                    {"skills": 0.50, "title_relevance": 0.35, "job_type_match": 0.15},
                )
            ),
        },
        "company_lists": {
            "greenhouse": _as_optional_list(
                getattr(default_config, "GREENHOUSE_COMPANIES", None)
            ),
            "lever": _as_optional_list(getattr(default_config, "LEVER_COMPANIES", None)),
            "ashby": _as_optional_list(getattr(default_config, "ASHBY_COMPANIES", None)),
        },
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _as_optional_list(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",")]
    if not isinstance(value, (list, tuple, set)):
        return None
    cleaned = _clean_string_list(list(value))
    return cleaned or None


def _clean_string_list(
    values: Any,
    *,
    allowed: list[str] | tuple[str, ...] | None = None,
    max_items: int = 250,
    max_length: int = 160,
) -> list[str]:
    if not isinstance(values, (list, tuple, set)):
        return []

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        if not isinstance(raw, str):
            continue
        value = " ".join(raw.split()).strip()
        if not value:
            continue
        if allowed is not None and value not in allowed:
            continue
        if len(value) > max_length:
            value = value[:max_length].rstrip()
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(value)
        if len(cleaned) >= max_items:
            break
    return cleaned


def _to_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def _to_float(value: Any, default: float, minimum: float, maximum: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def _deep_merge(base: Any, override: Any) -> Any:
    """Recursively merge known keys, replacing lists and scalar values."""
    if isinstance(base, dict) and isinstance(override, dict):
        result = copy.deepcopy(base)
        for key, value in override.items():
            if key in result:
                result[key] = _deep_merge(result[key], value)
        return result
    return copy.deepcopy(override)


def _normalize(raw: dict) -> dict:
    """Coerce a merged configuration into the shape the rest of Quaero expects."""
    defaults = _default_config()

    profile_raw = raw.get("profile") if isinstance(raw.get("profile"), dict) else {}
    profile = {
        "role_title": str(profile_raw.get("role_title", defaults["profile"]["role_title"]))
        .strip()[:120]
        or defaults["profile"]["role_title"],
        "target_titles": _clean_string_list(
            profile_raw.get("target_titles", defaults["profile"]["target_titles"]),
            max_items=150,
            max_length=120,
        )
        or copy.deepcopy(defaults["profile"]["target_titles"]),
        "proficiency_level": profile_raw.get("proficiency_level")
        if profile_raw.get("proficiency_level") in PROFICIENCY_LEVELS
        else defaults["profile"]["proficiency_level"],
        "work_preferences": _clean_string_list(
            profile_raw.get("work_preferences", defaults["profile"]["work_preferences"]),
            allowed=WORK_MODES,
            max_items=10,
            max_length=30,
        )
        or copy.deepcopy(defaults["profile"]["work_preferences"]),
        "target_job_types": _clean_string_list(
            profile_raw.get("target_job_types", defaults["profile"]["target_job_types"]),
            allowed=JOB_TYPES,
            max_items=10,
            max_length=30,
            )
        or copy.deepcopy(defaults["profile"]["target_job_types"]),
        "target_skills": _clean_string_list(
            profile_raw.get("target_skills", defaults["profile"]["target_skills"]),
            max_items=150,
            max_length=80,
        )
        or copy.deepcopy(defaults["profile"]["target_skills"]),
        "locations": _clean_string_list(
            profile_raw.get("locations", defaults["profile"]["locations"]),
            max_items=20,
            max_length=120,
        )
        or ["Worldwide"],
    }

    sources_raw = raw.get("sources") if isinstance(raw.get("sources"), dict) else {}
    sources: dict[str, dict] = {}
    for key in SOURCE_KEYS:
        source_defaults = defaults["sources"][key]
        source_raw = (
            sources_raw.get(key) if isinstance(sources_raw.get(key), dict) else {}
        )
        entry = {
            "enabled": bool(source_raw.get("enabled", source_defaults["enabled"])),
            "limit": _to_int(
                source_raw.get("limit", source_defaults["limit"]), 30, 1, 500
            ),
        }
        if key == "adzuna":
            code = str(
                source_raw.get("country_code", source_defaults.get("country_code", "us"))
            ).strip().lower()
            entry["country_code"] = code if len(code) == 2 and code.isalpha() else "us"
            entry["app_id"] = str(
                source_raw.get("app_id", source_defaults.get("app_id", ""))
            ).strip()
            entry["app_key"] = str(
                source_raw.get("app_key", source_defaults.get("app_key", ""))
            ).strip()
        sources[key] = entry

    guardrails_raw = (
        raw.get("guardrails") if isinstance(raw.get("guardrails"), dict) else {}
    )
    years_raw = (
        guardrails_raw.get("max_years_by_level")
        if isinstance(guardrails_raw.get("max_years_by_level"), dict)
        else {}
    )
    default_years = defaults["guardrails"]["max_years_by_level"]
    years = {
        level: _to_int(
            years_raw.get(level, default_years.get(level, 2)),
            default_years.get(level, 2),
            0,
            30,
        )
        for level in PROFICIENCY_LEVELS
    }
    guardrails = {
        "max_years_by_level": years,
        "senior_exclusion_phrases": _clean_string_list(
            guardrails_raw.get(
                "senior_exclusion_phrases",
                defaults["guardrails"]["senior_exclusion_phrases"],
            ),
            max_items=200,
            max_length=160,
        ),
        "max_posting_age_days": _to_int(
            guardrails_raw.get(
                "max_posting_age_days", defaults["guardrails"]["max_posting_age_days"]
            ),
            defaults["guardrails"]["max_posting_age_days"] or 30,
            0,
            365,
        ),
    }

    scoring_raw = raw.get("scoring") if isinstance(raw.get("scoring"), dict) else {}
    scoring_defaults = defaults["scoring"]
    weights_raw = (
        scoring_raw.get("weights")
        if isinstance(scoring_raw.get("weights"), dict)
        else {}
    )
    default_weights = scoring_defaults["weights"]
    weights = {
        key: _to_float(
            weights_raw.get(key, default_weights.get(key, 0)),
            default_weights.get(key, 0),
            0,
            1,
        )
        for key in ("skills", "title_relevance", "job_type_match")
    }
    weight_sum = sum(weights.values())
    if weight_sum <= 0:
        weights = dict(default_weights)
        weight_sum = sum(weights.values())
    if abs(weight_sum - 1.0) > 0.001:
        weights = {key: round(value / weight_sum, 6) for key, value in weights.items()}

    scoring = {
        "min_match_score": _to_int(
            scoring_raw.get("min_match_score", scoring_defaults["min_match_score"]),
            scoring_defaults["min_match_score"],
            0,
            100,
        ),
        "min_skills_pct": _to_int(
            scoring_raw.get("min_skills_pct", scoring_defaults["min_skills_pct"]),
            scoring_defaults["min_skills_pct"],
            0,
            100,
        ),
        "min_title_pct": _to_int(
            scoring_raw.get("min_title_pct", scoring_defaults["min_title_pct"]),
            scoring_defaults["min_title_pct"],
            0,
            100,
        ),
        "skill_match_target": _to_int(
            scoring_raw.get("skill_match_target", scoring_defaults["skill_match_target"]),
            scoring_defaults["skill_match_target"],
            1,
            30,
        ),
        "weights": weights,
    }

    company_raw = (
        raw.get("company_lists") if isinstance(raw.get("company_lists"), dict) else {}
    )
    company_lists = {
        key: _as_optional_list(company_raw.get(key, defaults["company_lists"][key]))
        for key in ATS_SOURCE_KEYS
    }

    return {
        "profile": profile,
        "sources": sources,
        "guardrails": guardrails,
        "scoring": scoring,
        "company_lists": company_lists,
    }


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_raw(payload: Any) -> list[str]:
    """Validate the shape of the incoming payload before merging defaults."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["Request body must be a JSON object."]

    profile = payload.get("profile")
    if profile is not None:
        if not isinstance(profile, dict):
            errors.append("profile must be an object.")
        else:
            role = profile.get("role_title")
            if role is not None and (
                not isinstance(role, str) or not role.strip() or len(role) > 120
            ):
                errors.append("Role title must be between 1 and 120 characters.")

            for field, label in (
                ("target_titles", "Target job titles"),
                ("target_skills", "Technical skills"),
                ("locations", "Preferred locations"),
            ):
                value = profile.get(field)
                if value is None:
                    continue
                if not isinstance(value, list) or not all(
                    isinstance(item, str) for item in value
                ):
                    errors.append(f"{label} must be a list of text values.")
                    continue
                if field != "locations" and not any(item.strip() for item in value):
                    errors.append(f"Add at least one entry for {label.lower()}.")

            level = profile.get("proficiency_level")
            if level is not None and level not in PROFICIENCY_LEVELS:
                errors.append("Experience level is not recognized.")

            for field, label, allowed in (
                ("work_preferences", "Work preferences", WORK_MODES),
                ("target_job_types", "Employment types", JOB_TYPES),
            ):
                value = profile.get(field)
                if value is None:
                    continue
                if not isinstance(value, list) or not all(
                    isinstance(item, str) for item in value
                ):
                    errors.append(f"{label} must be a list.")
                elif not value:
                    errors.append(f"Select at least one option for {label.lower()}.")
                elif any(item not in allowed for item in value):
                    errors.append(f"{label} contains an unsupported option.")

    sources = payload.get("sources")
    if sources is not None:
        if not isinstance(sources, dict):
            errors.append("sources must be an object.")
        else:
            for key in SOURCE_KEYS:
                entry = sources.get(key)
                if entry is None:
                    continue
                if not isinstance(entry, dict):
                    errors.append(f"Source '{key}' must be an object.")
                    continue
                if "enabled" in entry and not isinstance(entry["enabled"], bool):
                    errors.append(f"Source '{key}' enabled flag must be true or false.")
                if "limit" in entry and (
                    not _is_number(entry["limit"])
                    or int(entry["limit"]) < 1
                    or int(entry["limit"]) > 500
                ):
                    errors.append(f"Source '{key}' limit must be between 1 and 500.")
                if key == "adzuna":
                    code = entry.get("country_code")
                    if code is not None and (
                        not isinstance(code, str)
                        or len(code.strip()) != 2
                        or not code.strip().isalpha()
                    ):
                        errors.append("Adzuna country code must be a two-letter code.")
                    for field in ("app_id", "app_key"):
                        value = entry.get(field)
                        if value is not None and not isinstance(value, str):
                            errors.append(f"Adzuna {field} must be text.")

    guardrails = payload.get("guardrails")
    if guardrails is not None:
        if not isinstance(guardrails, dict):
            errors.append("guardrails must be an object.")
        else:
            years = guardrails.get("max_years_by_level")
            if years is not None:
                if not isinstance(years, dict):
                    errors.append("Experience guardrails must be an object.")
                else:
                    for level, value in years.items():
                        if level not in PROFICIENCY_LEVELS:
                            errors.append(f"Unknown experience level '{level}'.")
                        elif (
                            not _is_number(value)
                            or int(value) < 0
                            or int(value) > 30
                        ):
                            errors.append(
                                f"Max years for {level} must be between 0 and 30."
                            )
            phrases = guardrails.get("senior_exclusion_phrases")
            if phrases is not None and (
                not isinstance(phrases, list)
                or not all(isinstance(item, str) for item in phrases)
            ):
                errors.append("Exclusion phrases must be a list of text values.")
            age = guardrails.get("max_posting_age_days")
            if age is not None and (
                not _is_number(age) or int(age) < 0 or int(age) > 365
            ):
                errors.append("Posting age must be between 0 and 365 days.")

    scoring = payload.get("scoring")
    if scoring is not None:
        if not isinstance(scoring, dict):
            errors.append("scoring must be an object.")
        else:
            for field, label in (
                ("min_match_score", "Minimum match score"),
                ("min_skills_pct", "Minimum skills percentage"),
                ("min_title_pct", "Minimum title percentage"),
            ):
                value = scoring.get(field)
                if value is not None and (
                    not _is_number(value) or value < 0 or value > 100
                ):
                    errors.append(f"{label} must be between 0 and 100.")
            target = scoring.get("skill_match_target")
            if target is not None and (
                not _is_number(target) or int(target) < 1 or int(target) > 30
            ):
                errors.append("Skill match target must be between 1 and 30.")
            weights = scoring.get("weights")
            if weights is not None:
                if not isinstance(weights, dict):
                    errors.append("Score weights must be an object.")
                else:
                    keys = ("skills", "title_relevance", "job_type_match")
                    values = []
                    for key in keys:
                        value = weights.get(key)
                        if value is None:
                            continue
                        if not _is_number(value) or value < 0 or value > 1:
                            errors.append("Each score weight must be between 0 and 1.")
                        else:
                            values.append(float(value))
                    if len(values) == len(keys) and abs(sum(values) - 1.0) > 0.005:
                        errors.append("Score weights must add up to 1.0.")

    company_lists = payload.get("company_lists")
    if company_lists is not None:
        if not isinstance(company_lists, dict):
            errors.append("company_lists must be an object.")
        else:
            for key in ATS_SOURCE_KEYS:
                value = company_lists.get(key)
                if value is not None and not isinstance(value, list):
                    errors.append(f"Custom {key} companies must be a list.")

    return errors


def _validate_final(cfg: dict) -> list[str]:
    errors: list[str] = []
    profile = cfg["profile"]
    if not profile["role_title"]:
        errors.append("Role title is required.")
    if not profile["target_titles"]:
        errors.append("Add at least one target job title.")
    if not profile["target_skills"]:
        errors.append("Add at least one technical skill.")
    if not profile["work_preferences"]:
        errors.append("Select at least one work preference.")
    if not profile["target_job_types"]:
        errors.append("Select at least one employment type.")
    if not profile["locations"]:
        errors.append("Add at least one preferred location.")

    weights = cfg["scoring"]["weights"]
    if abs(sum(weights.values()) - 1.0) > 0.005:
        errors.append("Score weights must add up to 1.0.")
    return errors


# ---------------------------------------------------------------------------
# File I/O
# ---------------------------------------------------------------------------


def _config_path(user_id: int | None = None) -> Path:
    """Return the legacy config path or one account's private override file."""
    if user_id is None:
        return USER_CONFIG_PATH
    return DATA_DIR / "users" / str(int(user_id)) / "user_config.json"


def _read_user_file(user_id: int | None = None) -> dict | None:
    path = _config_path(user_id)
    if not path.exists():
        return None
    data = read_json(path)
    if data is None:
        log.warning("Could not read %s", path)
        return None
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def ensure_user_config(user_id: int | None = None) -> None:
    """Create the data directory and an empty override file on first run.

    Without ``user_id`` this maintains the legacy file used by the CLI. With a
    ``user_id`` it creates that account's private override file. The override
    deliberately starts as an empty object so ``config.py`` remains the live
    source of defaults.
    """
    path = _config_path(user_id)
    with _lock:
        if path.exists():
            return
        try:
            write_json_atomic(path, {})
        except OSError as exc:
            log.warning("Could not create %s: %s", path, exc)


def adopt_legacy_config(user_id: int) -> None:
    """Copy the pre-accounts settings file to the first account."""
    target = _config_path(user_id)
    with _lock:
        if target.exists():
            return
        data = _read_user_file(None) if USER_CONFIG_PATH.exists() else {}
        try:
            write_json_atomic(target, data or {})
        except OSError as exc:
            log.warning("Could not create %s: %s", target, exc)


def get_effective_config(user_id: int | None = None) -> dict:
    with _lock:
        defaults = _default_config()
        override = _read_user_file(user_id)
        merged = _deep_merge(defaults, override) if override else defaults
        return _normalize(merged)


def get_public_config(user_id: int | None = None) -> dict:
    cfg = get_effective_config(user_id)
    public = copy.deepcopy(cfg)
    adzuna = public["sources"]["adzuna"]
    has_id = bool(adzuna.pop("app_id", ""))
    has_key = bool(adzuna.pop("app_key", ""))
    adzuna["credentials_set"] = has_id and has_key
    adzuna["has_app_id"] = has_id
    adzuna["has_app_key"] = has_key

    public["options"] = {
        "proficiency_levels": PROFICIENCY_LEVELS,
        "work_modes": WORK_MODES,
        "job_types": JOB_TYPES,
        "sources": [
            {
                "key": key,
                "label": SOURCE_LABELS[key],
                "description": SOURCE_DESCRIPTIONS[key],
                "requires_credentials": key == "adzuna",
            }
            for key in SOURCE_KEYS
        ],
    }
    return public


def save_user_config(payload: Any, user_id: int | None = None) -> dict:
    errors = _validate_raw(payload)
    if errors:
        raise ConfigValidationError(errors)

    path = _config_path(user_id)
    with _lock:
        current = get_effective_config(user_id)
        incoming = copy.deepcopy(payload)

        adzuna_incoming = (
            incoming.get("sources", {}).get("adzuna", {})
            if isinstance(incoming.get("sources"), dict)
            else {}
        )
        adzuna_current = current["sources"]["adzuna"]
        clear_credentials = bool(payload.get("clear_adzuna_credentials"))

        new_app_id = adzuna_current.get("app_id", "")
        new_app_key = adzuna_current.get("app_key", "")
        if clear_credentials:
            new_app_id = ""
            new_app_key = ""
        else:
            if isinstance(adzuna_incoming, dict):
                if str(adzuna_incoming.get("app_id", "")).strip():
                    new_app_id = str(adzuna_incoming["app_id"]).strip()
                if str(adzuna_incoming.get("app_key", "")).strip():
                    new_app_key = str(adzuna_incoming["app_key"]).strip()

        merged = _deep_merge(current, incoming)
        merged["sources"]["adzuna"]["app_id"] = new_app_id
        merged["sources"]["adzuna"]["app_key"] = new_app_key
        candidate = _normalize(merged)

        final_errors = _validate_final(candidate)
        if final_errors:
            raise ConfigValidationError(final_errors)

        write_json_atomic(path, candidate)

    return get_public_config(user_id)


def reset_user_config(user_id: int | None = None) -> dict:
    """Remove local overrides so ``config.py`` becomes authoritative again."""
    with _lock:
        write_json_atomic(_config_path(user_id), {})
    return get_public_config(user_id)


def clear_adzuna_credentials(user_id: int | None = None) -> dict:
    path = _config_path(user_id)
    with _lock:
        cfg = get_effective_config(user_id)
        cfg["sources"]["adzuna"]["app_id"] = ""
        cfg["sources"]["adzuna"]["app_key"] = ""
        write_json_atomic(path, cfg)
    return get_public_config(user_id)


def build_profile(cfg: dict | None = None) -> dict:
    """Translate the stored configuration into the profile dict adapters expect."""
    cfg = cfg or get_effective_config()
    profile = copy.deepcopy(cfg["profile"])
    locations = profile.get("locations") or ["Worldwide"]
    return {
        "role_title": profile["role_title"],
        "target_titles": list(profile["target_titles"]),
        "proficiency_level": profile["proficiency_level"],
        "work_preferences": list(profile["work_preferences"]),
        "target_job_types": list(profile["target_job_types"]),
        "target_skills": list(profile["target_skills"]),
        # Existing adapters use a single ``location`` field. Keep it populated
        # for compatibility while ``locations`` enables multi-location search.
        "location": locations[0],
        "locations": locations,
    }


def get_runtime_config(user_id: int | None = None) -> dict:
    cfg = get_effective_config(user_id)
    return {
        "config": cfg,
        "profile": build_profile(cfg),
        "sources": cfg["sources"],
        "company_lists": cfg["company_lists"],
        "guardrails": cfg["guardrails"],
        "scoring": cfg["scoring"],
    }
