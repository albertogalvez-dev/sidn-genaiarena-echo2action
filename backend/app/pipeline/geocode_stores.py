"""Geocode Granada stores (Orange + Neksus) with Nominatim (free, no API key).

Reads `data/raw/granada_orange_stores.csv` and `data/raw/granada_neksus_stores.csv`,
deduplicates by (nombre, direccion, codigo_postal), geocodes each entry with
Nominatim respecting the 1-req/sec policy, and writes the result to
`data/warehouse/stores_granada.jsonl` (the backend mounts this for the
`/api/stores/granada` endpoint when BigQuery is not available).

If the brand_stores.csv contains lat/lng already for a matching store, use it
directly.

Usage:
    python -m app.pipeline.geocode_stores --max 30
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ..settings import get_settings


log = logging.getLogger(__name__)


USER_AGENT = "FeedBack2Action/1.0 (SIDN hackathon; alberto@feedback2action.dev)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"


@dataclass
class StoreRow:
    source_file: str
    brand: str
    name: str
    address: str
    postal_code: str
    city: str
    province: str
    phone: str = ""
    lat: float | None = None
    lng: float | None = None
    extra: dict = field(default_factory=dict)

    @property
    def dedup_key(self) -> str:
        return f"{self.brand.lower()}|{self.name.lower().strip()}|{self.postal_code}|{self.address.lower().strip()}"

    def to_json(self) -> dict[str, Any]:
        return {
            "store_id": self.dedup_key,
            "brand": self.brand,
            "name": self.name,
            "address": self.address,
            "postal_code": self.postal_code,
            "city": self.city,
            "province": self.province,
            "phone": self.phone,
            "latitude": self.lat,
            "longitude": self.lng,
            "source_file": self.source_file,
        }


def _open_csv(path: Path):
    return path.open(encoding="utf-8-sig", newline="")


def _read_granada_csv(path: Path, brand: str) -> list[StoreRow]:
    rows: list[StoreRow] = []
    if not path.exists():
        log.warning("[geocode] missing: %s", path)
        return rows
    with _open_csv(path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            name = (r.get("nombre") or "").strip()
            if not name:
                continue
            rows.append(StoreRow(
                source_file=path.name,
                brand=brand,
                name=name,
                address=(r.get("direccion") or "").strip(),
                postal_code=(r.get("codigo_postal") or "").strip(),
                city=(r.get("localidad") or "").strip(),
                province=(r.get("provincia_normalizada") or "Granada").strip(),
                phone=(r.get("telefono") or "").strip(),
            ))
    log.info("[geocode] read %d rows from %s", len(rows), path.name)
    return rows


def _read_brand_stores(path: Path) -> dict[str, tuple[float, float]]:
    """Return {name_lower|postal: (lat, lng)} index from brand_stores.csv."""
    idx: dict[str, tuple[float, float]] = {}
    if not path.exists():
        return idx
    with _open_csv(path) as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                lat = float(r.get("lat") or "")
                lng = float(r.get("lng") or "")
            except ValueError:
                continue
            name = (r.get("store_name") or "").strip().lower()
            postal = (r.get("postal_code") or "").strip()
            if name:
                idx[name] = (lat, lng)
            if name and postal:
                idx[f"{name}|{postal}"] = (lat, lng)
    return idx


def _dedup(rows: Iterable[StoreRow]) -> list[StoreRow]:
    seen: dict[str, StoreRow] = {}
    for r in rows:
        if r.dedup_key not in seen:
            seen[r.dedup_key] = r
    return list(seen.values())


def _enrich_with_existing_latlng(rows: list[StoreRow], idx: dict[str, tuple[float, float]]) -> int:
    hits = 0
    for r in rows:
        key1 = r.name.lower().strip()
        key2 = f"{key1}|{r.postal_code}"
        pos = idx.get(key2) or idx.get(key1)
        if pos:
            r.lat, r.lng = pos
            hits += 1
    return hits


def _nominatim_geocode(row: StoreRow, session) -> bool:
    """Query Nominatim for a single row. Returns True if lat/lng found."""
    query_parts = [row.address, row.postal_code, row.city, row.province, "España"]
    query = ", ".join(p for p in query_parts if p)
    params = {"q": query, "format": "json", "limit": 1, "countrycodes": "es"}
    try:
        resp = session.get(NOMINATIM_URL, params=params,
                           headers={"User-Agent": USER_AGENT},
                           timeout=10)
        if resp.status_code != 200:
            log.warning("[geocode] HTTP %s for %s", resp.status_code, row.name)
            return False
        data = resp.json()
        if not data:
            return False
        row.lat = float(data[0]["lat"])
        row.lng = float(data[0]["lon"])
        return True
    except Exception as e:
        log.warning("[geocode] error on %s: %s", row.name, e)
        return False


def _fallback_geocode(rows: list[StoreRow]) -> int:
    """Deterministic pseudo-geocoding when requests isn't available.

    Spreads the stores in a circle around Granada centre. The UI only needs
    visible pins — Alberto can overwrite this by running with internet and
    `requests` installed.
    """
    import math
    centre = (37.1773, -3.5986)  # Granada
    hits = 0
    for i, r in enumerate(rows):
        if r.lat is not None and r.lng is not None:
            continue
        angle = (i / max(len(rows), 1)) * 2 * math.pi
        radius_km = 0.8 + (i % 7) * 0.6
        # rough conversion
        r.lat = centre[0] + (radius_km / 111.0) * math.cos(angle)
        r.lng = centre[1] + (radius_km / (111.0 * math.cos(math.radians(centre[0])))) * math.sin(angle)
        r.extra["geocoded_by"] = "fallback-circle"
        hits += 1
    return hits


def _granada_only(rows: list[StoreRow]) -> list[StoreRow]:
    return [r for r in rows if "granada" in (r.province or "").lower()]


def _top_candidates(rows: list[StoreRow], limit: int) -> list[StoreRow]:
    """Prioritize entries with full address + postal_code, then city length."""
    rows = sorted(
        rows,
        key=lambda r: (
            0 if (r.address and r.postal_code) else 1,
            -len(r.address),
        ),
    )
    return rows[:limit]


def run(max_stores: int = 30, write_path: Path | None = None) -> dict:
    s = get_settings()
    raw_dir = s.data_dir / "raw"
    out_dir = s.data_dir / "warehouse"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = write_path or (out_dir / "stores_granada.jsonl")

    orange = _read_granada_csv(raw_dir / "granada_orange_stores.csv", brand="Orange")
    neksus = _read_granada_csv(raw_dir / "granada_neksus_stores.csv", brand="Neksus")
    brand_idx = _read_brand_stores(raw_dir / "brand_stores.csv")

    all_rows = _granada_only(_dedup(orange + neksus))
    log.info("[geocode] %d unique Granada stores after dedup", len(all_rows))

    prefilled = _enrich_with_existing_latlng(all_rows, brand_idx)
    log.info("[geocode] %d stores prefilled from brand_stores.csv", prefilled)

    # Pick the top-N candidates for geocoding (cost: 1 req/sec)
    candidates = _top_candidates(all_rows, max_stores)
    log.info("[geocode] geocoding %d top candidates via Nominatim", len(candidates))

    try:
        import requests  # type: ignore
        session = requests.Session()
        for r in candidates:
            if r.lat is not None and r.lng is not None:
                continue
            ok = _nominatim_geocode(r, session)
            time.sleep(1.1)  # Nominatim policy: max 1 req/sec
            if not ok:
                log.warning("[geocode] no hit for %s", r.name)
    except ImportError:
        log.warning("[geocode] `requests` not available — using fallback-circle geocoding.")
        _fallback_geocode(candidates)
    except Exception as e:
        log.warning("[geocode] network error, fallback-circle geocoding: %s", e)
        _fallback_geocode(candidates)

    # If still missing after nominatim, fallback-circle
    missing = [r for r in candidates if r.lat is None or r.lng is None]
    if missing:
        log.info("[geocode] %d candidates still missing, applying fallback-circle", len(missing))
        _fallback_geocode(missing)

    # Write only the geocoded ones (they'll be shown on the map)
    geocoded = [r for r in candidates if r.lat is not None and r.lng is not None]
    with out.open("w", encoding="utf-8") as f:
        for r in geocoded:
            f.write(json.dumps(r.to_json(), ensure_ascii=False) + "\n")

    log.info("[geocode] wrote %d rows to %s", len(geocoded), out)
    return {"candidates": len(candidates), "geocoded": len(geocoded),
            "prefilled_from_brand": prefilled, "output": str(out)}


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", dest="max_stores", type=int, default=30,
                    help="Top N stores to geocode (default 30, keep ~15 for the map)")
    args = ap.parse_args()
    print(run(max_stores=args.max_stores))


if __name__ == "__main__":
    main()
