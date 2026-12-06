"""fatamorgana.ch event detail pages (e.g. /anlaesse/spielnacht-im-drachenaescht-49635444).

Strategy:
1. schema.org Event JSON-LD, if the page has it.
2. Otherwise text parsing: every `dd.mm.yyyy` date on the page, with the
   nearest following `HH:MM - HH:MM` time range (or config defaults).
End times earlier than the start (e.g. 19:30-00:30) roll over to the next day.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .base import Event, get_html

DATE_RE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
TIME_RANGE_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\s*(?:Uhr)?\s*(?:-|–|—|bis)\s*(\d{1,2})[:.](\d{2})\b")
SINGLE_TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\s*Uhr\b")


def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _combine(d: date, start: time, end: time, tz: ZoneInfo) -> tuple[datetime, datetime]:
    s = datetime.combine(d, start, tzinfo=tz)
    e = datetime.combine(d, end, tzinfo=tz)
    if e <= s:
        e += timedelta(days=1)
    return s, e


def _title(soup: BeautifulSoup) -> str:
    for sel in ("h1", 'meta[property="og:title"]', "title"):
        tag = soup.select_one(sel)
        if tag:
            text = tag.get("content") if tag.name == "meta" else tag.get_text(" ", strip=True)
            if text:
                # "Spielnacht im DracheNäscht | Anlässe | DracheNäscht & Fata Morgana"
                return re.split(r"\s+[|–]\s+", text)[0].strip()
    return "Event"


def _description(soup: BeautifulSoup) -> str:
    tag = soup.select_one('meta[name="description"], meta[property="og:description"]')
    return (tag.get("content") or "").strip() if tag else ""


def _from_jsonld(soup: BeautifulSoup, tz: ZoneInfo) -> list[tuple[datetime, datetime]]:
    out = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for it in items:
            if not isinstance(it, dict) or "Event" not in str(it.get("@type", "")):
                continue
            try:
                s = datetime.fromisoformat(it["startDate"])
                e = datetime.fromisoformat(it.get("endDate") or it["startDate"])
            except (KeyError, ValueError):
                continue
            s = s if s.tzinfo else s.replace(tzinfo=tz)
            e = e if e.tzinfo else e.replace(tzinfo=tz)
            if e <= s:
                e = s + timedelta(hours=4)
            out.append((s, e))
    return out


def _from_text(text: str, tz: ZoneInfo, default_start: str, default_end: str) -> list[tuple[datetime, datetime]]:
    # Page-wide time range as fallback (often stated once for all dates).
    page_range = TIME_RANGE_RE.search(text)
    out = []
    for m in DATE_RE.finditer(text):
        try:
            d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        window = text[m.end(): m.end() + 80]
        next_date = DATE_RE.search(window)
        if next_date:
            window = window[: next_date.start()]
        r = TIME_RANGE_RE.search(window) or page_range
        if r:
            st, en = time(int(r.group(1)), int(r.group(2))), time(int(r.group(3)), int(r.group(4)))
        else:
            single = SINGLE_TIME_RE.search(window)
            st = time(int(single.group(1)), int(single.group(2))) if single else _hm(default_start)
            en = _hm(default_end)
        out.append(_combine(d, st, en, tz))
    return out


def fetch_event_page(cfg: dict, tz: ZoneInfo, html: str | None = None) -> list[Event]:
    url = cfg["url"]
    html = html if html is not None else get_html(url)
    soup = BeautifulSoup(html, "html.parser")

    title = cfg.get("title") or _title(soup)
    description = cfg.get("description") or _description(soup)
    location = cfg.get("location", "")

    slots = _from_jsonld(soup, tz)
    if not slots:
        for junk in soup(["script", "style", "nav", "footer", "header"]):
            junk.decompose()
        main = soup.select_one("main, article, #content, .content") or soup.body or soup
        text = main.get_text(" ", strip=True)
        slots = _from_text(text, tz, cfg.get("default_start", "19:00"), cfg.get("default_end", "23:00"))

    # De-duplicate (dates often appear twice on a page).
    seen, events = set(), []
    for s, e in sorted(slots):
        if s in seen:
            continue
        seen.add(s)
        events.append(Event(
            title=title,
            start=s,
            end=e,
            location=location,
            url=url,
            description=(description + "\n\n" if description else "") + url,
        ))
    return events
