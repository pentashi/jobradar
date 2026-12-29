"""Naukri Gulf — GCC job board. Best-effort public search scraping;
some listings require login, which we skip gracefully."""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from jobradar import config
from jobradar.models import Job, parse_posted_at
from .base import Source, get, polite_sleep


class NaukriGulfSource(Source):
    name = "naukri_gulf"
    interval_seconds = 600
    enabled = False  # connection times out from this network; needs Playwright/session

    def fetch(self):
        for q in config.SEARCH_QUERIES[:4]:
            # naukrigulf search across UAE + Saudi + remote
            url = f"https://www.naukrigulf.com/jobs-in-uae?keyword={quote_plus(q)}"
            try:
                resp = get(url)
            except Exception as e:
                print(f"[naukri] {q}: {e}")
                continue
            yield from self._parse(resp.text)
            polite_sleep()

    @staticmethod
    def _parse(html: str):
        soup = BeautifulSoup(html, "html.parser")
        # naukrigulf job tuples are typically divs with class containing 'srp-jobtuple' or 'jobtuple'
        cards = soup.select("[class*='jobtuple'], [class*='jobTuple'], li.job']") or soup.find_all("div", class_=re.compile(r"job", re.I))
        seen = set()
        for card in cards[:60]:
            a = card.find("a", href=re.compile(r"/job/|/jobs/"))
            if not a:
                continue
            href = a.get("href", "")
            if href in seen:
                continue
            seen.add(href)

            title = ""
            for sel in ("a.title", ".job-title", "h2", "h3", "[class*='title']"):
                el = card.select_one(sel)
                if el and el.get_text(strip=True):
                    title = el.get_text(" ", strip=True)
                    break
            if not title:
                title = a.get_text(" ", strip=True)
            if not title or len(title) < 3:
                continue

            company = ""
            for sel in ("[class*='company']", ".comp-name", "[class*='Company']"):
                el = card.select_one(sel)
                if el and el.get_text(strip=True):
                    company = el.get_text(" ", strip=True)
                    break

            text = card.get_text(" ", strip=True)
            loc_el = card.select_one("[class*='loc'], [class*='location']")
            location = loc_el.get_text(" ", strip=True) if loc_el else ""

            posted_text = ""
            m = re.search(r"(\d+\+?\s+(?:minute|hour|day|week|month)s?\s+ago)", text, re.I)
            if m:
                posted_text = m.group(1)

            url = href if href.startswith("http") else f"https://www.naukrigulf.com{href}"
            yield Job(
                source="naukri_gulf",
                title=title,
                company=company,
                url=url.split("?")[0],
                location=location,
                posted_text=posted_text,
                posted_at=parse_posted_at(posted_text),
            )
