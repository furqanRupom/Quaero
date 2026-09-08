"""
matcher.py
----------
Scores and filters normalized job listings against the profile in config.py.

Pipeline for each job:
  1. Hard filters (job_type, work_mode, experience level) -> reject or keep.
  2. Soft scoring (skill overlap + title relevance + job-type match) -> 0-100.
  3. Jobs scoring below MIN_MATCH_SCORE are dropped.

Everything here is pure logic (no network calls), which makes it easy to
unit test independently of the API adapters.
"""

import re


def _normalize(text: str) -> str:
    """
    Lowercases, collapses whitespace, AND treats hyphens as spaces so
    'full-stack' and 'full stack' compare equal. This runs on both job
    text and config values, so comparisons stay consistent either way.
    """
    text = re.sub(r"[-_/]", " ", text or "")
    return re.sub(r"\s+", " ", text).strip().lower()


# Only count a number as an experience requirement if it appears near an
# actual experience-related word — otherwise founding years, "24/7",
# benefits like "401k", team sizes, etc. get misread as YOE requirements.
_YEARS_EXPERIENCE_PATTERN = re.compile(
    r"(\d+)\s*\+?\s*(?:-|to)?\s*(\d+)?\s*\+?\s*years?"
    r"(?:\s+of)?\s*(?:relevant\s+|professional\s+|working\s+)?experience"
)


def _extract_years_required(description: str):
    """
    Look for patterns like '5+ years of experience', '3-5 years professional
    experience' and return the largest number found. Returns None if no such
    *experience-anchored* pattern exists, so unrelated numbers (founding
    year, "24/7", team size, etc.) are correctly ignored.
    """
    years_found = []

    for match in _YEARS_EXPERIENCE_PATTERN.finditer(description):
        years_found.append(int(match.group(1)))
        if match.group(2):
            years_found.append(int(match.group(2)))

    return max(years_found) if years_found else None


def passes_hard_filters(
    job: dict, config: dict, max_years: int, senior_exclusion_phrases: list
) -> tuple:
    """
    Returns (passed: bool, reason: str). `reason` explains a rejection and
    is empty on success — useful for debugging/logging without raising.
    """
    description = _normalize(job.get("description", ""))
    title = _normalize(job.get("title", ""))

    # --- Job type filter ---
    if job.get("job_type") not in config["target_job_types"]:
        return False, f"job_type '{job.get('job_type')}' not in target list"

    # --- Work mode filter ---
    if job.get("work_mode") not in config["work_preferences"]:
        return False, f"work_mode '{job.get('work_mode')}' not in preferences"

    # --- Seniority / experience filter ---
    if config.get("proficiency_level") in ("Intern", "Entry-Level", "Junior"):
        senior_title_tokens = {"senior", "sr", "staff", "principal", "lead", "director", "vp", "manager", "head"}
        title_tokens = set(title.split())
        matched_senior = senior_title_tokens.intersection(title_tokens)
        if matched_senior:
            return False, f"title indicates high seniority ({', '.join(sorted(matched_senior))})"

    combined_text = f"{title} {description}"
    if any(phrase in combined_text for phrase in senior_exclusion_phrases):
        return False, "matched a senior-level exclusion phrase"

    years_required = _extract_years_required(combined_text)
    if years_required is not None and years_required > max_years:
        return False, f"requires {years_required}+ years (max allowed: {max_years})"

    return True, ""


def _title_match_ratio(job_title: str, target_titles: list) -> float:
    """
    Compares the job's title against EVERY title variant you listed (e.g.
    "SDE I", "Full Stack Engineer", "Junior Web Developer", ...) and returns
    the single best word-overlap ratio found. This means a listing titled
    "Backend Engineer" gets full credit if "Backend Engineer" is in your
    target_titles list, even though it shares zero words with role_title.

    Falls back to role_title alone if target_titles isn't provided, so this
    stays backward-compatible with older config.py files.
    """
    best_ratio = 0.0
    for candidate in target_titles:
        candidate_words = _normalize(candidate).split()
        if not candidate_words:
            continue
        hits = sum(1 for word in candidate_words if word in job_title)
        ratio = hits / len(candidate_words)
        best_ratio = max(best_ratio, ratio)
    return best_ratio


