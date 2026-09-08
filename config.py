"""
config.py
---------
Quaero Configuration File.

Configured for:
  - Direct skill-matched search across LinkedIn, Wellfound, Greenhouse, Lever, and Ashby
  - 100% Remote positions
  - Junior-level experience (0-2 years)
  - Worldwide / Global opportunities without regional restrictions
"""

# ---------------------------------------------------------------------------
# TARGET JOB TITLES
# ---------------------------------------------------------------------------
TARGET_JOB_TITLES = [
    # Standard Full-Stack & Web Titles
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
    # Early-Career & Junior Variations (0-2 years)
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
    # Internship Variations
    "Software Engineer Intern",
    "Full Stack Developer Intern",
    "Software Engineering Intern",
    "Full Stack Intern",
    "Web Development Intern",
    # Tech Stack-Specific Titles
    "TypeScript Developer",
    "TypeScript Engineer",
    "Node.js Developer",
    "React Developer",
    "React / Node Developer",
    "JavaScript Developer",
    "Full Stack TypeScript Engineer",
    "Frontend Engineer",
    "Backend Engineer",
]

# ---------------------------------------------------------------------------
# PROFILE — who you are & what you want
# ---------------------------------------------------------------------------
PROFILE = {
    # Core search role
    "role_title": "Full-Stack Developer",
    "target_titles": TARGET_JOB_TITLES,

    # Experience level: "Intern" (0 yr), "Entry-Level" (0-1 yr), "Junior" (0-2 yrs)
    "proficiency_level": "Junior",

    # Prioritize 100% remote positions only
    "work_preferences": ["remote"],

    # Job types you are open to
    "target_job_types": ["internship", "full-time", "part-time", "contract"],

    # Target tech stack skills (matched and weighted during scoring)
    "target_skills": [
        "typescript",
        "javascript",
        "react",
        "node.js",
        "next.js",
        "express",
        "nestjs",
        "mongodb",
        "postgresql",
        "rest api",
        "git",
    ],

    # Global search — worldwide opportunities without regional limitations
    "location": "Worldwide",
}

# ---------------------------------------------------------------------------
# MAJOR JOB PORTALS & ATS PLATFORMS
# ---------------------------------------------------------------------------
# All searches are driven directly by your skills, role title, and 100% remote criteria
ENABLE_LINKEDIN = True       # Global guest search (100% remote, entry/junior)
ENABLE_WELLFOUND = True      # High-growth tech startups & remote jobs
ENABLE_GREENHOUSE = True     # Direct Greenhouse ATS boards (GitLab, Stripe, etc.)
ENABLE_LEVER = True          # Direct Lever ATS boards (Spotify, Postman, etc.)
ENABLE_ASHBY = True          # Direct Ashby ATS boards (Linear, Sentry, OpenAI, etc.)
ENABLE_ADZUNA = False        # Optional aggregator (set to True if credentials set below)

# Retrieval limits per source
LINKEDIN_LIMIT = 25
WELLFOUND_LIMIT = 25
GREENHOUSE_LIMIT = 50
LEVER_LIMIT = 30
ASHBY_LIMIT = 30

# Optional custom company slug lists to track (if omitted, broad built-in global registries are used)
GREENHOUSE_COMPANIES = None
LEVER_COMPANIES = None
ASHBY_COMPANIES = None

# ---------------------------------------------------------------------------
# EXPERIENCE GUARDRAILS (Strict 0–2 years for Junior)
# ---------------------------------------------------------------------------
# Maximum years of experience allowed before dropping a role as overqualified
MAX_YEARS_EXPERIENCE_BY_LEVEL = {
    "Intern": 0,
    "Entry-Level": 1,
    "Junior": 2,      # Roles requiring 3+ years are automatically excluded
    "Mid-Level": 4,
}

# Auto-exclude job listings containing high-seniority phrases
SENIOR_EXCLUSION_PHRASES = [
    "senior engineer",
    "senior developer",
    "staff engineer",
    "principal engineer",
    "lead engineer",
    "director",
    "10+ years",
    "8+ years",
    "7+ years",
    "6+ years",
    "5+ years",
    "4+ years",
    "3+ years",
]

# ---------------------------------------------------------------------------
# MATCHING ENGINE TUNING
# ---------------------------------------------------------------------------
# Minimum composite match score (0-100) to pass into final output
MIN_MATCH_SCORE = 35

# How many matched skills = full credit for the skills component
SKILL_MATCH_TARGET = 4

# Distribution weights (must total 1.0)
SCORE_WEIGHTS = {
    "skills": 0.65,          # 65% weight on your target skills
    "title_relevance": 0.20, # 20% weight on title match
    "job_type_match": 0.15,  # 15% weight on job type
}

# ---------------------------------------------------------------------------
# OPTIONAL AGGREGATOR CREDENTIALS
# ---------------------------------------------------------------------------
ADZUNA_APP_ID = ""
ADZUNA_APP_KEY = ""
ADZUNA_COUNTRY_CODE = "us"

# ---------------------------------------------------------------------------
# OUTPUT SETTINGS
# ---------------------------------------------------------------------------
OUTPUT_DOCX_PATH = "quaero_matched_jobs.docx"
RESULTS_PER_SOURCE = 30
