"""Central configuration: search queries, filters, scoring weights."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DB_PATH = Path(__file__).resolve().parent.parent / "jobs.db"

# --- Search queries -------------------------------------------------------
# Each source connector interprets these; keep them broad, scoring narrows.
SEARCH_QUERIES = [
    "full stack developer",
    "backend developer",
    "software engineer junior",
    "mern stack developer",
    "node js developer",
    "react developer",
    "junior software engineer",
    "web developer",
]

# Locations polled per query (LinkedIn uses these as `location` param)
LOCATIONS = [
    "United Arab Emirates",
    "Dubai, United Arab Emirates",
    "Abu Dhabi, United Arab Emirates",
    "Sharjah, United Arab Emirates",
]

# --- Keyword filter -------------------------------------------------------
INCLUDE_KEYWORDS = [
    # role types
    "full stack", "fullstack", "full-stack",
    "backend", "back-end", "back end",
    "software engineer", "software developer",
    "web developer", "web engineer",
    "api engineer", "platform engineer",
    # his stack: TypeScript/Node/NestJS + Python + React/Next + data
    "node", "nodejs", "node.js", "nestjs", "express", "typescript",
    "javascript", "react", "next.js", "nextjs", "nestjs",
    "python", "django", "fastapi", "flask",
    "postgres", "postgresql", "mysql", "mongodb", "redis", "prisma",
    "typeorm", "sqlalchemy", "supabase",
    "rest", "graphql", "api", "microservice", "socket.io", "websocket",
    # payments/fintech domain (his projects)
    "stripe", "paypal", "payment", "fintech", "marketplace",
    # infra he uses
    "docker", "aws", "gcp", "rest api",
    # junior level
    "junior", "entry level", "entry-level", "associate",
    "graduate", "fresher", "new grad", "early career",
]

TITLE_KEYWORDS = [
    "developer", "engineer", "programmer", "architect",
]

EXCLUDE_KEYWORDS = [
    "senior", "sr.", "sr ", "staff", "principal", "lead", "manager",
    "director", "head of", "vp ", "intern", "internship", "trainee",
    "mobile", "ios", "android", "react native", "flutter",
    "data scientist", "data engineer", "data analyst", "machine learning",
    "ml engineer", "ai engineer", "devops", "site reliability", "sre",
    "security engineer", "penetration", "qa engineer", "quality assurance",
    "test engineer", "salesforce", "sap ", "servicenow", "abap",
    "electrical", "mechanical", "civil", "hardware",
    "php", ".net", "asp.net", "c#", "csharp", "angular", "vue", "vuejs",
    "sharepoint", "dotnet",
    "game", "unity", "unreal", "blockchain", "web3", "solidity",
]

# UAE-only hard filter: job must mention a UAE location to be accepted
GEO_KEYWORDS = [
    "united arab emirates", "uae", "dubai", "abu dhabi", "sharjah",
    "ajman", "ras al khaimah", "fujairah", "umm al quwain",
    "emirates", "dso", "dubai silicon oasis", "dubai internet city",
    "business bay", "jumeirah", "deira", "al barsa",
]

# --- Scoring weights ------------------------------------------------------
SCORE = {
    "query_title_match": 25,     # title contains a search query keyword
    "tech_keyword": 5,           # each matched tech keyword (capped)
    "tech_keyword_cap": 20,
    "junior_friendly": 15,       # junior/entry-level/fresher in text
    "geo_match": 15,             # location in target region
    "freshness_hours": 10,       # posted < 24h
    "low_applicants": 15,        # applicant count signal (< 50)
    "watchlist_company": 15,
    "salary_mentioned": 5,
    "remote": 5,
}

HIGH_SCORE_THRESHOLD = int(os.getenv("INSTANT_ALERT_SCORE", "70"))
DIGEST_HOUR = int(os.getenv("DIGEST_HOUR", "9"))

WATCHLIST_COMPANIES = [c.strip().lower() for c in os.getenv("WATCHLIST_COMPANIES", "").split(",") if c.strip()]
AVOID_COMPANIES = [c.strip().lower() for c in os.getenv("AVOID_COMPANIES", "").split(",") if c.strip()]

DB_PATH = Path(os.getenv("DB_PATH", str(DB_PATH)))
