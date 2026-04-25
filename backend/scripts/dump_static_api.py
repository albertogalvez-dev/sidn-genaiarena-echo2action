"""Dump all frontend-consumed endpoints to static JSON files.

Se asume que el backend esta corriendo en http://127.0.0.1:8765 y que el
pipeline ha terminado (ingest + classify + cluster + actions) con datos
reales de Granada en data/warehouse/.

Output: frontend/public/static-api/*.json (para modo mockup offline).

Uso:
    python -m scripts.dump_static_api
    # o con host custom:
    python -m scripts.dump_static_api --host http://127.0.0.1:8765

Lo que genera:
  static-api/health.json
  static-api/brands.json
  static-api/overview.json
  static-api/trend.json
  static-api/stores-granada.json
  static-api/stores-risk.json
  static-api/clusters.json
  static-api/actions.json
  static-api/feedback.json
  static-api/heatmap-touchpoints.json
  static-api/leaderboard.json
  static-api/stores/<id>.json        (uno por tienda)
  static-api/clusters/<id>.json      (uno por cluster)
  static-api/clusters/<id>-feedback.json
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import urllib.request
import urllib.parse
import urllib.error


log = logging.getLogger("dump_static_api")

DEFAULT_HOST = "http://127.0.0.1:8765"

# Resuelve la raiz del repo: scripts/ -> backend/ -> main/ -> frontend/public/static-api
REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_ROOT = REPO_ROOT / "frontend" / "public" / "static-api"


def _get(host: str, path: str, params: dict[str, Any] | None = None, timeout: float = 30.0) -> Any:
    url = f"{host}{path}"
    if params:
        qs = {k: v for k, v in params.items() if v is not None}
        if qs:
            url = f"{url}?{urllib.parse.urlencode(qs)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        log.warning("HTTP %s on %s: %s", e.code, url, e.reason)
        return None
    except urllib.error.URLError as e:
        log.error("URLError on %s: %s", url, e.reason)
        raise SystemExit(
            f"\nERROR: no se puede conectar a {host}.\n"
            f"Asegurate de que el backend esta corriendo:\n"
            f"  python -m uvicorn app.main:app --reload --port 8765\n"
        )


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# Caracteres no válidos en nombres de archivo en Windows.
_UNSAFE_FS_CHARS = str.maketrans({c: "_" for c in r'\/:*?"<>|'})


def _safe_fs(name: str) -> str:
    """Saneo idéntico al usado en el frontend (api.ts `safeFsId`)."""
    return name.translate(_UNSAFE_FS_CHARS)


def run(host: str) -> dict[str, int]:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    counts = {"files": 0, "bytes": 0}

    # --- Endpoints sin parametros (o con defaults globales) ----------------
    single_endpoints = [
        ("health.json",               "/api/health",             None),
        ("brands.json",                "/api/brands",             None),
        ("overview.json",              "/api/overview",           {"days": 365}),
        ("trend.json",                 "/api/trend",              {"days": 365}),
        ("stores-granada.json",        "/api/stores/granada",     None),
        ("stores-risk.json",           "/api/stores/risk",        {"limit": 5}),
        ("clusters.json",              "/api/clusters",           {"limit": 20}),
        ("actions.json",               "/api/actions",            {"limit": 100}),
        ("feedback.json",              "/api/feedback",           {"limit": 200, "offset": 0}),
        ("heatmap-touchpoints.json",   "/api/heatmap/touchpoints",None),
        ("leaderboard.json",           "/api/leaderboard",        None),
    ]

    for filename, path, params in single_endpoints:
        log.info("GET %s", path)
        data = _get(host, path, params)
        if data is None:
            log.warning("  skipped %s (no data)", path)
            continue
        out = OUTPUT_ROOT / filename
        _write(out, data)
        counts["files"] += 1
        counts["bytes"] += out.stat().st_size
        log.info("  wrote %s (%d bytes)", out.relative_to(REPO_ROOT), out.stat().st_size)

    # --- Por tienda --------------------------------------------------------
    # store_id puede contener caracteres no válidos en nombres de archivo
    # Windows (\ / : * ? " < > |). Reemplazamos esos por "_" con `_safe_fs`;
    # el frontend aplica el MISMO saneo en `toStaticPath()` (api.ts) para que
    # el mapeo URL -> archivo sea 1:1.
    stores = _get(host, "/api/stores/granada")
    stores_dir = OUTPUT_ROOT / "stores"
    stores_dir.mkdir(parents=True, exist_ok=True)
    if isinstance(stores, list):
        for st in stores:
            sid = st.get("store_id") or st.get("id")
            if not sid:
                continue
            safe_sid = _safe_fs(sid)
            log.info("GET /api/stores/%s", sid)
            detail = _get(host, f"/api/stores/{urllib.parse.quote(sid, safe='')}")
            if detail is None:
                continue
            out = stores_dir / f"{safe_sid}.json"
            _write(out, detail)
            counts["files"] += 1
            counts["bytes"] += out.stat().st_size

    # --- Por cluster -------------------------------------------------------
    clusters = _get(host, "/api/clusters", {"limit": 100})
    clusters_dir = OUTPUT_ROOT / "clusters"
    clusters_dir.mkdir(parents=True, exist_ok=True)
    if isinstance(clusters, list):
        for cl in clusters:
            cid = cl.get("cluster_id") or cl.get("id")
            if not cid:
                continue
            safe_cid = _safe_fs(cid)
            log.info("GET /api/clusters/%s", cid)
            detail = _get(host, f"/api/clusters/{urllib.parse.quote(cid, safe='')}")
            if detail is not None:
                out = clusters_dir / f"{safe_cid}.json"
                _write(out, detail)
                counts["files"] += 1
                counts["bytes"] += out.stat().st_size

            feedback = _get(host, f"/api/clusters/{urllib.parse.quote(cid, safe='')}/feedback", {"limit": 10})
            if feedback is not None:
                out = clusters_dir / f"{safe_cid}-feedback.json"
                _write(out, feedback)
                counts["files"] += 1
                counts["bytes"] += out.stat().st_size

    return counts


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=DEFAULT_HOST)
    args = ap.parse_args()

    log.info("Dumping backend %s -> %s", args.host, OUTPUT_ROOT)
    stats = run(args.host)
    log.info("Done. Files=%d total_bytes=%d (~%.1f KB)",
             stats["files"], stats["bytes"], stats["bytes"] / 1024)
    log.info("Output root: %s", OUTPUT_ROOT)


if __name__ == "__main__":
    main()
