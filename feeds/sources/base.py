"""Shared types and helpers for feed sources."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time as _time
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("feeds")

USER_AGENT = "Mozilla/5.0 (compatible; ics-generator/1.0; +https://github.com/andygubser/ics-generator)"

_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "de-CH,de;q=0.9,en;q=0.8"})
# Runners occasionally lose connections; retry a few times (waits 5, 10, 20 s).
_RETRY = Retry(total=3, backoff_factor=5, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
_SESSION.mount("https://", HTTPAdapter(max_retries=_RETRY))
_SESSION.mount("http://", HTTPAdapter(max_retries=_RETRY))


@dataclass
class Event:
    title: str
    start: datetime | date  # timezone-aware datetime, or a date for all-day events
    end: datetime | date  # exclusive end (for all-day events: the day after)
    location: str = ""
    url: str = ""
    description: str = ""
    uid: str = field(default="")
    source: str = ""  # set by the builder: which config source produced the event

    def __post_init__(self) -> None:
        if not self.uid:
            # Stable across runs: same source page + same start => same UID,
            # so calendar clients update instead of duplicating.
            key = f"{self.url}|{self.start.isoformat()}"
            self.uid = hashlib.sha1(key.encode()).hexdigest()[:16] + "@ics-generator"


# --------------------------------------------------------------------------- HTTP


def get_html(url: str, timeout: int = 30) -> str:
    resp = _SESSION.get(url, timeout=timeout)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or resp.encoding
    return resp.text


def get_json(url: str, params: dict | None = None, timeout: int = 30) -> tuple[object, dict]:
    resp = _SESSION.get(url, params=params, timeout=timeout)
    resp.raise_for_status()
    return resp.json(), dict(resp.headers)


def polite_pause(seconds: float = 0.5) -> None:
    """Small delay between requests to the same site."""
    _time.sleep(seconds)


# ------------------------------------------------------------------ date parsing

MONTHS = {
    "januar": 1, "jan": 1, "january": 1, "janvier": 1,
    "februar": 2, "feb": 2, "february": 2, "février": 2, "fevrier": 2,
    "märz": 3, "maerz": 3, "mär": 3, "march": 3, "mars": 3,
    "april": 4, "apr": 4, "avril": 4,
    "mai": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6, "juin": 6,
    "juli": 7, "jul": 7, "july": 7, "juillet": 7,
    "august": 8, "aug": 8, "août": 8, "aout": 8,
    "september": 9, "sep": 9, "sept": 9, "septembre": 9,
    "oktober": 10, "okt": 10, "october": 10, "oct": 10, "octobre": 10,
    "november": 11, "nov": 11, "novembre": 11,
    "dezember": 12, "dez": 12, "december": 12, "dec": 12, "décembre": 12, "decembre": 12,
}

_DATE_WORDS_RE = re.compile(r"(\d{1,2})\.?\s+([A-Za-zÄÖÜäöüéèû]+)\.?\s+(\d{4})")
_DATE_NUM_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b")
TIME_RE = re.compile(r"(\d{1,2})[:.](\d{2})")


def parse_date(text: str) -> date | None:
    """'9. Februar 2027', '9 février 2027', '09.02.2027' or '09.02.27' -> date."""
    m = _DATE_WORDS_RE.search(text)
    if m and m.group(2).lower() in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            pass
    m = _DATE_NUM_RE.search(text)
    if m:
        year = int(m.group(3))
        year += 2000 if year < 100 else 0
        try:
            return date(year, int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def parse_times(text: str) -> tuple[time | None, time | None]:
    """'18:30 - 21:00' -> (18:30, 21:00); 'Ab 18:30' -> (18:30, None)."""
    found = [time(int(h), int(m)) for h, m in TIME_RE.findall(text) if int(h) < 24 and int(m) < 60]
    if not found:
        return None, None
    return found[0], (found[1] if len(found) > 1 else None)


def make_slot(
    start_day: date,
    start_time: time | None,
    end_time: time | None,
    tz: ZoneInfo,
    end_day: date | None = None,
    default_hours: float = 2,
) -> tuple[datetime | date, datetime | date]:
    """Build (start, end). Without a start time the event is all-day.

    A missing or zero-length end gets `default_hours`; an end before the start
    on the same day (e.g. 19:30-00:30) rolls over to the next day.
    """
    if start_time is None:
        last = end_day or start_day
        return start_day, last + timedelta(days=1)
    s = datetime.combine(start_day, start_time, tzinfo=tz)
    if end_time is None:
        return s, s + timedelta(hours=default_hours)
    e = datetime.combine(end_day or start_day, end_time, tzinfo=tz)
    if e == s:
        e = s + timedelta(hours=default_hours)
    elif e < s:
        e += timedelta(days=1)
    return s, e


# ---------------------------------------------------------- schema.org JSON-LD


def _iter_jsonld(soup) -> list[dict]:
    out: list[dict] = []

    def walk(node):
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            out.append(node)
            if "@graph" in node:
                walk(node["@graph"])

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(script.string or script.get_text() or ""))
        except (json.JSONDecodeError, TypeError):
            continue
    return out


def _is_event(node: dict) -> bool:
    t = node.get("@type", "")
    types = t if isinstance(t, list) else [t]
    return any(str(x).endswith("Event") for x in types)


def _location_text(loc) -> str:
    if isinstance(loc, list):
        return "; ".join(filter(None, (_location_text(x) for x in loc)))
    if isinstance(loc, str):
        return loc
    if not isinstance(loc, dict):
        return ""
    if "VirtualLocation" in str(loc.get("@type", "")):
        return "Online"
    parts = [loc.get("name", "")]
    addr = loc.get("address")
    if isinstance(addr, dict):
        street = addr.get("streetAddress", "")
        town = " ".join(filter(None, [addr.get("postalCode", ""), addr.get("addressLocality", "")]))
        parts += [street, town]
    elif isinstance(addr, str):
        parts.append(addr)
    seen, clean = set(), []
    for p in parts:
        p = (p or "").strip()
        if p and p.lower() not in seen:
            seen.add(p.lower())
            clean.append(p)
    return ", ".join(clean)


def jsonld_events(soup, tz: ZoneInfo, default_hours: float = 2) -> list[dict]:
    """All schema.org Event objects on a page, normalised to dicts with
    name, start, end, location, description, url, organizer."""
    events = []
    for node in _iter_jsonld(soup):
        if not _is_event(node) or not node.get("startDate"):
            continue
        raw_s, raw_e = str(node["startDate"]), str(node.get("endDate") or "")
        try:
            if len(raw_s) == 10:  # date only -> all-day
                s_day = date.fromisoformat(raw_s)
                e_day = date.fromisoformat(raw_e[:10]) if raw_e else s_day
                start, end = s_day, e_day + timedelta(days=1)
            else:
                start = datetime.fromisoformat(raw_s.replace("Z", "+00:00"))
                start = start if start.tzinfo else start.replace(tzinfo=tz)
                end = datetime.fromisoformat(raw_e.replace("Z", "+00:00")) if raw_e else None
                if end is not None and not end.tzinfo:
                    end = end.replace(tzinfo=tz)
                if end is None or end <= start:
                    end = start + timedelta(hours=default_hours)
        except ValueError:
            continue
        org = node.get("organizer")
        if isinstance(org, list):
            org = org[0] if org else {}
        events.append({
            "name": str(node.get("name", "")).strip(),
            "start": start,
            "end": end,
            "location": _location_text(node.get("location")),
            "description": str(node.get("description", "")).strip(),
            "url": str(node.get("url", "")),
            "organizer": (org.get("name", "") if isinstance(org, dict) else str(org or "")),
        })
    return events
