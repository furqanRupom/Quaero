#!/usr/bin/env python3
"""main.py — command-line entry point for Quaero.

The CLI and the web dashboard share the same configuration and search pipeline:

  1. Load ``config.py`` defaults, overlaid with ``data/user_config.json``
  2. Hit every enabled portal at the same time (concurrent fetches)
  3. Merge all results and remove duplicates
  4. Hard-filter out anything that is not remote/hybrid/on-site as configured,
     too senior, too old, or outside your experience guardrails
  5. Score each surviving listing against your skills (0–100)
  6. Write the top matches into quaero_matched_jobs.docx

Run it with:  python main.py
"""

import argparse
import os
import sys

import config
from doc_writer import write_jobs_to_docx
from job_sources import thejobsapi
from matcher import deduplicate_jobs, filter_and_score_jobs
from services import config_service
from services.job_fetcher import fetch_all_jobs

_CLI_SOURCE_LABELS = {
    "linkedin": "LinkedIn (Global Remote)",
    "wellfound": "Wellfound (Remote Tech Startups)",
    "ashby": "Ashby ATS (Remote High-Growth Tech)",
    "greenhouse": "Greenhouse ATS (Global Remote Tech)",
    "lever": "Lever ATS (Global Remote Tech)",
    "adzuna": "Adzuna",
}


def _print_source_event(event: str, key: str, data: dict) -> None:
    label = _CLI_SOURCE_LABELS.get(key, data.get("label") or key.title())
    if event == "source_start":
        print(f"Fetching from {label}...")
    elif event == "source_done":
        print(f"  -> {int(data.get('count', 0))} listing(s) retrieved.")
    elif event == "source_skipped":
        print(f"  -- skipped: {data.get('reason', 'not configured')}")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--thejobsapi", choices=("sample", "account"),
                        help="Search only The Jobs API (US) for this run.")
    args = parser.parse_args(argv)
    runtime = config_service.get_runtime_config()
    profile = runtime["profile"]
    guardrails = runtime["guardrails"]
    scoring = runtime["scoring"]

    modes = ", ".join(mode.title() for mode in profile["work_preferences"])
    locations = ", ".join(profile["locations"])
    print(
        f"=== Quaero — Searching for '{profile['role_title']}' "
        f"({profile['proficiency_level']}, {modes}, {locations}) ===\n"
    )

    if args.thejobsapi:
        try:
            sample = args.thejobsapi == "sample"
            raw_jobs = thejobsapi.fetch_jobs(
                profile["role_title"], sample, "" if sample else os.getenv("THEJOBSAPI_KEY", "")
            )
        except ValueError as exc:
            parser.error(str(exc))
    else:
        raw_jobs, _source_report, warnings = fetch_all_jobs(
            profile,
            runtime["sources"],
            company_lists=runtime["company_lists"],
            on_event=_print_source_event,
        )
        for warning in warnings:
            print(f"  ! {warning}")

    if not raw_jobs:
        print(
            "\nNo listings retrieved from any source. Check network connectivity, "
            "your selected sources, and try again."
        )
        sys.exit(0)

    print(f"\nTotal raw listings before dedup: {len(raw_jobs)}")
    unique_jobs = deduplicate_jobs(raw_jobs)
    print(f"Unique listings after dedup:     {len(unique_jobs)}")

    # rejection_log collects counts per filter reason so we can explain the drop-off.
    # near_misses captures jobs that passed filters but scored just below threshold.
    rejection_log = {}
    near_misses = []
    matched_jobs = filter_and_score_jobs(
        unique_jobs,
        profile,
        max_years_by_level=guardrails["max_years_by_level"],
        senior_exclusion_phrases=guardrails["senior_exclusion_phrases"],
        score_weights=scoring["weights"],
        min_score=scoring["min_match_score"],
        rejection_log=rejection_log,
        near_miss_collector=near_misses,
        skill_match_target=scoring["skill_match_target"],
        max_posting_age_days=guardrails["max_posting_age_days"],
        min_skills_pct=scoring["min_skills_pct"],
        min_title_pct=scoring["min_title_pct"],
    )
    print(f"Matches passing filters/score:   {len(matched_jobs)}\n")

    for job in matched_jobs:
        print(
            f"  [{job['match_score']:>3}] {job['title']} @ {job['company']} "
            f"[{job['source']}] ({job['work_mode']}, {job['job_type']})"
        )

    # If a lot of listings were dropped, show the breakdown so you know why
    if len(matched_jobs) < len(unique_jobs) and rejection_log:
        print("\nWhy the rest were excluded:")
        for reason, count in sorted(rejection_log.items(), key=lambda x: -x[1]):
            print(f"  {count:>3}  {reason}")

    # Near-misses are useful for calibrating MIN_MATCH_SCORE or target_skills
    if near_misses:
        near_misses.sort(key=lambda j: j["match_score"], reverse=True)
        print(
            f"\nClosest near-misses (passed filters, scored below {scoring['min_match_score']}):"
        )
        for job in near_misses[:5]:
            b = job["score_breakdown"]
            skills_detail = (
                "skills n/a"
                if b.get("skills_available", True) is False
                else f"skills {b['skills_pct']}%"
            )
            print(
                f"  [{job['match_score']:>3}] {job['title']} @ {job['company']} [{job['source']}] "
                f"— {skills_detail}, title {b['title_pct']}%, job_type {b['job_type_pct']}%"
            )
            print(f"        {job['match_summary']}")

    if args.thejobsapi == "sample":
        print("Free US sample only. No results were written to your document.")
        return

    output_path = write_jobs_to_docx(matched_jobs, config.OUTPUT_DOCX_PATH)
    print(f"\nDone. Results written to: {output_path}")


if __name__ == "__main__":
    main()
