"""Shared HTTP helpers for source connectors."""
from __future__ import annotations

import random
import time
from typing import Iterator

import requests

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
]

_session = requests.Session()


def get(url: str, **kwargs) -> requests.Response:
    headers = kwargs.pop("headers", {})
    headers.setdefault("User-Agent", random.choice(USER_AGENTS))
    headers.setdefault("Accept-Language", "en-US,en;q=0.9")
    resp = _session.get(url, headers=headers, timeout=20, **kwargs)
    if resp.status_code == 429:
        time.sleep(random.uniform(10, 30))
        resp = _session.get(url, headers=headers, timeout=20, **kwargs)
    resp.raise_for_status()
    return resp


def polite_sleep(min_s: float = 1.5, max_s: float = 4.0) -> None:
    time.sleep(random.uniform(min_s, max_s))


class Source:
    """Base connector. Subclasses implement fetch() yielding Job objects."""

    name: str = "base"
    interval_seconds: int = 300
    enabled: bool = True

    def fetch(self) -> Iterator:
        raise NotImplementedError
