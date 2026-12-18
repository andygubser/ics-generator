#!/usr/bin/env python3
"""Build subscribable ICS feeds from feeds/config.yaml into docs/.

Usage:  python -m feeds.build [--config feeds/config.yaml] [--out docs]

Behaviour per feed:
- Fresh events from all sources replace upcoming events.
- Past events from the previous feed file are kept (pages drop them).
- If a source fails (or returns nothing without `allow_empty: true`), its
  previously published events are kept and the run exits non-zero
  (GitHub then emails you).
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from icalendar import Calendar
from icalendar import Event as IcsEvent
from icalendar import vDuration

from feeds.sources import REGISTRY, Event

log = logging.getLogger("feeds")

SOURCE_PROP = "x-icsgen-source"


def source_key(src: dict) -> str:
    return src.get("id") or f"{src['type']}|{src.get('url') or src.get('site') or ''}"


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
    if ev.source:
        v.add(SOURCE_PROP, ev.source)
    return v


def load_existing(path: Path) -> list[IcsEvent]:
    if not path.exists():
        return []
    cal = Calendar.from_ical(path.read_bytes())
    return [c for c in cal.walk("VEVENT")]


def as_utc_datetime(dt: datetime | date, tz: ZoneInfo | None = None) -> datetime:
    if not isinstance(dt, datetime):
        dt = datetime.combine(dt, datetime.min.time(), tzinfo=tz or timezone.utc)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def vevent_start(v: IcsEvent) -> datetime:
    return as_utc_datetime(v.decoded("dtstart"))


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


def build_feed(feed: dict, tz: ZoneInfo, out: Path, keep_past_days: int) -> tuple[list[IcsEvent], bool]:
    path = out / f"{feed['id']}.ics"
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=int(feed.get("keep_past_days", keep_past_days)))
    existing = load_existing(path)
    ok = True

    fresh: list[Event] = []
    failed_keys: set[str] = set()
    failed_urls: set[str] = set()
    for src in feed["sources"]:
        key = source_key(src)
        fetch = REGISTRY[src["type"]]
        try:
            events = fetch(src, tz)
            if not events and not src.get("allow_empty"):
                raise RuntimeError("no events parsed")
            log.info("%s: %d events from %s", feed["id"], len(events), key)
            for e in events:
                e.source = key
            fresh.extend(events)
        except Exception as exc:  # keep old data for this source
            ok = False
            failed_keys.add(key)
            failed_urls.add(src.get("url", ""))
            log.error("%s: source %s failed: %s", feed["id"], key, exc)

    # Pages and APIs also return older events; only keep recent ones.
    fresh = [e for e in fresh if as_utc_datetime(e.start, tz) >= cutoff]

    fresh_uids = {e.uid for e in fresh}
    retained = []
    for v in existing:
        if str(v.get("uid")) in fresh_uids:
            continue
        is_past = vevent_start(v) < now
        from_failed_source = (
            str(v.get(SOURCE_PROP, "")) in failed_keys
            or (not v.get(SOURCE_PROP) and str(v.get("url", "")) in failed_urls)
        )
        if is_past or from_failed_source:
            retained.append(v)

    if feed.get("dedupe_by_start"):  # same event listed by two sources: first source wins
        seen = {vevent_start(v) for v in retained if str(v.get(SOURCE_PROP, "")) in failed_keys}
        unique = []
        for e in fresh:
            k = as_utc_datetime(e.start, tz)
            if k not in seen:
                seen.add(k)
                unique.append(e)
        fresh = unique

    fresh_v = {e.uid: to_vevent(e) for e in fresh}
    merged = dict(fresh_v)
    for v in retained:
        merged.setdefault(str(v.get("uid")), v)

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
    ap.add_argument("--only", nargs="*", help="build only these feed ids (all.ics is then not rewritten)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    tz = ZoneInfo(cfg.get("timezone", "Europe/Zurich"))
    keep_past_days = int(cfg.get("keep_past_days", 30))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    all_ok, everything = True, {}
    for feed in cfg["feeds"]:
        if args.only and feed["id"] not in args.only:
            continue
        vevents, ok = build_feed(feed, tz, out, keep_past_days)
        all_ok &= ok
        for v in vevents:
            everything[str(v.get("uid"))] = v

    if not args.only:
        write_calendar(out / "all.ics", "Events (alle Feeds)", "Alle Feeds aus ics-generator", list(everything.values()), str(tz))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
