"""
config.py
---------
Quaero Configuration File.
All user-editable settings live here.
"""

# ---------------------------------------------------------------------------
# TARGET JOB TITLES
# ---------------------------------------------------------------------------
# Common job title patterns across LinkedIn, Greenhouse, Lever, and Ashby.
# Used by matcher.py for flexible title matching: a listing gets full title
# credit if its title overlaps well with ANY entry here, not just role_title.
TARGET_JOB_TITLES = [
    # --- Standard Full-Stack Titles ---
    "Full-Stack Developer",
    "Full Stack Developer",
    "Fullstack Developer",
    "Full-Stack Engineer",
    "Full Stack Engineer",
    "Fullstack Engineer",
    "Software Engineer - Full Stack",
    "Software Engineer (Full Stack)",
    "Software Development Engineer - Full Stack",
    "Web Developer",
    "Full Stack Web Developer",
    # --- Early-Career & Level-Specific Variations ---
    "Junior Full Stack Developer",
    "Junior Full Stack Engineer",
    "Junior Software Engineer",
    "Junior Web Developer",
    "Associate Software Engineer",
    "Associate Full Stack Engineer",
    "Entry Level Software Engineer",
    "Entry Level Full Stack Developer",
    "Software Engineer I",
    "Software Development Engineer I",
    "SDE I",
    "SE I",
    "Graduate Software Engineer",
    # --- Internship Variations ---
    "Software Engineer Intern",
    "Full Stack Developer Intern",
    "Software Engineering Intern",
    "Full Stack Intern",
    "Web Development Intern",
    # --- Tech Stack-Specific Titles (Common on Ashby & Lever) ---
    "TypeScript Developer",
    "TypeScript Engineer",
    "Node.js Developer",
    "React Developer",
    "React / Node Developer",
    "JavaScript Developer",
    "Full Stack TypeScript Engineer",
    "Backend Engineer",
    "Frontend Engineer",
]

# ---------------------------------------------------------------------------
# PROFILE — who you are
# ---------------------------------------------------------------------------
PROFILE = {
    "role_title": "Full-Stack Developer",
    "target_titles": TARGET_JOB_TITLES,
    # One of: "Intern", "Entry-Level", "Junior", "Mid-Level"
    "proficiency_level": "Junior",
    # Job types you're open to: "internship", "full-time", "part-time", "contract"
    "target_job_types": ["internship", "full-time", "part-time", "contract"],
    # Work arrangements you're open to: "remote", "on-site", "hybrid"
    "work_preferences": ["remote", "on-site", "hybrid"],
    # Target tech stack skills (weighted during scoring — see SKILL_MATCH_TARGET
    # below for how many of these actually need to be present for full credit)
    "target_skills": [
        "full-stack web development",
        "typescript",
        "javascript",
        "mern",
        "pern",
        "nestjs",
        "react",
        "node.js",
        "express",
        "mongodb",
        "postgresql",
        "rest api",
        "git",
    ],
    # Location filtering ("Worldwide", "United States", "Remote", etc.)
    "location": "Worldwide",
}

# ---------------------------------------------------------------------------
# TARGET ATS PLATFORMS & PORTALS
# ---------------------------------------------------------------------------
ENABLE_GREENHOUSE = True
ENABLE_LEVER = True
ENABLE_ASHBY = True
ENABLE_LINKEDIN = True
ENABLE_ADZUNA = False  # Set to True if ADZUNA credentials below are filled

# Curated list of top tech companies using Greenhouse.
# Add any company slug you wish to track (matches boards.greenhouse.io/{slug})
GREENHOUSE_COMPANIES = [
    "gitlab",
    "stripe",
    "figma",
    "twitch",
    "reddit",
    "datadog",
    "mongodb",
    "instacart",
    "gusto",
    "cloudflare",
    "affirm",
    "hashicorp",
    "coinbase",
    "dropbox",
    "elastic",
    "discord",
    "brex",
    "carta",
    "plaid",
    "anduril",
    "doordash",
    "scale",
    "benchling",
]

# Curated list of top companies using Lever (matches jobs.lever.co/{slug})
LEVER_COMPANIES = [
    "palantir",
    "spotify",
    "atlassian",
    "postman",
    "auth0",
    "lever",
    "deliveroo",
    "ironclad",
    "eventbrite",
    "webflow",
]

# Curated list of top tech companies using Ashby (matches jobs.ashbyhq.com/{slug})
ASHBY_COMPANIES = [
    "linear",
    "retool",
    "ramp",
    "openai",
    "sentry",
    "posthog",
    "perplexity",
    "superhuman",
    "clerk",
    "dub",
    "resend",
    "cal-com",
]

# Max listings to retrieve per portal source before deduplication & scoring
LINKEDIN_LIMIT = 25
GREENHOUSE_LIMIT = 100
LEVER_LIMIT = 50
ASHBY_LIMIT = 50

# ---------------------------------------------------------------------------
# EXPERIENCE GUARDRAILS
# ---------------------------------------------------------------------------
# Max years of experience allowed before marking a role as overqualified
MAX_YEARS_EXPERIENCE_BY_LEVEL = {
    "Intern": 0,
    "Entry-Level": 1,
    "Junior": 2,
    "Mid-Level": 4,
}

# Auto-exclude job listings containing these high-seniority phrases
SENIOR_EXCLUSION_PHRASES = [
    "senior engineer",
    "senior developer",
    "staff engineer",
    "principal engineer",
    "lead engineer",
    "10+ years",
    "8+ years",
    "7+ years",
    "6+ years",
    "5+ years",
]

# ---------------------------------------------------------------------------
# MATCHING ENGINE TUNING
# ---------------------------------------------------------------------------
# Minimum composite match score (0-100) required to pass into document output
MIN_MATCH_SCORE = 35

# How many matched skills = "full credit" for the skills portion of the score.
SKILL_MATCH_TARGET = 4

# Scoring distribution weights (must total 1.0)
SCORE_WEIGHTS = {
    "skills": 0.65,
    "title_relevance": 0.20,
    "job_type_match": 0.15,
}

# ---------------------------------------------------------------------------
# OPTIONAL AGGREGATORS (Adzuna)
# ---------------------------------------------------------------------------
# Free account credentials from https://developer.adzuna.com/
ADZUNA_APP_ID = ""  # e.g. "a1b2c3d4"
ADZUNA_APP_KEY = ""  # e.g. "9f8e7d6c5b4a3210..."
ADZUNA_COUNTRY_CODE = "us"  # us, gb, de, in, au, ca, etc.

# ---------------------------------------------------------------------------
# OUTPUT SETTINGS
# ---------------------------------------------------------------------------
OUTPUT_DOCX_PATH = "quaero_matched_jobs.docx"
RESULTS_PER_SOURCE = 30
