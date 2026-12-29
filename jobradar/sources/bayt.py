"""Bayt.com jobs — GCC-focused board, scrapeable search pages."""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from jobradar import config
from jobradar.models import Job, parse_posted_at
from .base import Source, get, polite_sleep

SEARCH_URL = "https://www.bayt.com/en/uae/jobs/"


class BaytSource(Source):
    name = "bayt"
    interval_seconds = 600
    enabled = False  # 403 Cloudflare-blocked; needs Playwright

    def fetch(self):
        # Bayt search supports ?q=keyword ; we rotate through queries
        for q in config.SEARCH_QUERIES[:5]:
            url = f"{SEARCH_URL}?q={quote_plus(q)}&options%5Bsort%5D%5B%5D=d"
            try:
                resp = get(url)
            except Exception as e:
                print(f"[bayt] {q}: {e}")
                continue
            yield from self._parse(resp.text)
            polite_sleep()

    @staticmethod
    def _parse(html: str):
        soup = BeautifulSoup(html, "html.parser")
        # Bayt renders job cards as li elements containing links to /jobs/<slug>-<id>/
        seen = set()
        for a in soup.find_all("a", href=re.compile(r"/en/\w+/jobs/[^/]+-\d+/")):
            href = a.get("href", "")
            if href in seen:
                continue
            seen.add(href)
            card = a.find_parent(["li", "div"], class_=re.compile(r"job|item|card", re.I))
            scope = card if card else a.parent
            if scope is None:
                scope = a

            title = ""
            for sel in ("h2", "h3", ".job-title", "[data-testid*='title']"):
                el = scope.select_one(sel) if hasattr(scope, "select_one") else None
                if el and el.get_text(strip=True):
                    title = el.get_text(" ", strip=True)
                    break
            if not title:
                title = a.get_text(" ", strip=True)
            if not title:
                continue

            company = ""
            for sel in (".job-company", "[class*='company']", "[data-testid*='company']"):
                el = scope.select_one(sel)
                if el and el.get_text(strip=True):
                    company = el.get_text(" ", strip=True)
                    break

            loc_el = scope.select_one("[class*='location'], .job-location") if hasattr(scope, "select_one") else None
            location = loc_el.get_text(" ", strip=True) if loc_el else ""

            text = scope.get_text(" ", strip=True)
            posted_text = ""
            m = re.search(r"(\d+\+?\s+(?:minute|hour|day|week|month)s?\s+ago)", text, re.I)
            if m:
                posted_text = m.group(1)

            applicants = None
            m2 = re.search(r"(\d+)\+?\s+applicants?", text, re.I)
            if m2:
                applicants = int(m2.group(1))

            url = href if href.startswith("http") else f"https://www.bayt.com{href}"
            yield Job(
                source="bayt",
                title=title,
                company=company,
                url=url.split("?")[0],
                location=location,
                posted_text=posted_text,
                posted_at=parse_posted_at(posted_text),
                applicants=applicants,
            )
