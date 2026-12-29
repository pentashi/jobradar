"""JobRadar scheduler + CLI.

Usage:
  python -m jobradar.main --once        # one poll cycle across all sources
  python -m jobradar.main               # continuous loop (per-source intervals)
  python -m jobradar.main --digest      # send digest now
  python -m jobradar.main --test        # send Discord test message
  python -m jobradar.main --stats       # print DB stats
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime

from jobradar import config
from jobradar import db
from jobradar import notify
from jobradar import scoring
from jobradar.models import Job
from jobradar.sources import ACTIVE_SOURCES
from jobradar.sources.linkedin import fetch_detail as linkedin_detail

ENRICH_MIN_SCORE = 30  # only fetch descriptions for jobs that already look promising


def ingest(source_name: str) -> tuple[int, int]:
    """Fetch from one source, dedup, score, instant-notify. Returns (fetched, new)."""
    src_cls = next(s for s in ACTIVE_SOURCES if s.name == source_name)
    src = src_cls()
    fetched = new_count = 0
    jobs: list[Job] = []
    seen = db.seen_keys()
    for job in src.fetch():
        fetched += 1
        ok, score, reasons = scoring.evaluate(job)
        # only enrich jobs we haven't seen before (dedup key check first)
        if ok and job.dedup_key not in seen and job.source == "linkedin" \
                and score >= ENRICH_MIN_SCORE and not job.description:
            job.description = linkedin_detail(job)
            if job.description:
                ok, score, reasons = scoring.evaluate(job)
                import time as _t
                _t.sleep(1.0)
        if ok:
            job.score, job.reasons = score, "; ".join(reasons)
            jobs.append(job)
    new_jobs = db.upsert_jobs(jobs)
    new_count = len(new_jobs)

    # instant alerts for high scorers
    webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
    if webhook:
        high = [j for j in new_jobs if j.score >= config.HIGH_SCORE_THRESHOLD]
        if high:
            # notify.send_instant reads scored rows from sqlite
            rows = [r for r in db.unnotified_filtered(
                min_score=config.HIGH_SCORE_THRESHOLD, limit=50)
                if r["dedup_key"] in {j.dedup_key for j in high}]
            notify.send_instant(webhook, rows)

    return fetched, new_count


def run_once() -> None:
    db.init_db()
    total_new = 0
    for src_cls in ACTIVE_SOURCES:
        name = src_cls.name
        try:
            f, n = ingest(name)
            total_new += n
            print(f"[{name}] fetched={f} new={n}")
        except Exception as e:
            print(f"[{name}] ERROR: {e}")
    print(f"done. {total_new} new jobs this cycle.")


def run_loop() -> None:
    db.init_db()
    last_run: dict[str, float] = {}
    last_digest_day = None
    print("JobRadar running. Ctrl+C to stop.")
    while True:
        now = time.time()
        for src_cls in ACTIVE_SOURCES:
            name = src_cls.name
            if now - last_run.get(name, 0) >= src_cls.interval_seconds:
                try:
                    f, n = ingest(name)
                    print(f"[{datetime.now():%H:%M:%S}] [{name}] fetched={f} new={n}")
                except Exception as e:
                    print(f"[{name}] ERROR: {e}")
                last_run[name] = now

        # digest at configured local hour, once per day
        webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
        today = datetime.now().date()
        if webhook and datetime.now().hour == config.DIGEST_HOUR and last_digest_day != today:
            try:
                count = notify.send_digest(webhook)
                print(f"digest sent: {count} jobs")
                last_digest_day = today
            except Exception as e:
                print(f"digest failed: {e}")

        time.sleep(30)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--once", action="store_true")
    p.add_argument("--digest", action="store_true")
    p.add_argument("--test", action="store_true")
    p.add_argument("--stats", action="store_true")
    p.add_argument("--source", metavar="NAME", help="run only one source")
    args = p.parse_args()

    if args.stats:
        db.init_db()
        print(db.stats())
        return

    webhook = os.getenv("DISCORD_WEBHOOK_URL", "")
    if args.test:
        if not webhook:
            sys.exit("DISCORD_WEBHOOK_URL not set in .env")
        notify.send_test(webhook)
        print("test message sent")
        return

    if args.digest:
        if not webhook:
            sys.exit("DISCORD_WEBHOOK_URL not set in .env")
        n = notify.send_digest(webhook)
        print(f"digest sent: {n} jobs")
        return

    if args.source:
        db.init_db()
        f, n = ingest(args.source)
        print(f"[{args.source}] fetched={f} new={n}")
        return

    if args.once:
        run_once()
    else:
        run_loop()


if __name__ == "__main__":
    main()
