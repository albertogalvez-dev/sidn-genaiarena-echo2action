"""
Physical-store catalogue collector for MasOrange brands.

Builds a master list of every branded physical store in Spain with name,
address, city, province, and lat/lng — ready to join against Google Maps /
Google Reviews later.

Sources (all public, no API keys):
  - Orange: https://www.orange.es/tiendas/{province-slug}  (52 provinces) +
    /tiendas/orange/{city}/{address-slug} detail pages (lat/lng in inline JS).
  - Yoigo : https://www.yoigo.com/tiendas-yoigo/Tiendas.php?clase=tiendas
    &xpro=<PROVINCE>&xciu=<CITY>&buscar=S (returns HTML with embedded lat/lng).
  - Jazztel / MasMovil (MásOrange group): no public store finder distinct
    from Orange, skipped for now (their retail footprint is a subset of
    Orange-branded locations post-merger).

Output:
    data/raw/brand_stores.csv
    data/raw/brand_stores.json

Each row: brand | source | store_name | address | postal_code | city |
province | lat | lng | phone | store_url
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = ROOT / "data" / "raw"

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _get(url: str, referer: str | None = None, timeout: int = 20) -> str:
    headers = {"User-Agent": UA, "Accept": "text/html, */*"}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


# ----------------------------------------------------------------------
# ORANGE
# ----------------------------------------------------------------------

ORANGE_PROVINCES = [
    "coruna-a", "alava", "albacete", "alicante", "almeria", "asturias",
    "avila", "badajoz", "balears-illes", "barcelona", "burgos", "caceres",
    "cadiz", "cantabria", "castellon", "ciudad-real", "cordoba", "cuenca",
    "girona", "granada", "guadalajara", "guipuzcoa", "huelva", "huesca",
    "jaen", "leon", "lleida", "lugo", "madrid", "malaga", "murcia",
    "navarra", "ourense", "palencia", "palmas-las", "pontevedra",
    "rioja-la", "salamanca", "santa-cruz-de-tenerife", "segovia",
    "sevilla", "soria", "tarragona", "teruel", "toledo", "valencia",
    "valladolid", "vizcaya", "zamora", "zaragoza", "ceuta", "melilla",
]


def _orange_parse_province_page(html: str) -> list[dict]:
    """Extract store stubs (url, address) from a /tiendas/<province> page."""
    # URLs and addresses appear in the same DOM order (one block per store).
    # Pair them by index rather than by regex proximity, which is fragile.
    urls = [m.group(1) for m in re.finditer(
        r'href="(/tiendas/orange/[^"]+)"', html)]
    addrs = [urllib.parse.unquote(m.group(1).replace("+", " "))
             for m in re.finditer(r"destination=Orange,\+([^;'\"]+?)'", html)]
    out: list[dict] = []
    seen: set[str] = set()
    for i, url in enumerate(urls):
        if url in seen:
            continue
        seen.add(url)
        addr = addrs[i] if i < len(addrs) else ""
        out.append({"store_url": "https://www.orange.es" + url, "raw_address": addr})
    return out


def _orange_parse_address(raw: str) -> dict:
    """
    Orange destination strings look like:
       'Calle Goya 87, 28001 Madrid'
       'Centro Comercial Tres Aguas. Avenida America, 7, 28922 Alcorcón'
    We split postal code + city from the tail.
    """
    text = raw.strip().rstrip(",").strip()
    m = re.search(r",\s*(\d{5})\s+([^,]+)$", text)
    if m:
        postal = m.group(1)
        city = m.group(2).strip()
        street = text[: m.start()].strip().rstrip(",").strip()
    else:
        postal = ""
        city = ""
        street = text
    return {"street": street, "postal_code": postal, "city": city}


def _orange_store_detail(url: str) -> dict:
    """Fetch detail page and extract lat/lng + phone + store name."""
    try:
        html = _get(url, referer="https://www.orange.es/tiendas", timeout=20)
    except urllib.error.HTTPError:
        return {}
    out: dict = {}
    # Title like: "Tienda Orange Madrid Plaza De La Puerta Del Sol 12 | ..."
    tm = re.search(r"<title[^>]*>([^<|]+?)(?:\s*\|[^<]*)?</title>", html)
    if tm:
        out["store_name"] = tm.group(1).strip()
    m = re.search(
        r'(?:lat|latitude)["\':\s=]+(-?\d+\.\d+)[^0-9]+(?:lng|lon|longitude)["\':\s=]+(-?\d+\.\d+)',
        html, re.I)
    if m:
        out["lat"] = float(m.group(1))
        out["lng"] = float(m.group(2))
    ph = re.search(r"tel:(\+?\d[\d\s\-]{6,})", html)
    if ph:
        out["phone"] = re.sub(r"[\s\-]+", "", ph.group(1))
    return out


def collect_orange() -> list[dict]:
    rows: list[dict] = []
    for slug in ORANGE_PROVINCES:
        url = f"https://www.orange.es/tiendas/{slug}"
        try:
            html = _get(url, timeout=25)
        except Exception as e:
            print(f"  Orange province {slug:25} ERROR {type(e).__name__}: {e}", flush=True)
            continue
        stubs = _orange_parse_province_page(html)
        print(f"  Orange {slug:25} {len(stubs):>3} stores", flush=True)
        for stub in stubs:
            parsed = _orange_parse_address(stub["raw_address"])
            row = {
                "brand": "Orange",
                "source": "orange.es/tiendas",
                "store_url": stub["store_url"],
                "store_name": "",
                "street": parsed["street"],
                "postal_code": parsed["postal_code"],
                "city": parsed["city"],
                "province": slug,
                "lat": None,
                "lng": None,
                "phone": "",
            }
            rows.append(row)
        time.sleep(0.4)
    # Enrich with lat/lng from detail pages in parallel (16 threads).
    from concurrent.futures import ThreadPoolExecutor, as_completed
    print(f"  Enriching {len(rows)} Orange stores with lat/lng (parallel)...", flush=True)
    done = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(_orange_store_detail, r["store_url"]): r for r in rows}
        for fut in as_completed(futs):
            r = futs[fut]
            try:
                det = fut.result()
                r.update({k: v for k, v in det.items() if v})
            except Exception:
                pass
            done += 1
            if done % 100 == 0:
                print(f"    {done}/{len(rows)} enriched", flush=True)
    return rows


# ----------------------------------------------------------------------
# YOIGO
# ----------------------------------------------------------------------

# Yoigo uses its own set of province names in uppercase. Pulled from
# https://www.yoigo.com/tiendas-yoigo/Tiendas.php?clase=&... listing.
YOIGO_PROVINCES = [
    "ALAVA", "ALBACETE", "ALICANTE", "ALMERIA", "ASTURIAS", "AVILA",
    "BADAJOZ", "BALEARES", "BARCELONA", "BIZKAIA", "BURGOS", "CACERES",
    "CADIZ", "CANTABRIA", "CASTELLON", "CIUDAD REAL", "CORDOBA", "CORUÑA",
    "CUENCA", "GIRONA", "GRANADA", "GUADALAJARA", "GUIPUZCOA", "HUELVA",
    "HUESCA", "JAEN", "LEON", "LLEIDA", "LUGO", "MADRID", "MALAGA",
    "MELILLA", "MURCIA", "NAVARRA", "OURENSE", "PALENCIA", "PALMAS",
    "PONTEVEDRA", "RIOJA", "SALAMANCA", "SEGOVIA", "SEVILLA", "TARRAGONA",
    "TENERIFE", "TERUEL", "TOLEDO", "VALENCIA", "VALLADOLID", "ZAMORA",
    "ZARAGOZA",
]


def _yoigo_parse(body: str, province: str, city: str) -> list[dict]:
    """Pull stores from Yoigo Tiendas.php response (resulmov textarea)."""
    m_ta = re.search(
        r"<textarea id=['\"]?resulmov['\"]?>(.*?)</textarea>", body, re.S)
    if not m_ta:
        return []
    content = m_ta.group(1)
    # Coordinates are embedded in Google Maps links (ll=LAT,LNG) — one per block.
    coords = re.findall(r"ll=(-?\d{1,2}\.\d{4,10}),(-?\d{1,2}\.\d{4,10})", content)
    blocks = re.findall(
        r'<div id="resuldirecciones\d+"[^>]*>(.*?)(?=<div id="resuldirecciones\d+"|$)',
        content, re.S)
    stores: list[dict] = []
    for i, blk in enumerate(blocks):
        # Address lives in the first tnd_busc_result_txt div.
        ta = re.search(
            r'<div class="tnd_busc_result_til">Dirección</div>\s*'
            r'<div class="tnd_busc_result_txt">(.*?)</div>',
            blk, re.S)
        addr_raw = ta.group(1) if ta else ""
        # Chain alt like "Tienda Neksus" or "Centro Comercial" as a hint.
        alt = re.search(r'alt="([^"]+)"', addr_raw)
        alt_text = alt.group(1).strip() if alt else ""
        cc = re.search(r"Centro Comercial\s*:?\s*([^<.]+)", addr_raw, re.I)
        center_name = cc.group(1).strip() if cc else ""
        # Plain address text.
        addr_text = re.sub(r"<[^>]+>", " ", addr_raw)
        addr_text = re.sub(r"\s+", " ", addr_text).strip()
        # Try to split "Calle X. CITY<br/>CP PROVINCIA"
        m2 = re.search(r"(.+?)\.\s*([A-ZÁÉÍÓÚÑ][^.\d]+?)\s+(\d{5})\s+([A-ZÁÉÍÓÚÑ][^.]+?)\s*$",
                       addr_text)
        if m2:
            street = m2.group(1).strip()
            city_parsed = m2.group(2).strip().title()
            postal = m2.group(3)
        else:
            street = addr_text
            city_parsed = city.title()
            pc = re.search(r"(\d{5})", addr_text)
            postal = pc.group(1) if pc else ""
        # Phone (take first tel:)
        ph = re.search(r'href="tel:([+\d]{6,})"', blk)
        phone = ph.group(1) if ph else ""
        # Coordinates by index.
        lat = lng = None
        if i < len(coords):
            lat = float(coords[i][0])
            lng = float(coords[i][1])
        # Store name
        name_bits = [b for b in (alt_text, center_name) if b]
        store_name = ", ".join(name_bits) if name_bits else f"Yoigo {city_parsed}"
        stores.append({
            "brand": "Yoigo",
            "source": "yoigo.com/tiendas-yoigo",
            "store_url": (f"https://www.yoigo.com/tiendas-yoigo/"
                          f"?provincia={urllib.parse.quote(province)}"
                          f"&ciudad={urllib.parse.quote(city)}"),
            "store_name": store_name,
            "street": street,
            "postal_code": postal,
            "city": city_parsed,
            "province": province.title(),
            "lat": lat,
            "lng": lng,
            "phone": phone,
        })
    return stores


def _yoigo_cities_for_province(province: str) -> list[str]:
    """Ask Tiendas.php what cities exist in this province."""
    url = ("https://www.yoigo.com/tiendas-yoigo/Tiendas.php?"
           f"clase=tiendas&xpro={urllib.parse.quote(province)}&xciu=&buscar=")
    try:
        body = _get(url, referer="https://www.yoigo.com/tiendas-yoigo", timeout=20)
    except Exception as e:
        print(f"    Yoigo cities {province}: {e}", flush=True)
        return []
    m = re.search(r"<textarea id=['\"]?combociu['\"]?>(.*?)</textarea>", body, re.S)
    if not m:
        return []
    return re.findall(r'value="([^"]+)"', m.group(1))[1:]  # drop first "Ciudad" placeholder


def collect_yoigo() -> list[dict]:
    rows: list[dict] = []
    for province in YOIGO_PROVINCES:
        cities = _yoigo_cities_for_province(province)
        print(f"  Yoigo {province:15} {len(cities):>3} cities", flush=True)
        for city in cities:
            url = ("https://www.yoigo.com/tiendas-yoigo/Tiendas.php?"
                   "clase=tiendas"
                   f"&xpro={urllib.parse.quote(province)}"
                   f"&xciu={urllib.parse.quote(city)}&buscar=S")
            try:
                body = _get(url, referer="https://www.yoigo.com/tiendas-yoigo", timeout=20)
            except Exception as e:
                print(f"    Yoigo {province}/{city}: {e}", flush=True)
                continue
            rows.extend(_yoigo_parse(body, province, city))
            time.sleep(0.2)
        time.sleep(0.3)
    return rows


# ----------------------------------------------------------------------
# WRITERS
# ----------------------------------------------------------------------

COLS = [
    "brand", "source", "store_url", "store_name", "street", "postal_code",
    "city", "province", "lat", "lng", "phone",
]


def write(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = DATA_DIR / "brand_stores.csv"
    json_path = DATA_DIR / "brand_stores.json"
    with csv_path.open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            r["street"] = (r.get("street") or "").replace("\n", " ").replace("\r", " ")
            r["store_name"] = (r.get("store_name") or "").replace("\n", " ").replace("\r", " ")
            w.writerow(r)
    json_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(rows)} stores → {csv_path}", flush=True)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brand", choices=["orange", "yoigo", "all"], default="all")
    args = parser.parse_args(argv)

    rows: list[dict] = []
    if args.brand in ("orange", "all"):
        print("=== Orange ===", flush=True)
        rows.extend(collect_orange())
    if args.brand in ("yoigo", "all"):
        print("=== Yoigo ===", flush=True)
        rows.extend(collect_yoigo())
    write(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
