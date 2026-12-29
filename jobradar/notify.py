"""Discord notifications: instant pings for high-score jobs, digest for the rest."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

import requests

from jobradar import config
from jobradar.db import mark_notified, unnotified_filtered

MAX_LEN = 1900  # Discord message limit is 2000


def _post(webhook: str, payload: dict) -> None:
    r = requests.post(webhook, json=payload, timeout=15)
    r.raise_for_status()


def _embed(job: sqlite3.Row) -> dict:
    age = ""
    if job["posted_at"]:
        try:
            posted = datetime.fromisoformat(job["posted_at"])
            hrs = (datetime.now(timezone.utc) - posted).total_seconds() / 3600
            age = f" · posted {hrs:.0f}h ago" if hrs < 48 else f" · posted {hrs/24:.0f}d ago"
        except Exception:
            pass
    app = f" · {job['applicants']} applicants" if job["applicants"] is not None else ""
    return {
        "title": f"[{job['score']}] {job['title'][:200]}",
        "url": job["url"],
        "color": 0x2ECC71 if job["score"] >= config.HIGH_SCORE_THRESHOLD else 0xF1C40F,
        "fields": [
            {"name": "Company", "value": job["company"] or "?", "inline": True},
            {"name": "Location", "value": job["location"] or "?", "inline": True},
            {"name": "Source", "value": job["source"], "inline": True},
            {"name": "Why", "value": (job["reasons"] or "")[:1000] or "-", "inline": False},
        ],
        "footer": {"text": f"score {job['score']}{age}{app}"},
    }


def send_instant(webhook: str, jobs: list[sqlite3.Row]) -> int:
    sent = 0
    for job in jobs[:5]:  # cap burst
        try:
            _post(webhook, {"embeds": [_embed(job)]})
            sent += 1
        except Exception as e:
            print(f"[discord] instant send failed: {e}")
    if sent:
        mark_notified([j["dedup_key"] for j in jobs[:sent]])
    return sent


def send_digest(webhook: str, min_score: int = 20, limit: int = 40) -> int:
    jobs = unnotified_filtered(min_score=min_score, limit=limit)
    if not jobs:
        return 0

    lines = [f"**JobRadar digest — {len(jobs)} new matches**\n"]
    for j in jobs:
        loc = f" · {j['location']}" if j["location"] else ""
        lines.append(f"• **[{j['score']}]** [{j['title'][:80]}]({j['url']}) — {j['company']}{loc}")

    # chunk into <=1900 char messages
    chunks, cur = [], ""
    for line in lines:
        if len(cur) + len(line) + 1 > MAX_LEN:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    if cur:
        chunks.append(cur)

    for chunk in chunks:
        _post(webhook, {"content": chunk})

    mark_notified([j["dedup_key"] for j in jobs])
    return len(jobs)


def send_test(webhook: str) -> None:
    _post(webhook, {"content": "JobRadar online — alerts will land here."})
