"""Generic: a listing page that links to event pages carrying schema.org Event JSON-LD.

Works for Eventfrog search/organizer pages (event links contain "/p/") and
Wix sites with the Wix Events app (event links contain "/event-details/").

Config keys (besides `type: jsonld_links`):
    url:           listing page
    link_pattern:  regex an event link must match
    include:       regex (case-insensitive) that name, description or organizer must
                   match, for fuzzy search pages (optional)
    max_links:     max event pages fetched per run (default 30)
    default_hours: duration when the page gives no end (default 2)
"""

from __future__ import annotations

import re
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .base import Event, get_html, jsonld_events, log, polite_pause


def event_links(html: str, base_url: str, pattern: str) -> list[str]:
    rx = re.compile(pattern)
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"]).split("#")[0]
        if rx.search(href) and href not in out:
            out.append(href)
    return out


def fetch_jsonld_links(cfg: dict, tz: ZoneInfo) -> list[Event]:
    url = cfg["url"]
    include = re.compile(cfg["include"], re.I) if cfg.get("include") else None
    hours = float(cfg.get("default_hours", 2))
    links = event_links(get_html(url), url, cfg["link_pattern"])[: int(cfg.get("max_links", 30))]
    events = []
    for link in links:
        polite_pause(0.5)
        try:
            soup = BeautifulSoup(get_html(link), "html.parser")
        except Exception as exc:
            log.warning("%s: event page %s failed: %s", url, link, exc)
            continue
        for ev in jsonld_events(soup, tz, hours):
            if include and not include.search(" ".join([ev["name"], ev["description"], ev["organizer"]])):
                continue
            page = ev["url"] or link
            events.append(Event(
                title=ev["name"] or "Event",
                start=ev["start"],
                end=ev["end"],
                location=ev["location"],
                url=page,
                description=(ev["description"][:1500] + "\n\n" if ev["description"] else "") + page,
            ))
    return events
