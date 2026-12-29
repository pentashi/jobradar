"""Company career-page ATS connectors.

Greenhouse and Lever expose PUBLIC JSON APIs — no scraping, no bans.
Configure boards in .env:

  GREENHOUSE_BOARDS=careem:careem,tabby:tabby
  LEVER_BOARDS=somecompany
  ASHBY_BOARDS=someorg
  WORKABLE_ACCOUNTS=salla,foodics,bayutdubizzle
  SMARTRECRUITERS=deliveryhero,namshi

Format: company-slug:greenhouse-board-token (the token is the board name in
https://boards.greenhouse.io/<token>). For Lever it's just the company slug
from https://jobs.lever.co/<slug>.
"""
from __future__ import annotations

import os
from datetime import datetime
from urllib.parse import quote

from .base import Source, get, polite_sleep
from jobradar.models import Job


def _parse_date(value) -> "datetime | None":
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _gh_boards() -> list[tuple[str, str]]:
    raw = os.getenv("GREENHOUSE_BOARDS", "")
    out = []
    for part in raw.split(","):
        part = part.strip()
        if ":" in part:
            company, token = part.split(":", 1)
            out.append((company.strip(), token.strip()))
    return out


def _lever_boards() -> list[str]:
    return [s.strip() for s in os.getenv("LEVER_BOARDS", "").split(",") if s.strip()]


def _ashby_boards() -> list[str]:
    return [s.strip() for s in os.getenv("ASHBY_BOARDS", "").split(",") if s.strip()]


def _workable_accounts() -> list[str]:
    return [s.strip() for s in os.getenv("WORKABLE_ACCOUNTS", "").split(",") if s.strip()]


def _smartrecruiters() -> list[str]:
    return [s.strip() for s in os.getenv("SMARTRECRUITERS", "").split(",") if s.strip()]


class ATSBoardsSource(Source):
    name = "ats"
    interval_seconds = 600

    def fetch(self):
        for company, token in _gh_boards():
            url = f"https://boards-api.greenhouse.io/v1/boards/{quote(token)}/jobs"
            try:
                data = get(url).json()
            except Exception as e:
                print(f"[ats/greenhouse] {company}: {e}")
                continue
            for job in data.get("jobs", []):
                loc = (job.get("location") or {}).get("name", "")
                yield Job(
                    source="ats",
                    title=job.get("title", ""),
                    company=company.title(),
                    url=job.get("absolute_url", ""),
                    location=loc,
                    description="",
                    salary="",
                )
            polite_sleep()

        for slug in _lever_boards():
            url = f"https://api.lever.co/v0/postings/{quote(slug)}?mode=json"
            try:
                data = get(url).json()
            except Exception as e:
                print(f"[ats/lever] {slug}: {e}")
                continue
            if isinstance(data, dict):
                continue
            for job in data:
                cats = job.get("categories") or {}
                yield Job(
                    source="ats",
                    title=job.get("text", ""),
                    company=slug.title(),
                    url=job.get("hostedUrl", ""),
                    location=cats.get("location", ""),
                    description=(job.get("description") or "")[:2000],
                )
            polite_sleep()

        for org in _ashby_boards():
            url = f"https://api.ashbyhq.com/posting-api/job-board/{quote(org)}"
            try:
                data = get(url).json()
            except Exception as e:
                print(f"[ats/ashby] {org}: {e}")
                continue
            for job in data.get("jobs", []):
                loc = job.get("location") or ""
                if isinstance(loc, dict):
                    loc = loc.get("name", "")
                yield Job(
                    source="ats",
                    title=job.get("title", ""),
                    company=org.title(),
                    url=job.get("jobUrl", ""),
                    location=loc,
                    description=(job.get("descriptionHtml") or "")[:2000],
                )
            polite_sleep()

        for acct in _workable_accounts():
            url = f"https://apply.workable.com/api/v1/widget/accounts/{quote(acct)}"
            try:
                data = get(url).json()
            except Exception as e:
                print(f"[ats/workable] {acct}: {e}")
                continue
            for job in data.get("jobs", []):
                loc = ", ".join(filter(None, [
                    job.get("city") or "",
                    job.get("country") or "",
                ])) or (job.get("locations") or [{}])[0].get("city", "")
                yield Job(
                    source="ats",
                    title=job.get("title", ""),
                    company=acct.replace("-", " ").title(),
                    url=job.get("url") or job.get("application_url", ""),
                    location=loc,
                    description=job.get("description", "")[:2000],
                    posted_at=_parse_date(job.get("published_on")),
                )
            polite_sleep()

        for comp in _smartrecruiters():
            url = f"https://api.smartrecruiters.com/v1/companies/{quote(comp)}/postings?limit=100"
            try:
                data = get(url).json()
            except Exception as e:
                print(f"[ats/smartrecruiters] {comp}: {e}")
                continue
            for job in data.get("content", []):
                loc = job.get("location") or {}
                loc_str = ", ".join(filter(None, [
                    loc.get("city", ""), loc.get("region", ""), loc.get("country", ""),
                ])) or ("Remote" if loc.get("remote") else "")
                jid = job.get("id", "")
                yield Job(
                    source="ats",
                    title=job.get("name", ""),
                    company=(job.get("company") or {}).get("name", comp.title()),
                    url=job.get("applyUrl") or f"https://jobs.smartrecruiters.com/{comp}/{jid}",
                    location=loc_str,
                    description="",
                    posted_at=_parse_date(job.get("releasedDate")),
                )
            polite_sleep()
