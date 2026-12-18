"""Source registry: maps a config `type` to a fetch function.

Every fetch function has the signature
    fetch(cfg: dict, tz: zoneinfo.ZoneInfo) -> list[Event]
and raises on network/parse failure (the builder then keeps the old feed).
"""

from .base import Event
from . import eventin, fatamorgana, glplab, jsonld_links

REGISTRY = {
    "fatamorgana_event": fatamorgana.fetch_event_page,
    "eventin": eventin.fetch_eventin,
    "glplab": glplab.fetch_glplab,
    "jsonld_links": jsonld_links.fetch_jsonld_links,
}

__all__ = ["Event", "REGISTRY"]
