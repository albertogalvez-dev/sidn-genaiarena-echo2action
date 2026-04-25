"""REST endpoints consumed by the Next.js dashboard."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from ..granada_stores import (
    get_granada_store_detail,
    granada_retail_overview,
    granada_retail_trend,
    is_granada_store_id,
    list_granada_risk_stores,
    list_granada_stores,
    search_granada_retail_feedback,
    search_granada_store_feedback,
)
from ..settings import get_settings
from ..storage import get_store


router = APIRouter(prefix="/api", tags=["dashboard"])

VALID_BRANDS = {"Orange", "Jazztel", "Yoigo", "MasMovil", "Neksus"}
VALID_STATUSES = {"new", "in_review", "approved", "dismissed"}
VALID_SOURCES = {"google_reviews", "google_play", "trustpilot"}
VALID_SENTIMENTS = {"positive", "neutral", "negative", "mixed"}
VALID_SEVERITIES = {"low", "medium", "high", "critical"}
VALID_CHANNELS = {"all", "physical_store", "online"}
VALID_RETAIL_FAMILIES = {"MASLIFE", "Orange"}
ONLINE_SOURCES = {"google_play", "trustpilot"}


def _norm_brand(brand: str | None) -> str | None:
    if not brand or brand.lower() == "all":
        return None
    if brand not in VALID_BRANDS:
        raise HTTPException(400, f"Unknown brand: {brand}. Valid: {sorted(VALID_BRANDS)}")
    return brand


def _norm_channel(channel: str | None) -> str:
    if not channel or channel.lower() == "all":
        return "all"
    if channel not in VALID_CHANNELS:
        raise HTTPException(400, f"invalid channel. valid: {sorted(VALID_CHANNELS)}")
    return channel


def _norm_retail_family(retail_family: str | None = None,
                        store_family: str | None = None) -> str | None:
    value = retail_family or store_family
    if not value or value.lower() == "all":
        return None
    normalized = "MASLIFE" if value.lower() == "maslife" else value
    if normalized not in VALID_RETAIL_FAMILIES:
        raise HTTPException(400, f"invalid retail_family. valid: {sorted(VALID_RETAIL_FAMILIES)}")
    return normalized


def _matches_online_source(item: Any) -> bool:
    return getattr(item, "source", None) in ONLINE_SOURCES


def _core_sort_key(item: Any) -> str:
    ts = getattr(item, "review_timestamp", None)
    if isinstance(ts, datetime):
        return ts.isoformat()
    rd = getattr(item, "review_date", None)
    return rd.isoformat() if hasattr(rd, "isoformat") else str(rd or "")


def _filter_core_items(
    items: list[Any],
    *,
    channel: str = "all",
    source: str | None = None,
    sentiment: str | None = None,
    severity: str | None = None,
    q: str | None = None,
) -> list[Any]:
    q_norm = q.lower().strip() if q else None
    out: list[Any] = []
    for item in items:
        if channel == "online" and not _matches_online_source(item):
            continue
        if source and getattr(item, "source", None) != source:
            continue
        if sentiment and getattr(item, "sentiment", None) != sentiment:
            continue
        if severity and getattr(item, "severity", None) != severity:
            continue
        if q_norm:
            haystacks = [
                str(getattr(item, "clean_text", "") or "").lower(),
                str(getattr(item, "review_text", "") or "").lower(),
                str(getattr(item, "location_name", "") or "").lower(),
            ]
            if not any(q_norm in value for value in haystacks):
                continue
        out.append(item)
    return out


def _overview_from_items(items: list[Any], *, brand: str | None, days: int) -> dict[str, Any]:
    if not items:
        return {
            "brand": brand or "all", "days": days,
            "n_feedback": 0, "avg_rating": None, "pct_negative": None,
            "pct_positive": None, "top_main_topic": None, "top_topic": None,
            "severity_split": {"low": 0, "medium": 0, "high": 0, "critical": 0},
        }
    n = len(items)
    rated = [i.rating for i in items if i.rating is not None]
    sentiments = [i.sentiment for i in items if i.sentiment]
    topics: dict[str, int] = {}
    for i in items:
        topic = i.main_topic
        if topic and topic not in {"good_attention", "good_price"}:
            topics[topic] = topics.get(topic, 0) + 1
    top_topic = max(topics.items(), key=lambda kv: kv[1])[0] if topics else None
    return {
        "brand": brand or "all",
        "days": days,
        "n_feedback": n,
        "avg_rating": round(sum(rated) / len(rated), 2) if rated else None,
        "pct_negative": round(sum(1 for s in sentiments if s == "negative") / max(len(sentiments), 1), 3),
        "pct_positive": round(sum(1 for s in sentiments if s == "positive") / max(len(sentiments), 1), 3),
        "top_main_topic": top_topic,
        "top_topic": top_topic,
        "severity_split": {
            value: sum(1 for i in items if i.severity == value)
            for value in ("low", "medium", "high", "critical")
        },
    }


def _trend_from_items(items: list[Any]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"positive": 0, "neutral": 0, "negative": 0, "total": 0}
    )
    for item in items:
        rd = getattr(item, "review_date", None)
        if not rd:
            continue
        week = rd - timedelta(days=rd.weekday())
        key = week.isoformat()
        bucket = buckets[key]
        sentiment = getattr(item, "sentiment", None)
        if sentiment == "positive":
            bucket["positive"] += 1
        elif sentiment == "negative":
            bucket["negative"] += 1
        else:
            bucket["neutral"] += 1
        bucket["total"] += 1
    out: list[dict[str, Any]] = []
    for week, bucket in sorted(buckets.items()):
        total = max(bucket["total"], 1)
        out.append({
            "week": week,
            "label": week,
            "positive": round(bucket["positive"] / total * 100, 1),
            "neutral": round(bucket["neutral"] / total * 100, 1),
            "negative": round(bucket["negative"] / total * 100, 1),
            "total": bucket["total"],
        })
    return out


def _normalize_trend_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        total = int(row.get("n_feedback") or row.get("total") or 0)
        out.append({
            "week": str(row.get("week") or row.get("day") or ""),
            "label": str(row.get("label") or row.get("day") or row.get("week") or ""),
            "positive": round(float(row.get("positive") or row.get("pct_positive") or 0) * (100 if "pct_positive" in row else 1), 1),
            "neutral": round(float(row.get("neutral") or row.get("pct_neutral") or 0) * (100 if "pct_neutral" in row else 1), 1),
            "negative": round(float(row.get("negative") or row.get("pct_negative") or 0) * (100 if "pct_negative" in row else 1), 1),
            "total": total,
        })
    return out


# --- Health ------------------------------------------------------------------
@router.get("/health")
def health() -> dict[str, Any]:
    s = get_settings()
    return {
        "status": "ok",
        "use_bigquery": s.use_bigquery,
        "use_vertex": s.use_vertex,
        "project_id": s.project_id,
        "dataset": s.dataset,
        "llm_model": s.llm_model,
        "mode": "vertex" if s.use_vertex else "offline",
    }


# --- Brands ------------------------------------------------------------------
@router.get("/brands")
def brands() -> list[dict[str, Any]]:
    store = get_store()
    counts: dict[str, int] = {}
    for b in VALID_BRANDS:
        items = store.list_core(brand=b, limit=100000)
        counts[b] = len(items)
    return [{"brand": b, "count": counts[b]} for b in sorted(VALID_BRANDS)]


# --- Overview ----------------------------------------------------------------
@router.get("/overview")
def overview(brand: str | None = Query(None),
             days: int = Query(365, ge=1, le=730),
             channel: str | None = Query(None),
             retail_family: str | None = Query(None)) -> dict[str, Any]:
    """High-level KPIs for the hero panel."""
    store = get_store()
    brand_n = _norm_brand(brand)
    channel_n = _norm_channel(channel)
    retail_family_n = _norm_retail_family(retail_family)

    if channel_n == "physical_store":
        return granada_retail_overview(
            store_family=retail_family_n,
            days=days,
        )

    items = store.list_core(brand=brand_n,
                            since=date.today() - timedelta(days=days),
                            limit=100000)
    items = _filter_core_items(items, channel=channel_n)
    return _overview_from_items(items, brand=brand_n, days=days)


# --- Trend chart -------------------------------------------------------------
@router.get("/trend")
def trend(brand: str | None = Query(None),
          days: int = Query(90, ge=1, le=365),
          channel: str | None = Query(None),
          retail_family: str | None = Query(None)) -> list[dict[str, Any]]:
    brand_n = _norm_brand(brand)
    channel_n = _norm_channel(channel)
    retail_family_n = _norm_retail_family(retail_family)
    if channel_n == "physical_store":
        return granada_retail_trend(store_family=retail_family_n, days=days)
    if channel_n == "online":
        items = get_store().list_core(
            brand=brand_n,
            since=date.today() - timedelta(days=days),
            limit=100000,
        )
        return _trend_from_items(_filter_core_items(items, channel=channel_n))
    return _normalize_trend_rows(get_store().brand_pulse(brand=brand_n, days=days))


# --- Feedback search (Review Explorer) --------------------------------------
@router.get("/feedback")
def search_feedback(brand: str | None = Query(None),
                    source: str | None = Query(None),
                    sentiment: str | None = Query(None),
                    severity: str | None = Query(None),
                    store_id: str | None = Query(None),
                    channel: str | None = Query(None),
                    retail_family: str | None = Query(None),
                    q: str | None = Query(None),
                    limit: int = Query(100, ge=1, le=500),
                    offset: int = Query(0, ge=0)) -> dict[str, Any]:
    """Paginated + filtered feed for the Review Explorer page.

    All filters are optional. `store_id` is resolved against the local stores
    catalogue (stores_granada.jsonl) when present; BigQuery treats it as a
    direct match on `location_name` (the MVP does not carry a separate stores
    dimension table — see storage/bq_store.py::search_feedback for rationale).
    """
    brand_n = _norm_brand(brand)
    if source and source not in VALID_SOURCES:
        raise HTTPException(400, f"invalid source. valid: {sorted(VALID_SOURCES)}")
    if sentiment and sentiment not in VALID_SENTIMENTS:
        raise HTTPException(400, f"invalid sentiment. valid: {sorted(VALID_SENTIMENTS)}")
    if severity and severity not in VALID_SEVERITIES:
        raise HTTPException(400, f"invalid severity. valid: {sorted(VALID_SEVERITIES)}")
    channel_n = _norm_channel(channel)
    retail_family_n = _norm_retail_family(retail_family)

    if store_id and is_granada_store_id(store_id):
        items, total = search_granada_store_feedback(
            store_id=store_id,
            brand=brand_n,
            source=source,
            sentiment=sentiment,
            severity=severity,
            q=q,
            limit=limit,
            offset=offset,
        )
    elif channel_n == "physical_store":
        items, total = search_granada_retail_feedback(
            store_family=retail_family_n,
            source=source,
            sentiment=sentiment,
            severity=severity,
            q=q,
            limit=limit,
            offset=offset,
        )
    elif channel_n == "online":
        all_items = get_store().list_core(brand=brand_n, limit=100000)
        matched = _filter_core_items(
            all_items,
            channel=channel_n,
            source=source,
            sentiment=sentiment,
            severity=severity,
            q=q,
        )
        matched.sort(key=_core_sort_key, reverse=True)
        total = len(matched)
        items = matched[offset: offset + limit]
    else:
        items, total = get_store().search_feedback(
            brand=brand_n,
            source=source,
            sentiment=sentiment,
            severity=severity,
            store_id=store_id,
            q=q,
            limit=limit,
            offset=offset,
        )
    return {
        "items": [i.model_dump(mode="json") for i in items] if items and hasattr(items[0], "model_dump") else items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


# --- Heatmap (legacy-compat) -------------------------------------------------
@router.get("/heatmap/touchpoints")
def heatmap(brand: str | None = Query(None)) -> list[dict[str, Any]]:
    brand_n = _norm_brand(brand)
    return get_store().touchpoint_heat(brand=brand_n)


# --- Clusters ----------------------------------------------------------------
@router.get("/clusters")
def list_clusters(brand: str | None = Query(None),
                  limit: int = Query(20, ge=1, le=200)) -> list[dict[str, Any]]:
    brand_n = _norm_brand(brand)
    clusters = get_store().list_clusters(brand=brand_n, limit=limit)
    return [c.model_dump(mode="json") for c in clusters]


@router.get("/clusters/{cluster_id}")
def cluster_detail(cluster_id: str) -> dict[str, Any]:
    store = get_store()
    c = store.get_cluster(cluster_id)
    if not c:
        raise HTTPException(404, f"cluster {cluster_id} not found")
    actions = store.list_actions(cluster_id=cluster_id, limit=50)
    # Attach evidence reviews (lookup by feedback_id)
    evidence = []
    if c.evidence_example_ids:
        all_core = store.list_core(brand=c.brand, limit=100000)
        by_id = {i.feedback_id: i for i in all_core}
        for fid in c.evidence_example_ids:
            item = by_id.get(fid)
            if item:
                evidence.append({
                    "feedback_id": item.feedback_id,
                    "brand": item.brand,
                    "source": item.source,
                    "rating": item.rating,
                    "review_text": item.review_text,
                    "location_name": item.location_name,
                    "city": item.city,
                    "review_date": item.review_date.isoformat() if item.review_date else None,
                    "severity": item.severity,
                })
    return {
        "cluster": c.model_dump(mode="json"),
        "evidence": evidence,
        "actions": [a.model_dump(mode="json") for a in actions],
    }


@router.get("/clusters/{cluster_id}/feedback")
def cluster_feedback(cluster_id: str,
                     limit: int = Query(20, ge=1, le=100)) -> list[dict[str, Any]]:
    store = get_store()
    cluster = store.get_cluster(cluster_id)
    if not cluster:
        raise HTTPException(404, f"cluster {cluster_id} not found")
    items = store.list_core(brand=cluster.brand, limit=10000)
    matched = [
        i for i in items
        if i.main_topic == cluster.main_topic
        and (i.customer_stage == cluster.customer_stage or not cluster.customer_stage)
    ][:limit]
    return [i.model_dump(mode="json") for i in matched]


@router.get("/leaderboard")
def leaderboard(brand: str | None = Query(None),
                limit: int = Query(10, ge=1, le=100)) -> list[dict[str, Any]]:
    brand_n = _norm_brand(brand)
    return get_store().cluster_leaderboard(brand=brand_n, limit=limit)


# --- Actions -----------------------------------------------------------------
@router.get("/actions")
def list_actions(brand: str | None = Query(None),
                 status: str | None = Query(None),
                 limit: int = Query(100, ge=1, le=500)) -> list[dict[str, Any]]:
    brand_n = _norm_brand(brand)
    if status and status not in VALID_STATUSES:
        raise HTTPException(400, f"invalid status. valid: {sorted(VALID_STATUSES)}")
    actions = get_store().list_actions(brand=brand_n, status=status, limit=limit)
    return [a.model_dump(mode="json") for a in actions]


@router.patch("/actions/{action_id}")
def update_action_status(action_id: str, new_status: str) -> dict[str, Any]:
    if new_status not in VALID_STATUSES:
        raise HTTPException(400, f"invalid status. valid: {sorted(VALID_STATUSES)}")
    store = get_store()
    for a in store.list_actions(limit=500):
        if a.action_id == action_id:
            a.status = new_status       # type: ignore[assignment]
            store.upsert_action(a)
            return a.model_dump(mode="json")
    raise HTTPException(404, f"action {action_id} not found")


@router.get("/stores/granada")
def stores_granada(store_family: str | None = Query(None)) -> list[dict[str, Any]]:
    store_family_n = _norm_retail_family(store_family=store_family)
    return list_granada_stores(store_family=store_family_n)


@router.get("/stores/risk")
def stores_risk(store_family: str | None = Query(None),
                main_topic: str | None = Query(None),
                limit: int = Query(5, ge=1, le=20)) -> list[dict[str, Any]]:
    store_family_n = _norm_retail_family(store_family=store_family)
    return list_granada_risk_stores(
        store_family=store_family_n,
        main_topic=main_topic,
        limit=limit,
    )


@router.get("/stores/{store_id}")
def store_detail(store_id: str) -> dict[str, Any]:
    detail = get_granada_store_detail(store_id)
    if not detail:
        raise HTTPException(404, f"store {store_id} not found")
    return detail
