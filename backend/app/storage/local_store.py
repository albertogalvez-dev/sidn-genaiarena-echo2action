"""Local JSONL fallback. Runs without GCP credentials.

This lets the frontend hit real endpoints even when the machine has no GCP
setup yet. Concurrency guarantees are process-local only.
"""
from __future__ import annotations

import json
import threading
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..models import (
    ChatMessage,
    ChatSession,
    CoreFeedback,
    InsightCluster,
    RawFeedback,
    RecommendedAction,
)
from .base import Store


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    dt = _parse_dt(value)
    return dt.date() if dt else None


class LocalStore(Store):
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

        self.raw_path      = self.root / "raw_feedback.jsonl"
        self.core_path     = self.root / "core_feedback_master.jsonl"
        self.clusters_path = self.root / "insight_clusters.jsonl"
        self.actions_path  = self.root / "recommended_actions.jsonl"
        self.sessions_path = self.root / "chat_sessions.jsonl"
        self.messages_path = self.root / "chat_messages.jsonl"

    # ---- helpers -----------------------------------------------------------
    def _append(self, path: Path, rows: list[dict]) -> int:
        with self._lock:
            with path.open("a", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
            return len(rows)

    def _read_all(self, path: Path) -> list[dict]:
        if not path.exists():
            return []
        out: list[dict] = []
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return out

    def _rewrite(self, path: Path, rows: list[dict]) -> None:
        with self._lock:
            with path.open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")

    # ---- raw & core --------------------------------------------------------
    def insert_raw_batch(self, run_id: str, items: list[RawFeedback]) -> int:
        payload = [{**i.model_dump(mode="json"), "import_run_id": run_id} for i in items]
        return self._append(self.raw_path, payload)

    def insert_core_batch(self, items: list[CoreFeedback]) -> int:
        return self._append(self.core_path, [i.model_dump(mode="json") for i in items])

    def list_core(self, brand=None, since=None, limit=500) -> list[CoreFeedback]:
        rows = self._read_all(self.core_path)
        out: list[CoreFeedback] = []
        for r in rows:
            if brand and r.get("brand") != brand:
                continue
            if since:
                rd = _parse_date(r.get("review_date")) or _parse_date(r.get("review_timestamp"))
                if rd and rd < since:
                    continue
            try:
                out.append(CoreFeedback.model_validate(r))
            except Exception:
                continue
            if len(out) >= limit:
                break
        return out

    def _resolve_store_id_to_location(self, store_id: str) -> str | None:
        """Resolve a synthetic store_id (from geocode_stores.py) to its
        location_name by looking it up in stores_granada.jsonl.

        Decision: the MVP has no dedicated `stores` table in BQ. store_id is
        built as `brand|name|postal|address` by the geocoder. We best-effort
        load stores_granada.jsonl; if the id does not match any store we
        fall back to treating it as an exact location_name (so callers can
        pass a raw location_name when the UI already knows it).
        """
        path = self.root / "stores_granada.jsonl"
        if path.exists():
            for r in self._read_all(path):
                if r.get("store_id") == store_id:
                    return (r.get("name") or "").strip()
        return None

    def search_feedback(self, brand=None, source=None, sentiment=None, severity=None,
                        store_id=None, q=None, limit=100, offset=0):
        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))

        location_filter: str | None = None
        if store_id:
            resolved = self._resolve_store_id_to_location(store_id)
            # If we cannot map store_id -> location via stores_granada.jsonl,
            # treat the value itself as an exact location_name. Documented
            # contract: UI may pass either a synthetic id or a raw location.
            location_filter = (resolved or store_id).strip().lower()

        ql = q.strip().lower() if q else None

        rows = self._read_all(self.core_path)
        matched: list[dict] = []
        for r in rows:
            if brand and r.get("brand") != brand:
                continue
            if source and r.get("source") != source:
                continue
            if sentiment and r.get("sentiment") != sentiment:
                continue
            if severity and r.get("severity") != severity:
                continue
            if location_filter is not None:
                loc = (r.get("location_name") or "").strip().lower()
                if loc != location_filter:
                    continue
            if ql:
                haystacks = (
                    (r.get("clean_text") or "").lower(),
                    (r.get("review_text") or "").lower(),
                    (r.get("location_name") or "").lower(),
                )
                if not any(ql in h for h in haystacks):
                    continue
            matched.append(r)

        # Stable ordering by review_timestamp desc (fallback review_date)
        def _sort_key(r: dict):
            return (r.get("review_timestamp") or r.get("review_date") or "")
        matched.sort(key=_sort_key, reverse=True)

        total = len(matched)
        page = matched[offset : offset + limit]
        out: list[CoreFeedback] = []
        for r in page:
            try:
                out.append(CoreFeedback.model_validate(r))
            except Exception:
                continue
        return out, total

    # ---- clusters & actions -----------------------------------------------
    def upsert_cluster(self, cluster: InsightCluster) -> None:
        rows = self._read_all(self.clusters_path)
        rows = [r for r in rows if r.get("cluster_id") != cluster.cluster_id]
        rows.append(cluster.model_dump(mode="json"))
        self._rewrite(self.clusters_path, rows)

    def list_clusters(self, brand=None, limit=50) -> list[InsightCluster]:
        rows = self._read_all(self.clusters_path)
        if brand:
            rows = [r for r in rows if r.get("brand") == brand]
        rows.sort(key=lambda r: (float(r.get("impact_score") or 0),
                                 int(r.get("review_count") or 0),
                                 r.get("created_at", "")), reverse=True)
        out: list[InsightCluster] = []
        for r in rows[:limit]:
            try:
                out.append(InsightCluster.model_validate(r))
            except Exception:
                continue
        return out

    def get_cluster(self, cluster_id: str) -> InsightCluster | None:
        for r in self._read_all(self.clusters_path):
            if r.get("cluster_id") == cluster_id:
                try:
                    return InsightCluster.model_validate(r)
                except Exception:
                    return None
        return None

    def upsert_action(self, action: RecommendedAction) -> None:
        rows = self._read_all(self.actions_path)
        rows = [r for r in rows if r.get("action_id") != action.action_id]
        rows.append(action.model_dump(mode="json"))
        self._rewrite(self.actions_path, rows)

    def list_actions(self, brand=None, status=None, cluster_id=None, limit=200):
        rows = self._read_all(self.actions_path)
        if brand:      rows = [r for r in rows if r.get("brand") == brand]
        if status:     rows = [r for r in rows if r.get("status") == status]
        if cluster_id: rows = [r for r in rows if r.get("cluster_id") == cluster_id]
        rows.sort(key=lambda r: (int(r.get("priority_rank") or 9999),
                                 r.get("created_at", "")),
                  reverse=False)
        out: list[RecommendedAction] = []
        for r in rows[:limit]:
            try:
                out.append(RecommendedAction.model_validate(r))
            except Exception:
                continue
        return out

    # ---- assistant memory --------------------------------------------------
    def create_session(self, session: ChatSession) -> None:
        self._append(self.sessions_path, [session.model_dump(mode="json")])

    def get_session(self, session_id: str) -> ChatSession | None:
        rows = self._read_all(self.sessions_path)
        for r in reversed(rows):
            if r.get("session_id") == session_id:
                return ChatSession.model_validate(r)
        return None

    def touch_session(self, session_id: str, summary: str | None = None) -> None:
        rows = self._read_all(self.sessions_path)
        for r in rows:
            if r.get("session_id") == session_id:
                r["last_active_at"] = datetime.now(timezone.utc).isoformat()
                r["message_count"] = int(r.get("message_count", 0)) + 1
                if summary is not None:
                    r["summary"] = summary
        self._rewrite(self.sessions_path, rows)

    def append_message(self, msg: ChatMessage) -> None:
        self._append(self.messages_path, [msg.model_dump(mode="json")])

    def list_messages(self, session_id: str, limit=50) -> list[ChatMessage]:
        rows = [r for r in self._read_all(self.messages_path) if r.get("session_id") == session_id]
        rows.sort(key=lambda r: r.get("created_at", ""))
        rows = rows[-limit:]
        out: list[ChatMessage] = []
        for r in rows:
            try:
                out.append(ChatMessage.model_validate(r))
            except Exception:
                continue
        return out

    # ---- aggregate queries -------------------------------------------------
    def brand_pulse(self, brand=None, days=30):
        since = date.today() - timedelta(days=days)
        rows = self._read_all(self.core_path)
        buckets: dict[tuple[str, str], dict[str, Any]] = defaultdict(
            lambda: {"n": 0, "sum_rating": 0.0, "neg": 0, "pos": 0, "neu": 0}
        )
        for r in rows:
            if brand and r.get("brand") != brand:
                continue
            rd = _parse_date(r.get("review_date")) or _parse_date(r.get("review_timestamp"))
            if not rd or rd < since:
                continue
            key = (r.get("brand"), rd.isoformat())
            b = buckets[key]
            b["n"] += 1
            b["sum_rating"] += float(r.get("rating") or 0)
            sent = r.get("sentiment")
            if sent == "negative":
                b["neg"] += 1
            elif sent == "positive":
                b["pos"] += 1
            else:
                b["neu"] += 1
        out = []
        for (br, day), b in sorted(buckets.items()):
            n = b["n"] or 1
            out.append({
                "brand": br,
                "day": day,
                "n_feedback": b["n"],
                "avg_rating": round(b["sum_rating"] / n, 2),
                "pct_negative": round(b["neg"] / n, 3),
                "pct_positive": round(b["pos"] / n, 3),
                "pct_neutral":  round(b["neu"] / n, 3),
            })
        return out

    def touchpoint_heat(self, brand=None):
        rows = self._read_all(self.core_path)
        buckets: dict[tuple[str, str, str], dict[str, Any]] = defaultdict(
            lambda: {"n": 0, "sum_rating": 0.0, "neg": 0}
        )
        for r in rows:
            if brand and r.get("brand") != brand:
                continue
            key = (r.get("brand"), r.get("touchpoint") or "unknown",
                   r.get("main_topic") or "unknown")
            b = buckets[key]
            b["n"] += 1
            b["sum_rating"] += float(r.get("rating") or 0)
            if r.get("sentiment") == "negative":
                b["neg"] += 1
        out = []
        for (br, tp, tpc), b in buckets.items():
            n = b["n"] or 1
            out.append({
                "brand": br, "touchpoint": tp, "main_topic": tpc,
                "n": b["n"],
                "pct_negative": round(b["neg"] / n, 3),
                "avg_rating": round(b["sum_rating"] / n, 2),
            })
        return out

    def cluster_leaderboard(self, brand=None, limit=10):
        clusters = self._read_all(self.clusters_path)
        actions  = self._read_all(self.actions_path)
        acts_by_c: dict[str, list[dict]] = defaultdict(list)
        for a in actions:
            acts_by_c[a["cluster_id"]].append(a)
        rows = []
        for c in clusters:
            if brand and c.get("brand") != brand:
                continue
            acts = acts_by_c.get(c["cluster_id"], [])
            rows.append({
                "cluster_id": c["cluster_id"],
                "brand": c.get("brand"),
                "cluster_label": c.get("cluster_label"),
                "main_topic": c.get("main_topic"),
                "customer_stage": c.get("customer_stage"),
                "review_count": c.get("review_count"),
                "avg_rating": c.get("avg_rating"),
                "avg_severity_score": c.get("avg_severity_score"),
                "impact_score": c.get("impact_score"),
                "priority_rank": c.get("priority_rank"),
                "n_actions": len(acts),
                "n_active_actions": sum(1 for a in acts if a.get("status") in {"approved", "in_review"}),
            })
        rows.sort(key=lambda r: float(r.get("impact_score") or 0), reverse=True)
        return rows[:limit]
