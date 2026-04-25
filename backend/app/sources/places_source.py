"""Google Places API (New) - reviews for MasOrange physical stores.

STUB until SIDN hands over the API key. Same pattern as GBP: once the key is
set we swap the body of `fetch()` for real HTTP calls; no other file needs to
change.

API reference:
  https://developers.google.com/maps/documentation/places/web-service/place-details

Env vars:
  - PLACES_API_KEY
  - PLACES_PLACE_IDS_JSON   ({"Orange": ["ChIJ..", ...], "Yoigo": [...]})
"""
from __future__ import annotations

import json
import os
from typing import Iterator

from ..models import RawFeedback
from .base import FeedbackSource


class GooglePlacesSource(FeedbackSource):
    name = "GooglePlaces"

    def __init__(self) -> None:
        self.api_key = os.getenv("PLACES_API_KEY", "").strip()
        raw = os.getenv("PLACES_PLACE_IDS_JSON", "").strip()
        self.place_ids: dict[str, list[str]] = json.loads(raw) if raw else {}

    def healthcheck(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "PLACES_API_KEY not set"
        if not self.place_ids:
            return False, "PLACES_PLACE_IDS_JSON not set"
        return True, "configured"

    def fetch(self, brand: str | None = None) -> Iterator[RawFeedback]:
        ok, _ = self.healthcheck()
        if not ok:
            return
        # Real call goes here once key is provisioned.
        yield from ()
