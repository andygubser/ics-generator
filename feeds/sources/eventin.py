"""WordPress sites using the Eventin plugin (post type `etn`), e.g. the GLP sites
glp.swiss and be.glp.swiss.

Discovery: the public WordPress REST API (/wp-json/wp/v2/etn), optionally
filtered by Eventin category slugs and by title.
Details: each event page's ".etn-event-meta-info" box, which reads e.g.
    Datum : 19. Januar 2027 | Zeit : 19:00 - 21:00 (Europe/Zurich) | Ort : Kongresszentrum Kreuz, Bern

Config keys (besides `type: eventin`):
    site:               https://be.glp.swiss
    categories:         [kanton-bern, ...]    only events in any of these (optional)
    exclude_categories: [vorstandssitzung]    (optional)
    title_include:      "jglp"                regex, case-insensitive (optional)
    title_exclude:      "test"                regex, case-insensitive (optional)
    max_age_days:       730                   ignore posts not edited for longer (posts
                                              are often reused for a new date, so the
                                              publish date says little)
    max_span_days:      7                     longer date ranges are recurring-series
                                              parents (their dates are separate posts)
"""

from __future__ import annotations

import html as htmllib
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .base import Event, get_html, get_json, log, make_slot, parse_date, parse_times, polite_pause

LABELS_DATE = {"datum", "date", "data"}
LABELS_TIME = {"zeit", "time", "heure", "ora", "uhrzeit"}
LABELS_PLACE = {"ort", "location", "venue", "lieu", "luogo"}


def _paged(url: str, params: dict) -> list[dict]:
    out, page = [], 1
    while True:
        data, headers = get_json(url, {**params, "page": page})
        out.extend(data)
        total_pages = int(headers.get("X-WP-TotalPages") or headers.get("x-wp-totalpages") or 1)
        if page >= total_pages or not data:
            return out
        page += 1


def _category_ids(api: str, slugs: list[str] | None) -> list[int]:
    if not slugs:
        return []
    cats = _paged(f"{api}/etn_category", {"per_page": 100, "_fields": "id,slug"})
    by_slug = {c["slug"]: c["id"] for c in cats}
    missing = [s for s in slugs if s not in by_slug]
    if missing:
        raise RuntimeError(f"unknown Eventin categories {missing} (known: {sorted(by_slug)})")
    return [by_slug[s] for s in slugs]


def parse_meta(html: str) -> dict | None:
    """Return {'date': str, 'time': str, 'location': str, 'description': str} or None."""
    soup = BeautifulSoup(html, "html.parser")
    box = soup.select_one(".etn-event-meta-info")
    if not box:
        return None
    info = {"date": "", "time": "", "location": ""}
    for li in box.find_all("li"):
        spans = li.find_all("span")
        if not spans:
            continue
        label = spans[0].get_text(" ", strip=True).rstrip(":").strip().lower()
        for sp in spans:  # label + "(Europe/Zurich)" timezone hint
            sp.decompose()
        value = re.sub(r"\s+", " ", li.get_text(" ", strip=True)).strip()
        if label in LABELS_DATE:
            info["date"] = value
        elif label in LABELS_TIME:
            info["time"] = value
        elif label in LABELS_PLACE:
            info["location"] = value
    if not info["date"]:
        return None
    desc = soup.select_one('meta[property="og:description"], meta[name="description"]')
    info["description"] = htmllib.unescape(desc.get("content", "")).strip() if desc else ""
    return info


def build_event(title: str, link: str, info: dict, tz: ZoneInfo, max_span_days: int = 7) -> Event | None:
    parts = re.split(r"\s+[-–—]\s+|\s+bis\s+", info["date"])
    start_day = parse_date(parts[0])
    end_day = parse_date(parts[1]) if len(parts) > 1 else None
    if start_day is None:
        return None
    if end_day and (end_day - start_day).days > max_span_days:
        return None  # parent of a recurring series
    if end_day == start_day:
        end_day = None
    t_start, t_end = parse_times(info.get("time", ""))
    start, end = make_slot(start_day, t_start, t_end, tz, end_day=end_day)
    desc = info.get("description", "")
    return Event(
        title=title,
        start=start,
        end=end,
        location=info.get("location", ""),
        url=link,
        description=(desc + "\n\n" if desc else "") + link,
    )


def fetch_eventin(cfg: dict, tz: ZoneInfo) -> list[Event]:
    site = cfg["site"].rstrip("/")
    api = f"{site}/wp-json/wp/v2"
    include = re.compile(cfg["title_include"], re.I) if cfg.get("title_include") else None
    exclude = re.compile(cfg["title_exclude"], re.I) if cfg.get("title_exclude") else None
    max_age = int(cfg.get("max_age_days", 730))
    max_span = int(cfg.get("max_span_days", 7))

    params = {
        "per_page": 100,
        "_fields": "id,link,title",
        "modified_after": (datetime.now(timezone.utc) - timedelta(days=max_age)).strftime("%Y-%m-%dT%H:%M:%S"),
    }
    cats = _category_ids(api, cfg.get("categories"))
    excl = _category_ids(api, cfg.get("exclude_categories"))
    if cats:
        params["etn_category"] = ",".join(map(str, cats))
    if excl:
        params["etn_category_exclude"] = ",".join(map(str, excl))

    posts = _paged(f"{api}/etn", params)
    events, no_meta = [], []
    for post in posts:
        title = htmllib.unescape(post["title"]["rendered"]).strip()
        if include and not include.search(title):
            continue
        if exclude and exclude.search(title):
            continue
        polite_pause(0.3)
        info = parse_meta(get_html(post["link"]))
        if info is None:
            no_meta.append(post["link"])
            continue
        ev = build_event(title, post["link"], info, tz, max_span)
        if ev:
            events.append(ev)
    if no_meta:
        log.warning("%s: %d event page(s) show no date, skipped: %s", site, len(no_meta), ", ".join(no_meta[:5]))
    return events
