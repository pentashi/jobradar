"""Job data model shared by all source connectors."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


@dataclass
class Job:
    source: str                 # "linkedin" | "bayt" | ...
    title: str
    company: str
    url: str
    location: str = ""
    description: str = ""
    posted_text: str = ""       # raw "2 days ago" style string
    posted_at: datetime | None = None
    applicants: int | None = None
    salary: str = ""
    score: int = 0
    reasons: str = ""
    first_seen_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def dedup_key(self) -> str:
        # Prefer the job's unique ID from the URL (e.g. LinkedIn /jobs/view/...-4506166219)
        m = re.search(r"-(\d{8,})", self.url)
        if m:
            return hashlib.sha1(f"id:{m.group(1)}".encode()).hexdigest()[:16]
        norm = re.sub(r"\s+", " ", f"{self.title}|{self.company}|{self.location}".lower())
        return hashlib.sha1(norm.encode()).hexdigest()[:16]

    @property
    def age_hours(self) -> float | None:
        if not self.posted_at:
            return None
        return max(0.0, (datetime.now(timezone.utc) - self.posted_at).total_seconds() / 3600)


_REL_RE = re.compile(r"(\d+)\+?\s*(minute|hour|day|week|month)s?\s+ago", re.I)


def parse_posted_at(text: str) -> datetime | None:
    """Parse '2 days ago' / '30+ minutes ago' style strings."""
    if not text:
        return None
    m = _REL_RE.search(text)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2).lower()
    delta = {
        "minute": timedelta(minutes=n),
        "hour": timedelta(hours=n),
        "day": timedelta(days=n),
        "week": timedelta(weeks=n),
        "month": timedelta(days=30 * n),
    }[unit]
    return datetime.now(timezone.utc) - delta