def score_job(
    job: dict, config: dict, weights: dict, skill_match_target: int = None
) -> dict:
    """
    Computes a 0-100 match score plus a human-readable summary explaining
    the score. Returns the job dict augmented with 'match_score' and
    'match_summary' keys (does not mutate the original).

    `skill_match_target`: how many matched skills count as "full credit" for
    the skills component. Defaults to min(4, total skills configured) if not
    given — this matters because requiring EVERY skill in a long, specific
    list (mongodb + postgresql + nestjs + mern + ...) to appear in one JD is
    unrealistic; a listing matching 4-5 solid skills should already score
    well even if it doesn't mention all 13 of your target technologies.
    """
    description = _normalize(job.get("description", ""))
    title = _normalize(job.get("title", ""))
    combined_text = f"{title} {description}"

    # Skill matching is word-overlap based rather than exact-phrase based:
    # a multi-word skill like "full-stack web development" almost never
    # appears verbatim in a real JD, so we credit a skill as "matched" if
    # ALL of its individual words appear somewhere in the description
    # (not necessarily adjacent/in order).
    skills = config["target_skills"]
    matched_skills = []
    for skill in skills:
        skill_words = _normalize(skill).split()
        if skill_words and all(word in combined_text for word in skill_words):
            matched_skills.append(skill)

    target = skill_match_target or min(4, len(skills)) or 1
    skill_ratio = min(len(matched_skills) / target, 1.0)

    # Title relevance: check against every variant in target_titles (falls
    # back to role_title alone if that list isn't configured).
    target_titles = config.get("target_titles") or [config["role_title"]]
    title_ratio = _title_match_ratio(title, target_titles)

    # Job-type match is binary at this point since hard filter already
    # ensured the job type is in the target list — full credit.
    job_type_score = 1.0 if job.get("job_type") in config["target_job_types"] else 0.0

    final_score = round(
        100
        * (
            weights["skills"] * skill_ratio
            + weights["title_relevance"] * title_ratio
            + weights["job_type_match"] * job_type_score
        )
    )

    if matched_skills:
        summary = (
            f"Matches {len(matched_skills)}/{len(skills)} target skills: "
            f"{', '.join(matched_skills)}."
        )
    else:
        summary = "No direct skill keyword overlap found in description."

    enriched = dict(job)
    enriched["match_score"] = final_score
    enriched["match_summary"] = summary
    enriched["matched_skills"] = matched_skills
    # Component breakdown kept for debugging/near-miss reporting — not shown
    # in the docx, but main.py surfaces this when a job is a "near miss".
    enriched["score_breakdown"] = {
        "skills_pct": round(skill_ratio * 100),
        "title_pct": round(title_ratio * 100),
        "job_type_pct": round(job_type_score * 100),
    }
    return enriched


def filter_and_score_jobs(
    jobs: list,
    config: dict,
    max_years_by_level: dict,
    senior_exclusion_phrases: list,
    score_weights: dict,
    min_score: int,
    rejection_log: dict = None,
    near_miss_collector: list = None,
    skill_match_target: int = None,
) -> list:
    """
    Runs the full pipeline over a list of normalized jobs and returns only
    the ones that pass hard filters AND meet the minimum match score,
    sorted by match_score descending (best matches first).

    If a `rejection_log` dict is passed in, it's populated (in place) with
    counts per rejection reason category, e.g.:
        {"job_type mismatch": 5, "below min_score (score=22)": 3, ...}
    This is what powers the diagnostic summary main.py prints when nothing
    (or very little) matches, so you don't have to guess why.

    If a `near_miss_collector` list is passed in, every job that passed the
    hard filters but scored below `min_score` is appended to it (fully
    scored, with `score_breakdown`) — this lets main.py show you the
    highest-scoring rejects so you can calibrate MIN_MATCH_SCORE or
    target_skills against real listings instead of guessing blind.
    """
    max_years = max_years_by_level.get(config["proficiency_level"], 2)
    results = []

    for job in jobs:
        passed, reason = passes_hard_filters(
            job, config, max_years, senior_exclusion_phrases
        )
        if not passed:
            if rejection_log is not None:
                # Bucket by reason *category*, not the full message (which
                # includes job-specific details), so counts are meaningful.
                category = reason.split("'")[0].strip() if "'" in reason else reason
                rejection_log[category] = rejection_log.get(category, 0) + 1
            continue

        scored = score_job(job, config, score_weights, skill_match_target)
        if scored["match_score"] >= min_score:
            results.append(scored)
        else:
            if rejection_log is not None:
                category = (
                    f"below min_score (needed {min_score}, got {scored['match_score']})"
                )
                rejection_log[category] = rejection_log.get(category, 0) + 1
            if near_miss_collector is not None:
                near_miss_collector.append(scored)

    results.sort(key=lambda j: j["match_score"], reverse=True)
    return results


def deduplicate_jobs(jobs: list) -> list:
    """
    Removes duplicate listings across sources using (title, company) as the
    dedup key, normalized to lowercase. Keeps the first occurrence, which
    — since sources are queried in a fixed order — is deterministic.
    """
    seen = set()
    unique_jobs = []

    for job in jobs:
        key = (_normalize(job.get("title", "")), _normalize(job.get("company", "")))
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    return unique_jobs
