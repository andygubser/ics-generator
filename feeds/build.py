#!/usr/bin/env python3
"""Build subscribable ICS feeds from feeds/config.yaml into docs/.

Usage:  python -m feeds.build [--config feeds/config.yaml] [--out docs]

Behaviour per feed:
- Fresh events from all sources replace upcoming events.
- Past events from the previous feed file are kept (pages drop them).
- If a source fails or returns nothing, its previously published upcoming
  events are kept and the run exits non-zero (GitHub then emails you).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from icalendar import Calendar
from icalendar import Event as IcsEvent
from icalendar import vDuration

from feeds.sources import REGISTRY, Event

log = logging.getLogger("feeds")


def to_vevent(ev: Event) -> IcsEvent:
    v = IcsEvent()
    v.add("uid", ev.uid)
    v.add("summary", ev.title)
    v.add("dtstart", ev.start)
    v.add("dtend", ev.end)
    v.add("dtstamp", datetime.now(timezone.utc))
    if ev.location:
        v.add("location", ev.location)
    if ev.url:
        v.add("url", ev.url)
    if ev.description:
        v.add("description", ev.description)
    return v


def load_existing(path: Path) -> list[IcsEvent]:
    if not path.exists():
        return []
    cal = Calendar.from_ical(path.read_bytes())
    return [c for c in cal.walk("VEVENT")]


def vevent_start(v: IcsEvent) -> datetime:
    dt = v.decoded("dtstart")
    if not isinstance(dt, datetime):
        dt = datetime.combine(dt, datetime.min.time())
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def write_calendar(path: Path, name: str, description: str, vevents: list[IcsEvent], tz: str) -> None:
    cal = Calendar()
    cal.add("prodid", "-//andygubser//ics-generator//DE")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", name)
    cal.add("x-wr-caldesc", description)
    cal.add("x-wr-timezone", tz)
    cal.add("refresh-interval", vDuration(timedelta(hours=12)), parameters={"VALUE": "DURATION"})
    cal.add("x-published-ttl", "PT12H")
    for v in sorted(vevents, key=vevent_start):
        cal.add_component(v)
    cal.add_missing_timezones()
    path.write_bytes(cal.to_ical())


def build_feed(feed: dict, tz: ZoneInfo, out: Path) -> tuple[list[IcsEvent], bool]:
    path = out / f"{feed['id']}.ics"
    now = datetime.now(timezone.utc)
    existing = load_existing(path)
    ok = True

    fresh: list[Event] = []
    failed_urls: set[str] = set()
    for src in feed["sources"]:
        fetch = REGISTRY[src["type"]]
        try:
            events = fetch(src, tz)
            if not events:
                raise RuntimeError("no events parsed")
            log.info("%s: %d events from %s", feed["id"], len(events), src.get("url"))
            fresh.extend(events)
        except Exception as exc:  # keep old data for this source
            ok = False
            failed_urls.add(src.get("url", ""))
            log.error("%s: source %s failed: %s", feed["id"], src.get("url"), exc)

    fresh_v = {e.uid: to_vevent(e) for e in fresh}
    merged = dict(fresh_v)
    for v in existing:
        uid = str(v.get("uid"))
        if uid in merged:
            continue
        is_past = vevent_start(v) < now
        from_failed_source = str(v.get("url", "")) in failed_urls
        if is_past or from_failed_source:
            merged[uid] = v

    new_uids = set(fresh_v) - {str(v.get("uid")) for v in existing}
    for uid in new_uids:
        v = fresh_v[uid]
        log.info("NEW: %s %s", vevent_start(v).strftime("%Y-%m-%d %H:%M"), v.get("summary"))

    vevents = list(merged.values())
    write_calendar(path, feed["name"], feed.get("description", ""), vevents, str(tz))
    return vevents, ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="feeds/config.yaml")
    ap.add_argument("--out", default="docs")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg.get("timezone", "Europe/Zurich"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    all_ok, everything = True, {}
    for feed in cfg["feeds"]:
        vevents, ok = build_feed(feed, tz, out)
        all_ok &= ok
        for v in vevents:
            everything[str(v.get("uid"))] = v

    write_calendar(out / "all.ics", "Events (alle Feeds)", "Alle Feeds aus ics-generator", list(everything.values()), str(tz))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
