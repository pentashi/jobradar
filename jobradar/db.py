"""SQLite persistence: dedup, status tracking, digest queue."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from jobradar import config
from jobradar.models import Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    dedup_key TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    url TEXT NOT NULL,
    location TEXT DEFAULT '',
    description TEXT DEFAULT '',
    posted_text TEXT DEFAULT '',
    posted_at TEXT,
    applicants INTEGER,
    salary TEXT DEFAULT '',
    score INTEGER DEFAULT 0,
    reasons TEXT DEFAULT '',
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    notified INTEGER DEFAULT 0,
    status TEXT DEFAULT 'new'
);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_notified ON jobs(notified, status);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init_db() -> None:
    with conn() as c:
        c.executescript(SCHEMA)


def seen_keys() -> set[str]:
    with conn() as c:
        return {r["dedup_key"] for r in c.execute("SELECT dedup_key FROM jobs")}


def upsert_jobs(jobs: list[Job]) -> list[Job]:
    """Insert new jobs only; returns the subset that was actually new."""
    init_db()
    new_jobs: list[Job] = []
    now = _now()
    with conn() as c:
        for j in jobs:
            cur = c.execute(
                """INSERT OR IGNORE INTO jobs
                   (dedup_key, source, title, company, url, location,
                    description, posted_text, posted_at, applicants, salary,
                    score, reasons, first_seen_at, last_seen_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    j.dedup_key, j.source, j.title, j.company, j.url,
                    j.location, j.description[:4000], j.posted_text,
                    j.posted_at.isoformat() if j.posted_at else None,
                    j.applicants, j.salary, j.score, j.reasons, now, now,
                ),
            )
            if cur.rowcount:
                new_jobs.append(j)
        # touch last_seen for everything we saw
        for j in jobs:
            c.execute(
                "UPDATE jobs SET last_seen_at=? WHERE dedup_key=?",
                (now, j.dedup_key),
            )
    return new_jobs


def save_score(dedup_key: str, score: int, reasons: str) -> None:
    with conn() as c:
        c.execute(
            "UPDATE jobs SET score=?, reasons=? WHERE dedup_key=?",
            (score, reasons, dedup_key),
        )


def mark_notified(dedup_keys: list[str]) -> None:
    with conn() as c:
        c.executemany(
            "UPDATE jobs SET notified=1, status='applied_pending' WHERE dedup_key=?",
            [(k,) for k in dedup_keys],
        )


def mark_status(dedup_key: str, status: str) -> None:
    with conn() as c:
        c.execute("UPDATE jobs SET status=? WHERE dedup_key=?", (status, dedup_key))


def unnotified_filtered(min_score: int = 0, limit: int = 50) -> list[sqlite3.Row]:
    with conn() as c:
        return list(c.execute(
            """SELECT * FROM jobs
               WHERE notified=0 AND score>=?
               ORDER BY score DESC, first_seen_at DESC LIMIT ?""",
            (min_score, limit),
        ))


def stats() -> dict:
    with conn() as c:
        total = c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        by_source = dict(c.execute(
            "SELECT source, COUNT(*) FROM jobs GROUP BY source").fetchall())
        high = c.execute("SELECT COUNT(*) FROM jobs WHERE score>=?",
                         (config.HIGH_SCORE_THRESHOLD,)).fetchone()[0]
        applied = c.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('applied','interviewing','offer','rejected')"
        ).fetchone()[0]
    return {"total": total, "by_source": by_source, "high_score": high, "tracked": applied}
