"""glp lab events page (https://www.glplab.ch/veranstaltungen/).

Listing: each event is an <a class="home__content"> with
    <p class="tag">03.02.27 / Ab 18:30 Zürich</p>, <h2 class="headline">, <p class="lead">
Detail page: a box reading "Ort / Zug / Park Tower / Datum / 07.04.2027 / 18:30 – 20:30 Uhr",
used for the end time and the full place (listing values are the fallback).
"""

from __future__ import annotations

import re
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .base import Event, get_html, log, make_slot, parse_date, parse_times, polite_pause

TAG_RE = re.compile(r"^\s*(\d{1,2}\.\d{1,2}\.\d{2,4})\s*(?:/\s*(?:ab\s+)?(\d{1,2}[:.]\d{2})?)?\s*(.*)$", re.I)
DETAIL_RE = re.compile(
    r"(?:^|\n)Ort\n(?P<place>.+?)\nDatum\n(?P<date>\d{1,2}\.\d{1,2}\.\d{2,4})\n(?P<time>[^\n]*)",
    re.S | re.I,
)


def parse_listing(html: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.select("a.home__content"):
        tag = a.select_one(".tag")
        head = a.select_one(".headline")
        if not tag or not head:
            continue
        url = urljoin(base_url, a.get("href", ""))
        if url in seen:
            continue
        seen.add(url)
        m = TAG_RE.match(tag.get_text(" ", strip=True))
        if not m:
            continue
        lead = a.select_one(".lead")
        out.append({
            "url": url,
            "title": head.get_text(" ", strip=True),
            "date": m.group(1),
            "time": m.group(2) or "",
            "place": m.group(3).strip(),
            "lead": lead.get_text(" ", strip=True) if lead else "",
        })
    return out


def parse_detail(html: str) -> dict | None:
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup(["script", "style", "nav", "header", "footer"]):
        junk.decompose()
    m = DETAIL_RE.search(soup.get_text("\n", strip=True))
    if not m:
        return None
    place = ", ".join(p.strip() for p in m.group("place").split("\n") if p.strip())
    return {"date": m.group("date"), "time": m.group("time"), "place": place}


def fetch_glplab(cfg: dict, tz: ZoneInfo) -> list[Event]:
    url = cfg.get("url", "https://www.glplab.ch/veranstaltungen/")
    events = []
    for item in parse_listing(get_html(url), url):
        detail = None
        try:
            polite_pause(0.3)
            detail = parse_detail(get_html(item["url"]))
        except Exception as exc:  # listing data is enough
            log.warning("glplab: detail page %s failed: %s", item["url"], exc)
        day = parse_date((detail or item)["date"])
        if day is None:
            continue
        t_start, t_end = parse_times(detail["time"] if detail else item["time"])
        if t_start is None:
            t_start, t_end = parse_times(item["time"])
        start, end = make_slot(day, t_start, t_end, tz, default_hours=cfg.get("default_hours", 2))
        place = (detail or {}).get("place") or item["place"]
        events.append(Event(
            title=item["title"],
            start=start,
            end=end,
            location=place,
            url=item["url"],
            description=(item["lead"] + "\n\n" if item["lead"] else "") + item["url"],
        ))
    return events
