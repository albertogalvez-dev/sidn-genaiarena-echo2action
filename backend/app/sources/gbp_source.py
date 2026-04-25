"""Google Business Profile reviews source.

STUB until SIDN hands over API credentials. The class is already shaped so
the ingestor can use it the moment the key lands: no changes needed outside
this file.

API reference:
  https://developers.google.com/my-business/reference/rest/v4/accounts.locations.reviews/list

Env vars expected once enabled:
  - GBP_ACCESS_TOKEN       (OAuth2 token with business.manage scope)
  - GBP_LOCATION_IDS_JSON  ({"Orange": "accounts/X/locations/Y", ...})
"""
from __future__ import annotations

import json
import os
from typing import Iterator

from ..models import RawFeedback
from .base import FeedbackSource


class GoogleBusinessProfileSource(FeedbackSource):
    name = "GoogleBusinessProfile"

    def __init__(self) -> None:
        self.access_token = os.getenv("GBP_ACCESS_TOKEN", "").strip()
        raw = os.getenv("GBP_LOCATION_IDS_JSON", "").strip()
        self.location_ids: dict[str, str] = json.loads(raw) if raw else {}

    def healthcheck(self) -> tuple[bool, str]:
        if not self.access_token:
            return False, "GBP_ACCESS_TOKEN not set"
        if not self.location_ids:
            return False, "GBP_LOCATION_IDS_JSON not set"
        return True, "configured"

    def fetch(self, brand: str | None = None) -> Iterator[RawFeedback]:
        ok, msg = self.healthcheck()
        if not ok:
            # Fail closed and silent: ingestor will mark run as partial.
            return
        # Real implementation goes here once we have the token.
        # Keeping the stub empty on purpose: we NEVER invent reviews.
        yield from ()
