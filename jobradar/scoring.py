"""Filter + score jobs. Returns (accepted, score, reasons) or (None, 0, [reasons])."""
from __future__ import annotations

import re

from jobradar import config
from jobradar.models import Job


def _text(job: Job) -> str:
    return f"{job.title} {job.description} {job.location}".lower()


def evaluate(job: Job) -> tuple[bool, int, list[str]]:
    text = _text(job)
    title = job.title.lower()
    reasons: list[str] = []
    score = 0

    # --- hard excludes -----------------------------------------------------
    # title: substring match; description: word-boundary match (avoid "lead" in "leader")
    desc_l = job.description.lower()[:1500]
    if any(k in title for k in config.EXCLUDE_KEYWORDS) or \
            any(re.search(rf"\b{re.escape(k)}\b", desc_l) for k in config.EXCLUDE_KEYWORDS):
        return False, 0, []

    company_l = job.company.lower()
    if any(c in company_l for c in config.AVOID_COMPANIES):
        return False, 0, ["avoid-list company"]

    # --- hard geo filter: UAE only ------------------------------------------
    loc_l = job.location.lower()
    if not any(g in loc_l for g in config.GEO_KEYWORDS):
        return False, 0, []

    # --- must look like a dev role -----------------------------------------
    if not any(k in title for k in config.TITLE_KEYWORDS):
        return False, 0, []
    # description/title should hit at least one include keyword OR be a generic SWE title
    hits_include = [k for k in config.INCLUDE_KEYWORDS if k in text]
    generic_titles = ("software engineer", "developer", "engineer")
    if not hits_include and not any(k in title for k in generic_titles):
        return False, 0, []

    # --- scoring -------------------------------------------------------------
    if any(k in title for k in ("full stack", "fullstack", "full-stack", "backend", "back-end", "back end", "mern", "node")):
        score += config.SCORE["query_title_match"]
        reasons.append("target role")

    tech_hits = [k for k in hits_include if k not in ("junior", "entry level", "entry-level", "associate", "graduate", "fresher")]
    if tech_hits:
        pts = min(len(tech_hits) * config.SCORE["tech_keyword"], config.SCORE["tech_keyword_cap"])
        score += pts
        reasons.append(f"+{pts} tech keywords ({', '.join(tech_hits[:4])})")

    if any(k in text for k in ("junior", "entry level", "entry-level", "entry level", "0-2", "0-3", "1-3", "1-2", "fresher", "graduate", "associate")):
        score += config.SCORE["junior_friendly"]
        reasons.append("junior-friendly")

    score += config.SCORE["geo_match"]
    reasons.append("UAE")

    age = job.age_hours
    if age is not None and age <= 24:
        score += config.SCORE["freshness_hours"]
        reasons.append(f"posted {age:.0f}h ago")

    if job.applicants is not None and job.applicants < 50:
        score += config.SCORE["low_applicants"]
        reasons.append(f"only {job.applicants} applicants")
    elif job.applicants is not None and job.applicants > 200:
        score -= 10
        reasons.append("high competition")

    if any(c in company_l for c in config.WATCHLIST_COMPANIES):
        score += config.SCORE["watchlist_company"]
        reasons.append("watchlist company")

    if job.salary or re.search(r"\b(aed|sar|qar|usd|\$|€|£)\s?\d", text):
        score += config.SCORE["salary_mentioned"]
        reasons.append("salary visible")

    if "remote" in loc_l or "remote" in title:
        score += config.SCORE["remote"]
        reasons.append("remote")

    return True, max(0, min(100, score)), reasons
