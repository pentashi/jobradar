"""LinkedIn guest jobs endpoint (no login required).

Uses the public jobs-guest seeMoreJobPostings API which returns HTML cards.
Honors robots/ToS risk: low volume, randomized delays, query rotation.
Set LINKEDIN_COOKIE (li_at + JSESSIONID) in .env for authenticated session later.
"""
from __future__ import annotations

import os
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from jobradar import config
from jobradar.models import Job, parse_posted_at
from .base import Source, get, polite_sleep

GUEST_API = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"


class LinkedInSource(Source):
    name = "linkedin"
    interval_seconds = 900  # 15 min — be gentle, LinkedIn bans fast

    def fetch(self):
        cookie = os.getenv("LINKEDIN_COOKIE", "")
        cookies = {}
        if cookie:
            for part in cookie.split(";"):
                if "=" in part:
                    k, v = part.strip().split("=", 1)
                    cookies[k] = v

        queries = config.SEARCH_QUERIES
        locations = config.LOCATIONS
        # Rotate: each run does a subset so we spread load over time
        import itertools, random
        pairs = list(itertools.product(queries, locations))
        random.shuffle(pairs)
        batch = pairs[:8]  # max 8 searches per run (rotates each cycle)

        for keywords, location in batch:
            for start in (0, 10):
                params = [
                    ("keywords", keywords),
                    ("location", location),
                    ("start", start),
                    ("f_TPR", "r604800"),  # past week; dedup handles repeats
                    ("f_E", "2"),          # entry level
                    ("f_E", "3"),          # associate — OR'd by LinkedIn
                ]
                try:
                    resp = get(GUEST_API, params=params, cookies=cookies)
                except Exception as e:
                    print(f"[linkedin] {keywords}@{location} p{start//10}: {e}")
                    break
                yield from self._parse(resp.text, keywords)
                polite_sleep(2.5, 5.0)

    @staticmethod
    def _parse(html: str, query: str):
        soup = BeautifulSoup(html, "html.parser")
        for card in soup.select("li"):
            title_el = card.select_one(".base-search-card__title")
            link_el = card.select_one("a.base-card__full-link")
            if not title_el or not link_el:
                continue
            company_el = card.select_one(".base-search-card__subtitle")
            loc_el = card.select_one(".job-search-card__location")
            time_el = card.select_one("time")
            posted_text = ""
            posted_at = None
            if time_el:
                posted_text = time_el.get_text(strip=True)
                dt = time_el.get("datetime")
                if dt:
                    try:
                        from datetime import datetime, timezone
                        posted_at = datetime.fromisoformat(dt).replace(tzinfo=timezone.utc)
                    except ValueError:
                        pass
            if posted_at is None:
                posted_at = parse_posted_at(posted_text)

            title = title_el.get_text(" ", strip=True)
            company = company_el.get_text(" ", strip=True) if company_el else ""
            url = link_el.get("href", "").split("?")[0]

            # applicant count appears in some cards
            applicants = None
            app_text = card.get_text(" ", strip=True)
            import re
            m = re.search(r"(\d+)\+?\s+applicants?", app_text, re.I)
            if m:
                applicants = int(m.group(1))

            yield Job(
                source="linkedin",
                title=title,
                company=company,
                url=url,
                location=loc_el.get_text(" ", strip=True) if loc_el else "",
                posted_text=posted_text,
                posted_at=posted_at,
                applicants=applicants,
            )


_JOB_ID_RE = __import__("re").compile(r"-(\d{8,})")


def fetch_detail(job) -> str:
    """Fetch full job description via the guest jobPosting endpoint. No login."""
    m = _JOB_ID_RE.search(job.url)
    if not m:
        return ""
    try:
        resp = get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{m.group(1)}")
        soup = BeautifulSoup(resp.text, "html.parser")
        el = soup.select_one(".show-more-less-html__markup") or soup.select_one(".description__text")
        return el.get_text(" ", strip=True) if el else ""
    except Exception as e:
        print(f"[linkedin] detail {m.group(1)}: {e}")
        return ""
