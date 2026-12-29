"""Free public job-board JSON APIs: RemoteOK + Arbeitnow.

Caveats: RemoteOK/Arbeitnow are remote-first and mostly EU/global — our geo
scorer still applies ("remote"/"worldwide" score in-region). RemoteOK asks for
attribution; we link back to their listing URLs which satisfies that.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .base import Source, get, polite_sleep
from jobradar.models import Job


def _ts(value) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


class RemoteJobsAPI(Source):
    name = "remote_api"
    interval_seconds = 1800  # 30 min — these boards update slowly

    def fetch(self):
        yield from self._remoteok()
        polite_sleep(2, 4)
        yield from self._arbeitnow()

    @staticmethod
    def _remoteok():
        try:
            data = get("https://remoteok.com/api", headers={"User-Agent": "jobradar/1.0"}).json()
        except Exception as e:
            print(f"[remoteok] {e}")
            return
        for job in data[1:]:  # first element is legal/meta
            yield Job(
                source="remoteok",
                title=job.get("position", ""),
                company=job.get("company", ""),
                url=job.get("url", ""),
                location=job.get("location", "") or "Remote",
                description=" ".join(job.get("tags", [])),
                salary=str(job.get("salary_min") or ""),
                posted_at=_ts(job.get("date")),
            )

    @staticmethod
    def _arbeitnow():
        try:
            data = get("https://www.arbeitnow.com/api/job-board-api?remote=true").json()
        except Exception as e:
            print(f"[arbeitnow] {e}")
            return
        for job in data.get("data", []):
            yield Job(
                source="arbeitnow",
                title=job.get("title", ""),
                company=job.get("company_name", ""),
                url=job.get("url", ""),
                location="Remote" if job.get("remote") else job.get("location", ""),
                description=(job.get("description") or "")[:2000],
                posted_at=_ts(job.get("created_at")),
            )
