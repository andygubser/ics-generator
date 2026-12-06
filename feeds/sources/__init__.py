"""Source registry: maps a config `type` to a fetch function.

Every fetch function has the signature
    fetch(cfg: dict, tz: zoneinfo.ZoneInfo) -> list[Event]
and raises on network/parse failure (the builder then keeps the old feed).
"""

from .base import Event
from . import fatamorgana

REGISTRY = {
    "fatamorgana_event": fatamorgana.fetch_event_page,
}

__all__ = ["Event", "REGISTRY"]
