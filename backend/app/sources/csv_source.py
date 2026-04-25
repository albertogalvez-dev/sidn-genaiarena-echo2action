"""CSV-backed feedback source para el MVP de Granada.

- `GoogleMapsGranadaSource`: reads `granada_store_reviews.csv` scraped by Dani
  (16 columns, UTF-8 with BOM, comma-delimited, spanish dates like "Hace 6 meses").

Nota: la `CSVSource` generalista (Trustpilot / Google Play / App Store) queda
fuera del MVP. Esas fuentes se presentan en el pitch como "escalabilidad".
"""
from __future__ import annotations

import csv
import logging
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from ..models import RawFeedback
from .base import FeedbackSource


log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _to_dt(value: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _to_date(value: str) -> date | None:
    dt = _to_dt(value) if value else None
    return dt.date() if dt else None


def _open_csv(path: Path):
    """Open a CSV transparently handling UTF-8 BOM (one or more)."""
    # Some CSVs shipped by the scraper have DOUBLE BOM (\ufeff\ufeff).
    # `utf-8-sig` only strips one; read as utf-8, then strip any remaining
    # BOMs from the first line manually.
    import io
    data = path.read_text(encoding="utf-8-sig")
    # A second BOM can appear as \ufeff at the start of the remaining text.
    while data.startswith("\ufeff"):
        data = data[1:]
    return io.StringIO(data)


# ---------------------------------------------------------------------------
# GoogleMapsGranadaSource — granada_store_reviews.csv
# ---------------------------------------------------------------------------
# Columns (16, as produced by Dani's scraper):
#   tienda, direccion_tienda, localidad_tienda, provincia_tienda,
#   total_reviews, google_average_rating, estado_extraccion, error_extraccion,
#   author, author_meta, author_has_more_reviews,
#   rating, review_date, review_text, owner_response_text, has_owner_response
# review_date is like "Hace 6 meses", "Hace un año", "Hace 2 semanas", ...
# ---------------------------------------------------------------------------

_RELATIVE_DATE_RE = re.compile(
    r"hace\s+(?P<num>\d+|un|una)\s+"
    r"(?P<unit>dia|día|dias|días|semana|semanas|mes|meses|ano|año|anos|años)",
    re.IGNORECASE,
)


def _parse_relative_date(raw: str, *, now: datetime | None = None) -> datetime | None:
    """Parse Spanish Google Maps relative dates into an approximate datetime."""
    if not raw:
        return None
    now = now or datetime.now(timezone.utc)
    m = _RELATIVE_DATE_RE.search(raw.lower())
    if not m:
        return None
    num_token = m.group("num")
    unit = m.group("unit")
    num = 1 if num_token in {"un", "una"} else int(num_token)

    days = 0
    if unit.startswith("dia") or unit.startswith("día"):
        days = num
    elif unit.startswith("semana"):
        days = 7 * num
    elif unit.startswith("mes"):
        days = 30 * num
    elif unit.startswith("ano") or unit.startswith("año"):
        days = 365 * num
    else:
        return None

    return now - timedelta(days=days)


def _brand_from_store_name(name: str) -> str:
    """Derive the brand from the store name. Default to Neksus for ambiguous."""
    n = (name or "").lower()
    # Order matters: Neksus stores typically are multi-brand resellers.
    if "neksus" in n or "neksos" in n:
        return "Neksus"
    if "orange" in n:
        return "Orange"
    if "jazztel" in n:
        return "Jazztel"
    if "yoigo" in n:
        return "Yoigo"
    if "masmovil" in n or "masmóvil" in n or "más móvil" in n:
        return "MasMovil"
    return "Neksus"


class GoogleMapsGranadaSource(FeedbackSource):
    """Reads the Google Maps physical-store scrape for Granada."""

    name = "google_reviews"

    def __init__(self, path: Path):
        self.path = Path(path)

    def healthcheck(self) -> tuple[bool, str]:
        if self.path.exists() and self.path.stat().st_size > 0:
            return True, f"csv ok ({self.path.name})"
        return False, f"csv missing: {self.path}"

    def fetch(self, brand: str | None = None) -> Iterator[RawFeedback]:
        if not self.path.exists():
            return
        with _open_csv(self.path) as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                tienda = (row.get("tienda") or "").strip()
                if not tienda:
                    continue
                text = (row.get("review_text") or "").strip()
                if not text:
                    continue

                row_brand = _brand_from_store_name(tienda)
                if brand and row_brand.lower() != brand.lower():
                    continue

                try:
                    rating = int(row["rating"]) if row.get("rating") else None
                except ValueError:
                    rating = None

                pub_dt = _parse_relative_date(row.get("review_date", ""))
                if pub_dt is None:
                    pub_dt = datetime.now(timezone.utc)

                has_owner = str(row.get("has_owner_response", "")).lower() in {"true", "1", "yes"}
                author_multi = str(row.get("author_has_more_reviews", "")).lower() in {"true", "1", "yes"}

                sid = f"gm-granada-{i}-{hash(tienda) & 0xFFFFFF:x}"

                yield RawFeedback(
                    source_record_id=sid,
                    brand=row_brand,
                    source=self.name,
                    rating=rating,
                    title="",
                    text=text,
                    language="es",
                    country="ES",
                    location_name=tienda,
                    city=(row.get("localidad_tienda") or "").strip() or None,
                    province=(row.get("provincia_tienda") or "").strip() or "Granada",
                    touchpoint="physical_store",
                    experienced_date=pub_dt.date(),
                    published_date=pub_dt,
                    review_date=pub_dt.date(),
                    has_reply=has_owner,
                    owner_response_text=(row.get("owner_response_text") or "").strip() or None,
                    source_url=None,
                    extra={
                        "direccion_tienda": row.get("direccion_tienda"),
                        "author": row.get("author"),
                        "author_meta": row.get("author_meta"),
                        "author_has_more_reviews": author_multi,
                        "total_reviews_store": row.get("total_reviews"),
                        "google_average_rating_store": row.get("google_average_rating"),
                        "relative_date_raw": row.get("review_date"),
                    },
                )
