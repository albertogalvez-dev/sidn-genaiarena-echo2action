"""End-to-end smoke test against a running backend.

Pings the main endpoints and reports OK/KO for each one.

Usage:
    python -m app.pipeline.smoke_test
    python -m app.pipeline.smoke_test --host http://localhost:8765
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


log = logging.getLogger(__name__)


DEMO_REVIEW = {
    "text": ("Me cambié a Orange fibra, me prometieron 30€ y la primera factura "
             "vino de 52€. Nadie me lo explicó en la tienda."),
    "brand": "Orange",
    "source": "trustpilot",
    "rating": 1,
    "location": "Almuñécar",
    "title": "Primera factura sorpresa",
}


def _request(method: str, url: str, *, body: Any | None = None,
             timeout: float = 30.0) -> tuple[int, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
            status = resp.status
            try:
                parsed = json.loads(payload) if payload else None
            except json.JSONDecodeError:
                parsed = payload[:500].decode("utf-8", errors="replace")
            return status, parsed
    except urllib.error.HTTPError as e:
        body = e.read()[:1000].decode("utf-8", errors="replace")
        return e.code, body
    except Exception as e:
        return -1, str(e)


def _check(name: str, method: str, url: str, body: Any | None = None) -> bool:
    t0 = time.time()
    status, payload = _request(method, url, body=body)
    elapsed = (time.time() - t0) * 1000
    ok = 200 <= status < 300
    tag = "OK" if ok else "KO"
    summary = ""
    if isinstance(payload, list):
        summary = f"list[{len(payload)}]"
    elif isinstance(payload, dict):
        summary = ", ".join(f"{k}={v!r}" for k, v in list(payload.items())[:3])
    print(f"  [{tag}]  {method:5s} {url}  ({status})  {elapsed:.0f}ms  {summary}")
    if not ok:
        print(f"         body: {str(payload)[:300]}")
    return ok


def run(host: str) -> dict:
    print(f"\nFeedBack2Action smoke test — host={host}\n")
    ok_count = 0
    ko_count = 0
    checks: list[tuple[str, str, str, Any | None]] = [
        ("health",      "GET",   f"{host}/api/health",                              None),
        ("brands",      "GET",   f"{host}/api/brands",                              None),
        ("overview",    "GET",   f"{host}/api/overview?brand=Orange&days=365",      None),
        ("trend",       "GET",   f"{host}/api/trend?brand=Orange&days=90",          None),
        ("clusters",    "GET",   f"{host}/api/clusters?limit=5",                    None),
        ("actions",     "GET",   f"{host}/api/actions?limit=5",                     None),
        ("stores",      "GET",   f"{host}/api/stores/granada",                      None),
        ("feedback",    "GET",   f"{host}/api/feedback?brand=Orange&limit=5",       None),
        ("classify-one","POST",  f"{host}/api/pipeline/classify-one",               DEMO_REVIEW),
    ]
    for name, method, url, body in checks:
        ok = _check(name, method, url, body=body)
        if ok:
            ok_count += 1
        else:
            ko_count += 1

        # Extra sanity for /api/feedback — expect {items, total, limit, offset}
        if name == "feedback" and ok:
            status, payload = _request(method, url)
            items = (payload or {}).get("items") if isinstance(payload, dict) else None
            total = (payload or {}).get("total") if isinstance(payload, dict) else None
            print(f"         feedback.shape: items={type(items).__name__}"
                  f"({len(items) if isinstance(items, list) else 'n/a'})"
                  f"  total={total}")
            if isinstance(items, list) and len(items) == 0:
                print("         WARN: /api/feedback returned 0 items "
                      "(no classified Orange reviews in store yet).")

    # ---- chat memory round-trip ------------------------------------------
    # Gap 2 coverage: create a session via POST /api/ask, then verify that
    # GET /api/sessions/{id}/messages returns the persisted transcript.
    print("\n-- chat memory round-trip --")
    try:
        import uuid as _uuid
        sid = f"smoke-{_uuid.uuid4()}"
        # Turn 1
        status, payload = _request(
            "POST", f"{host}/api/ask",
            body={"session_id": sid, "question": "dame un resumen",
                  "brand_context": "Orange"},
        )
        ok1 = 200 <= status < 300
        print(f"  [{'OK' if ok1 else 'KO'}]  POST /api/ask  ({status})  sid={sid}")
        # Turn 2
        status2, _ = _request(
            "POST", f"{host}/api/ask",
            body={"session_id": sid, "question": "y los top clusters?",
                  "brand_context": "Orange"},
        )
        ok2 = 200 <= status2 < 300
        print(f"  [{'OK' if ok2 else 'KO'}]  POST /api/ask (turn 2)  ({status2})")
        # Transcript
        status3, msgs = _request("GET", f"{host}/api/sessions/{sid}/messages")
        ok3 = 200 <= status3 < 300 and isinstance(msgs, list) and len(msgs) >= 2
        n_msgs = len(msgs) if isinstance(msgs, list) else 0
        print(f"  [{'OK' if ok3 else 'KO'}]  GET /api/sessions/{{sid}}/messages  "
              f"({status3})  msgs={n_msgs}")
        if ok1 and ok2 and ok3:
            ok_count += 1
        else:
            ko_count += 1
    except Exception as e:
        print(f"  [KO]  chat round-trip raised: {e}")
        ko_count += 1

    print(f"\nTotal: {ok_count} OK · {ko_count} KO\n")
    return {"ok": ok_count, "ko": ko_count}


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="http://127.0.0.1:8765",
                    help="Base URL of the running backend")
    args = ap.parse_args()
    summary = run(args.host)
    sys.exit(0 if summary["ko"] == 0 else 1)


if __name__ == "__main__":
    main()
