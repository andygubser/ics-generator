"""Generic: plain-text event cards in one section of a page, found by their
dd.mm.yyyy date.

Made for the jglp websites (bern.jungegrunliberale.ch, jungegrunliberale.ch),
whose home pages list the next events under an "Events" heading, e.g.

    Regiotreff - jglp Thun
    Cafebar Alte Oele, Freienhofgasse 10, 3600 Thun, Schweiz
    19:00
    immer am letzten Donnerstag im Monat
    Start: 31.12.2026 19:00
    Anmeldung

or just a title and a date ("Skiweekend", "12.02.2027" -> all-day event).

A card is the largest element around a date that holds no other start date,
so the parser does not depend on the site's CSS classes.

Config keys (besides `type: date_cards`):
    url:           page with the event list
    section:       regex (case-insensitive, whole heading text) for the heading
                   above the list (default "(nächste )?events?")
    section_end:   regex for a heading that ends the list (default
                   "kontakt|aktuelles|news"); a heading of the same or a
                   higher level also ends it
    follow_more:   also read the page that a "Mehr" link in the section points
                   to, if it is another page of the same site (default true)
    title_prefix:  text put in front of every title (optional)
    location:      location when a card shows none (optional)
    default_hours: duration when no end time is given (default 2)
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, time
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import PreformattedString  # comments, doctype, CDATA

from .base import Event, get_html, log, make_slot, polite_pause

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
SKIP_TAGS = {"script", "style", "noscript", "template", "svg"}

DATE_RE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
START_RE = re.compile(r"\b(?:start|beginn)\s*:?\s*(\d{1,2}\.\d{1,2}\.\d{4})(?:\s*,?\s*(?:um\s*)?(\d{1,2}[:.]\d{2}))?", re.I)
END_RE = re.compile(r"\b(?:ende|end)\s*:\s*(\d{1,2}\.\d{1,2}\.\d{4})?(?:\s*,?\s*(?:um\s*)?(\d{1,2}[:.]\d{2}))?", re.I)
TIME_RANGE_RE = re.compile(r"\b(\d{1,2}[:.]\d{2})\s*(?:uhr\s*)?[-–—]\s*(\d{1,2}[:.]\d{2})", re.I)
TIME_COLON_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
TIME_UHR_RE = re.compile(r"\b([01]?\d|2[0-3])(?:\.([0-5]\d))?\s*uhr\b", re.I)
ADDRESS_RE = re.compile(r",\s*\d{4}\s+\S")  # "..., 3011 Bern"
PLACE_LABEL_RE = re.compile(r"^\W*(?:ort|wo|location)\s*:\s*(.+)$", re.I)
LABEL_LINE_RE = re.compile(r"^\W*(?:start|beginn|ende|end|datum|zeit|uhrzeit|ort|wo)\s*:?\s*$", re.I)
NOISE_LINE_RE = re.compile(r"^\W*(?:mehr|anmeldung|anmelden|details|weiterlesen|mehr erfahren|zur anmeldung)\W*$", re.I)


# ------------------------------------------------------------------ helpers


def _text_lines(el: Tag) -> list[str]:
    out = []
    for s in el.find_all(string=True):
        if isinstance(s, PreformattedString) or s.find_parent(SKIP_TAGS):
            continue
        t = re.sub(r"\s+", " ", str(s)).strip()
        if t:
            out.append(t)
    return out


def _start_dates(text: str) -> set[str]:
    """Distinct dates in a text, ignoring dates labelled as end ("Ende: ...")."""
    return {m.group(0) for m in DATE_RE.finditer(END_RE.sub(" ", text))}


def _to_date(s: str) -> date | None:
    m = DATE_RE.search(s)
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _to_time(s: str | None) -> time | None:
    if not s:
        return None
    h, m = re.split(r"[:.]", s)
    h, m = int(h), int(m)
    return time(h, m) if h < 24 and m < 60 else None


def _first_time(text: str) -> time | None:
    """First clock time in a text without dates: '19:00', '19.00 Uhr', '19 Uhr'."""
    text = DATE_RE.sub(" ", text)
    hits = [(m.start(), time(int(m.group(1)), int(m.group(2)))) for m in TIME_COLON_RE.finditer(text)]
    hits += [(m.start(), time(int(m.group(1)), int(m.group(2) or 0))) for m in TIME_UHR_RE.finditer(text)]
    return min(hits)[1] if hits else None


def _level(tag: Tag) -> int:
    return int(tag.name[1])


# ------------------------------------------------------------------ section


def _section(soup: BeautifulSoup, section_rx: re.Pattern, end_rx: re.Pattern) -> tuple[Tag | None, list[Tag | NavigableString]]:
    """Start heading and the nodes after it, up to the next heading that ends the section."""
    start = None
    for h in soup.find_all(HEADINGS):
        if section_rx.fullmatch(re.sub(r"\s+", " ", h.get_text(" ", strip=True))):
            start = h
            break
    if start is None:
        return None, []
    nodes: list[Tag | NavigableString] = []
    inside_start = set(id(x) for x in start.descendants)
    for node in start.next_elements:
        if id(node) in inside_start:
            continue
        if isinstance(node, Tag) and node.name in HEADINGS:
            text = node.get_text(" ", strip=True)
            if _level(node) <= _level(start) or end_rx.fullmatch(text):
                break
        nodes.append(node)
    return start, nodes


def _ends_card(el: Tag, start_heading: Tag, end_rx: re.Pattern) -> bool:
    """True if `el` is too big to be a single card."""
    if el is start_heading or start_heading in el.descendants:
        return True
    for h in el.find_all(HEADINGS):
        if _level(h) <= _level(start_heading) or end_rx.fullmatch(h.get_text(" ", strip=True)):
            return True
    text = " ".join(_text_lines(el))
    return len(_start_dates(text)) > 1 or len(START_RE.findall(text)) > 1


def _cards(soup: BeautifulSoup, section_rx: re.Pattern, end_rx: re.Pattern) -> tuple[list[Tag], list[Tag]]:
    start, nodes = _section(soup, section_rx, end_rx)
    if start is None:
        raise RuntimeError(f"no heading matching {section_rx.pattern!r} found")
    cards: list[Tag] = []
    seen: set[int] = set()
    for node in nodes:
        if not isinstance(node, NavigableString) or isinstance(node, PreformattedString):
            continue
        if node.find_parent(SKIP_TAGS):
            continue
        if not DATE_RE.search(str(node)) or not node.parent:
            continue
        el = node.parent
        while el.parent is not None and not _ends_card(el.parent, start, end_rx):
            el = el.parent
        if id(el) not in seen and not any(el in c.descendants for c in cards):
            seen.add(id(el))
            cards.append(el)
    links = [n for n in nodes if isinstance(n, Tag) and n.name == "a" and n.get("href")]
    return cards, links


# ------------------------------------------------------------------ one card


def parse_card(card: Tag, page_url: str, tz: ZoneInfo, cfg: dict) -> Event | None:
    lines = _text_lines(card)
    joined = " ".join(lines)

    m = START_RE.search(joined)
    day = _to_date(m.group(1)) if m else None
    t_start = _to_time(m.group(2)) if m else None
    if day is None:
        dm = DATE_RE.search(END_RE.sub(" ", joined))
        day = _to_date(dm.group(0)) if dm else None
    if day is None:
        return None
    if t_start is None:
        t_start = _first_time(END_RE.sub(" ", joined))

    end_day, t_end = None, None
    em = END_RE.search(joined)
    if em:
        end_day = _to_date(em.group(1)) if em.group(1) else None
        t_end = _to_time(em.group(2))
    if t_end is None:
        rm = TIME_RANGE_RE.search(DATE_RE.sub(" ", joined))
        if rm and _to_time(rm.group(1)) == t_start:
            t_end = _to_time(rm.group(2))
    if end_day is not None and end_day <= day:
        end_day = None

    # Title: a heading in the card, else the first line that is not a date,
    # time, label, address or link text.
    def is_meta(line: str) -> bool:
        bare = DATE_RE.sub("", START_RE.sub("", END_RE.sub("", line)))
        bare = TIME_COLON_RE.sub("", TIME_UHR_RE.sub("", bare)).strip(" -–—,:|")
        return (
            not bare
            or LABEL_LINE_RE.match(line) is not None
            or NOISE_LINE_RE.match(line) is not None
            or ADDRESS_RE.search(line) is not None
            or PLACE_LABEL_RE.match(line) is not None
        )

    title = ""
    for tag in card.find_all(HEADINGS):
        t = re.sub(r"\s+", " ", tag.get_text(" ", strip=True))
        if t and not is_meta(t):
            title = t
            break
    if not title:
        title = next((ln for ln in lines if not is_meta(ln)), "")
    if not title:
        return None

    location = ""
    for ln in lines:
        pm = PLACE_LABEL_RE.match(ln)
        if pm:
            location = pm.group(1).strip()
            break
        if ADDRESS_RE.search(ln):
            location = ln
            break
    location = location or cfg.get("location", "")

    extra = [ln for ln in lines if ln not in (title, location) and not is_meta(ln)]
    for a in card.find_all("a", href=True):
        href = urljoin(page_url, a["href"])
        if href.startswith(("http://", "https://")) and urlsplit(href)._replace(fragment="") != urlsplit(page_url)._replace(fragment=""):
            label = a.get_text(" ", strip=True) or "Link"
            extra.append(f"{label}: {href}")
    description = "\n".join(dict.fromkeys(extra))

    start, end = make_slot(day, t_start, t_end, tz, end_day=end_day, default_hours=float(cfg.get("default_hours", 2)))
    full_title = cfg.get("title_prefix", "") + title
    key = f"{page_url}|{title}|{start.isoformat()}"
    return Event(
        title=full_title,
        start=start,
        end=end,
        location=location,
        url=page_url,
        description=(description + "\n\n" if description else "") + page_url,
        uid=hashlib.sha1(key.encode()).hexdigest()[:16] + "@ics-generator",
    )


# ------------------------------------------------------------------ fetch


def parse_page(html: str, page_url: str, tz: ZoneInfo, cfg: dict) -> tuple[list[Event], list[str]]:
    """Events on one page, plus the "Mehr" links found in its section."""
    soup = BeautifulSoup(html, "html.parser")
    section_rx = re.compile(cfg.get("section", r"(nächste )?events?"), re.I)
    end_rx = re.compile(cfg.get("section_end", r"kontakt|aktuelles|news"), re.I)
    cards, links = _cards(soup, section_rx, end_rx)
    events = [ev for ev in (parse_card(c, page_url, tz, cfg) for c in cards) if ev]
    more = []
    for a in links:
        if re.match(r"\s*(mehr|alle (events|anlässe)|weitere (events|anlässe))\b", a.get_text(" ", strip=True), re.I):
            href = urljoin(page_url, a["href"])
            u, p = urlsplit(href), urlsplit(page_url)
            if u.scheme in ("http", "https") and u.netloc == p.netloc and u.path.rstrip("/") != p.path.rstrip("/"):
                more.append(href.split("#")[0])
    return events, list(dict.fromkeys(more))


def fetch_date_cards(cfg: dict, tz: ZoneInfo) -> list[Event]:
    url = cfg["url"]
    events, more = parse_page(get_html(url), url, tz, cfg)
    if cfg.get("follow_more", True):
        for link in more[:2]:
            polite_pause(0.5)
            try:
                extra, _ = parse_page(get_html(link), link, tz, cfg)
            except Exception as exc:  # e.g. the linked page has no "Events" heading
                log.info("%s: 'Mehr' page %s not used: %s", url, link, exc)
                continue
            known = {(e.title, e.start) for e in events}
            events += [e for e in extra if (e.title, e.start) not in known]
    return events
