"""Shared types and helpers for feed sources."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime

import requests

USER_AGENT = "Mozilla/5.0 (compatible; ics-generator/1.0; +https://github.com/andygubser/ics-generator)"


@dataclass
class Event:
    title: str
    start: datetime  # timezone-aware
    end: datetime  # timezone-aware
    location: str = ""
    url: str = ""
    description: str = ""
    uid: str = field(default="")

    def __post_init__(self) -> None:
        if not self.uid:
            # Stable across runs: same source page + same start => same UID,
            # so calendar clients update instead of duplicating.
            key = f"{self.url}|{self.start.isoformat()}"
            self.uid = hashlib.sha1(key.encode()).hexdigest()[:16] + "@ics-generator"


def get_html(url: str, timeout: int = 30) -> str:
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or resp.encoding
    return resp.text
