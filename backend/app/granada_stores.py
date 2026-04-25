from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from .pipeline.classifier import RuleClassifier
from .settings import get_settings
from .sources.csv_source import _open_csv, _parse_relative_date


_POSTAL_RE = re.compile(r"^\d{5}$")

_TOPIC_LABELS = {
    "unexpected_charge": "Cobros inesperados",
    "billing_error": "Errores de facturacion",
    "misleading_offer": "Oferta poco clara",
    "outage": "Caidas de servicio",
    "poor_coverage": "Mala cobertura",
    "slow_speed": "Velocidad lenta",
    "long_wait": "Esperas largas",
    "not_resolved": "Problema no resuelto",
    "bad_attention": "Mala atencion",
    "installation_delay": "Retraso de instalacion",
    "installation_issue": "Problema de instalacion",
    "portability_issue": "Incidencia de portabilidad",
    "login_issue": "Problema de acceso",
    "app_issue": "Problema con la app",
    "good_attention": "Buena atencion",
    "good_price": "Buen precio",
}

_ACTION_BY_TOPIC = {
    "bad_attention": "Revisar el protocolo de atencion y priorizar respuesta publica en las reseñas criticas.",
    "long_wait": "Medir tiempos de espera por franja y reforzar cobertura en los picos de mayor afluencia.",
    "not_resolved": "Abrir seguimiento de casos no resueltos y cerrar el bucle con el cliente.",
    "misleading_offer": "Auditar el discurso comercial y alinear promesas de tienda con factura real.",
    "unexpected_charge": "Escalar patrones de cobro a facturacion y preparar respuesta publica clara.",
    "billing_error": "Priorizar revision de facturas afectadas y explicar los cargos con lenguaje simple.",
    "portability_issue": "Revisar handoff entre tienda y soporte para incidencias de portabilidad.",
    "installation_issue": "Coordinar tienda, instalacion y soporte para reducir segundas visitas.",
    "installation_delay": "Comunicar plazos reales y activar aviso temprano ante retrasos.",
}


def _strip_accents(value: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", value or "")
        if not unicodedata.combining(ch)
    )


def _norm(value: str | None) -> str:
    cleaned = _strip_accents(value or "").lower()
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned)
    return " ".join(cleaned.split())


def _slug(value: str | None) -> str:
    return _norm(value).replace(" ", "-")


def _safe_int(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _safe_float(value: Any) -> float | None:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _severity_score(severity: str | None) -> int | None:
    return {
        "low": 1,
        "medium": 2,
        "high": 3,
        "critical": 4,
    }.get(severity or "")


def _severity_from_score(score: float | int | None) -> str | None:
    if score is None:
        return None
    if score >= 3.5:
        return "critical"
    if score >= 2.5:
        return "high"
    if score >= 1.5:
        return "medium"
    if score > 0:
        return "low"
    return None


def _topic_label(topic: str | None) -> str:
    return _TOPIC_LABELS.get(topic or "", topic or "Sin tema")


def _suggested_action(topic: str | None) -> str:
    return _ACTION_BY_TOPIC.get(
        topic or "",
        "Revisar las reseñas recientes de la tienda y responder primero los casos de mayor severidad.",
    )


def _parse_review_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _canonical_address(address: str | None, city: str | None = None) -> str:
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    if city and parts and _norm(parts[-1]) == _norm(city):
        parts.pop()
    parts = [p for p in parts if not _POSTAL_RE.match(p)]
    return ", ".join(parts)


def _address_snippet(address: str | None) -> str:
    parts = [p.strip() for p in (address or "").split(",") if p.strip()]
    return parts[0] if parts else ""


def _store_id(store_family: str, city: str | None, address: str | None) -> str:
    return f"{_slug(store_family)}|{_slug(city)}|{_slug(address)}"


def _marker_key(store_family: str) -> str:
    return "orange" if store_family == "Orange" else "maslife"


def _display_name(store_family: str, city: str | None, address: str | None, repeats: int) -> str:
    city_label = (city or "").strip()
    if repeats > 1:
        snippet = _address_snippet(address)
        if city_label and snippet:
            return f"{store_family} {city_label} · {snippet}"
        if snippet:
            return f"{store_family} · {snippet}"
    if city_label:
        return f"{store_family} {city_label}"
    return store_family


def _sort_store_key(store: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(store.get("store_family") or ""),
        str(store.get("city") or ""),
        str(store.get("address") or ""),
    )


def _sort_review_key(review: dict[str, Any]) -> tuple[str, str]:
    return (
        str(review.get("review_date") or ""),
        str(review.get("feedback_id") or ""),
    )


def _brand_store_key(city: str | None, address: str | None) -> str:
    return f"{_norm(city)}|{_norm(_canonical_address(address, city))}"


@lru_cache(maxsize=1)
def _orange_reference_index() -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    path = get_settings().data_dir / "raw" / "brand_stores.csv"
    by_key: dict[str, dict[str, Any]] = {}
    by_city: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not path.exists():
        return by_key, by_city

    with _open_csv(path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            if (row.get("brand") or "").strip() != "Orange":
                continue
            if _norm(row.get("province")) != "granada":
                continue
            key = _brand_store_key(row.get("city"), row.get("street"))
            ref = {
                "store_name": (row.get("store_name") or "").strip(),
                "street": _canonical_address(row.get("street"), row.get("city")),
                "city": (row.get("city") or "").strip(),
                "province": (row.get("province") or "").strip(),
                "postal_code": (row.get("postal_code") or "").strip(),
                "latitude": _safe_float(row.get("lat")),
                "longitude": _safe_float(row.get("lng")),
            }
            by_key[key] = ref
            by_city[_norm(row.get("city"))].append(ref)
    return by_key, by_city


def _match_orange_reference(city: str | None, address: str | None) -> dict[str, Any] | None:
    by_key, by_city = _orange_reference_index()
    key = _brand_store_key(city, address)
    exact = by_key.get(key)
    if exact:
        return exact

    city_refs = by_city.get(_norm(city), [])
    addr_norm = _norm(_canonical_address(address, city))
    for ref in city_refs:
        street_norm = _norm(ref.get("street"))
        if not street_norm:
            continue
        if street_norm == addr_norm or street_norm in addr_norm or addr_norm in street_norm:
            return ref
    return None


def _catalog_record(
    *,
    store_family: str,
    raw_brand: str,
    store_name_raw: str,
    address: str,
    city: str,
    province: str,
    latitude: float | None,
    longitude: float | None,
    postal_code: str | None = None,
    phone: str | None = None,
    source_file: str | None = None,
) -> dict[str, Any]:
    clean_address = _canonical_address(address, city)
    return {
        "store_id": _store_id(store_family, city, clean_address),
        "brand": store_family,
        "brand_raw": raw_brand,
        "store_family": store_family,
        "store_name_raw": store_name_raw,
        "store_name_display": store_family,
        "store_name": store_family,
        "name": store_family,
        "marker_key": _marker_key(store_family),
        "address": clean_address,
        "city": city,
        "province": province,
        "postal_code": postal_code,
        "phone": phone,
        "latitude": latitude,
        "longitude": longitude,
        "source_file": source_file,
    }


@lru_cache(maxsize=1)
def _load_granada_store_catalog() -> list[dict[str, Any]]:
    s = get_settings()
    rows: list[dict[str, Any]] = []

    stores_path = s.data_dir / "warehouse" / "stores_granada.jsonl"
    if stores_path.exists():
        with stores_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if _norm(row.get("province")) != "granada":
                    continue
                rows.append(_catalog_record(
                    store_family="MASLIFE",
                    raw_brand=(row.get("brand") or "Neksus"),
                    store_name_raw=(row.get("name") or "Neksus").strip(),
                    address=(row.get("address") or "").strip(),
                    city=(row.get("city") or "").strip(),
                    province=(row.get("province") or "").strip(),
                    postal_code=(row.get("postal_code") or "").strip() or None,
                    phone=(row.get("phone") or "").strip() or None,
                    latitude=_safe_float(row.get("latitude")),
                    longitude=_safe_float(row.get("longitude")),
                    source_file=(row.get("source_file") or "").strip() or None,
                ))

    orange_path = s.data_dir / "raw" / "granada_orange_stores.csv"
    seen_orange: set[tuple[str, str, str]] = set()
    if orange_path.exists():
        with _open_csv(orange_path) as f:
            reader = csv.DictReader(f)
            for row in reader:
                city = (row.get("localidad_tienda") or "").strip()
                province = (row.get("provincia_tienda") or "").strip() or "Granada"
                address = _canonical_address(row.get("direccion_tienda"), city)
                dedup_key = (_norm(address), _norm(city), _norm(province))
                if not address or dedup_key in seen_orange:
                    continue
                seen_orange.add(dedup_key)
                ref = _match_orange_reference(city, address)
                rows.append(_catalog_record(
                    store_family="Orange",
                    raw_brand="Orange",
                    store_name_raw=(row.get("tienda") or "Tienda Orange").strip(),
                    address=address,
                    city=city,
                    province=province,
                    latitude=_safe_float(ref.get("latitude") if ref else None),
                    longitude=_safe_float(ref.get("longitude") if ref else None),
                    postal_code=(ref.get("postal_code") if ref else None),
                    source_file=orange_path.name,
                ))

    repeats = Counter(
        (str(row.get("store_family") or ""), str(row.get("city") or ""))
        for row in rows
    )
    output: list[dict[str, Any]] = []
    for row in rows:
        repeat_count = repeats[(str(row.get("store_family") or ""), str(row.get("city") or ""))]
        display_name = _display_name(
            str(row.get("store_family") or ""),
            row.get("city"),
            row.get("address"),
            repeat_count,
        )
        enriched = dict(row)
        enriched["store_name_display"] = display_name
        enriched["store_name"] = display_name
        enriched["name"] = display_name
        if enriched.get("latitude") is None or enriched.get("longitude") is None:
            continue
        output.append(enriched)

    output.sort(key=_sort_store_key)
    return output


@lru_cache(maxsize=1)
def _store_catalog_by_id() -> dict[str, dict[str, Any]]:
    return {
        str(store["store_id"]): store
        for store in _load_granada_store_catalog()
    }


def is_granada_store_id(store_id: str | None) -> bool:
    return bool(store_id) and store_id in _store_catalog_by_id()


def _classified_store_review(
    *,
    feedback_id: str,
    brand: str,
    store_id: str,
    location_name: str,
    city: str,
    province: str,
    rating: int | None,
    review_date: str | None,
    review_text: str,
    owner_response_text: str | None,
) -> dict[str, Any]:
    classifier = RuleClassifier()
    classification = classifier.classify(
        text=review_text,
        rating=rating,
        brand=brand,
        source="google_reviews",
        location_name=location_name,
        city=city,
        province=province,
        review_date=review_date or "",
        owner_response_text=owner_response_text or "",
    )
    return {
        "feedback_id": feedback_id,
        "source": "google_reviews",
        "brand": brand,
        "location_name": location_name,
        "store_id": store_id,
        "city": city,
        "province": province,
        "review_date": review_date,
        "rating": rating,
        "review_title": "",
        "review_text": review_text,
        "owner_response_text": owner_response_text,
        "has_owner_response": bool(owner_response_text),
        "service_type": classification.service_type,
        "issue_area": classification.issue_area,
        "main_topic": classification.main_topic,
        "customer_stage": classification.customer_stage,
        "touchpoint": "physical_store",
        "sentiment": classification.sentiment,
        "severity": classification.severity,
        "action_recommended": classification.action_recommended,
        "confidence_score": classification.confidence_score,
        "impact_score": None,
        "source_url": None,
    }


@lru_cache(maxsize=1)
def _load_local_store_reviews() -> list[dict[str, Any]]:
    s = get_settings()
    catalog = _store_catalog_by_id()
    reviews: list[dict[str, Any]] = []

    maslife_path = s.data_dir / "raw" / "granada_store_reviews.csv"
    if maslife_path.exists():
        with _open_csv(maslife_path) as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                city = (row.get("localidad_tienda") or "").strip()
                province = (row.get("provincia_tienda") or "").strip() or "Granada"
                address = _canonical_address(row.get("direccion_tienda"), city)
                store_id = _store_id("MASLIFE", city, address)
                store = catalog.get(store_id)
                review_text = (row.get("review_text") or "").strip()
                if not store or not review_text:
                    continue
                rating = _safe_int(row.get("rating"))
                review_dt = _parse_relative_date((row.get("review_date") or "").strip())
                reviews.append(_classified_store_review(
                    feedback_id=f"granada-maslife-{idx}",
                    brand="MASLIFE",
                    store_id=store_id,
                    location_name=str(store.get("store_name_display") or "MASLIFE"),
                    city=city,
                    province=province,
                    rating=rating,
                    review_date=review_dt.date().isoformat() if review_dt else None,
                    review_text=review_text,
                    owner_response_text=(row.get("owner_response_text") or "").strip() or None,
                ))

    orange_path = s.data_dir / "raw" / "granada_orange_stores.csv"
    if orange_path.exists():
        with _open_csv(orange_path) as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                city = (row.get("localidad_tienda") or "").strip()
                province = (row.get("provincia_tienda") or "").strip() or "Granada"
                address = _canonical_address(row.get("direccion_tienda"), city)
                store_id = _store_id("Orange", city, address)
                store = catalog.get(store_id)
                review_text = (row.get("review_text") or "").strip()
                if not store or not review_text:
                    continue
                rating = _safe_int(row.get("rating"))
                review_dt = _parse_relative_date((row.get("review_date") or "").strip())
                reviews.append(_classified_store_review(
                    feedback_id=f"granada-orange-{idx}",
                    brand="Orange",
                    store_id=store_id,
                    location_name=str(store.get("store_name_display") or "Orange"),
                    city=city,
                    province=province,
                    rating=rating,
                    review_date=review_dt.date().isoformat() if review_dt else None,
                    review_text=review_text,
                    owner_response_text=(row.get("owner_response_text") or "").strip() or None,
                ))

    reviews.sort(key=_sort_review_key, reverse=True)
    return reviews


@lru_cache(maxsize=1)
def _reviews_by_store_id() -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for review in _load_local_store_reviews():
        grouped[str(review.get("store_id") or "")].append(review)
    return grouped


def _store_stats(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(reviews)
    ratings = [float(r["rating"]) for r in reviews if r.get("rating") is not None]
    sev_scores = [_severity_score(r.get("severity")) for r in reviews]
    sev_scores = [s for s in sev_scores if s is not None]
    negatives = sum(1 for r in reviews if r.get("sentiment") == "negative")
    topics: dict[str, int] = {}
    for review in reviews:
        topic = review.get("main_topic")
        if topic and topic not in {"good_attention", "good_price"}:
            topics[str(topic)] = topics.get(str(topic), 0) + 1
    top_issue = max(topics.items(), key=lambda item: item[1])[0] if topics else None
    avg_severity_score = round(sum(sev_scores) / len(sev_scores), 2) if sev_scores else None
    return {
        "review_count": total,
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "avg_severity_score": avg_severity_score,
        "severity": _severity_from_score(avg_severity_score),
        "pct_negative": round(negatives / total, 2) if total else None,
        "top_issue": top_issue,
        "top_issue_label": _topic_label(top_issue) if top_issue else None,
    }


def _severity_split(reviews: list[dict[str, Any]]) -> dict[str, int]:
    return {
        severity: sum(1 for review in reviews if review.get("severity") == severity)
        for severity in ("low", "medium", "high", "critical")
    }


def _filter_reviews(
    reviews: list[dict[str, Any]],
    *,
    store_family: str | None = None,
    days: int | None = None,
    main_topic: str | None = None,
    severities: set[str] | None = None,
) -> list[dict[str, Any]]:
    since = date.today() - timedelta(days=days) if days else None
    out: list[dict[str, Any]] = []
    for review in reviews:
        if store_family and store_family != "all" and review.get("brand") != store_family:
            continue
        if main_topic and review.get("main_topic") != main_topic:
            continue
        if severities and review.get("severity") not in severities:
            continue
        if since:
            rd = _parse_review_date(review.get("review_date"))
            if rd and rd < since:
                continue
        out.append(review)
    return out


def _topic_rows(reviews: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for review in reviews:
        topic = review.get("main_topic")
        if not topic or topic in {"good_attention", "good_price"}:
            continue
        grouped[str(topic)].append(review)

    if not grouped:
        for review in reviews:
            topic = review.get("main_topic")
            if topic:
                grouped[str(topic)].append(review)

    rows: list[dict[str, Any]] = []
    for topic, topic_reviews in grouped.items():
        sev_scores = [_severity_score(r.get("severity")) for r in topic_reviews]
        sev_scores = [s for s in sev_scores if s is not None]
        ratings = [float(r["rating"]) for r in topic_reviews if r.get("rating") is not None]
        avg_severity = round(sum(sev_scores) / len(sev_scores), 2) if sev_scores else None
        rows.append({
            "main_topic": topic,
            "topic_label": _topic_label(topic),
            "review_count": len(topic_reviews),
            "critical_count": sum(1 for r in topic_reviews if r.get("severity") == "critical"),
            "high_count": sum(1 for r in topic_reviews if r.get("severity") == "high"),
            "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
            "avg_severity_score": avg_severity,
            "severity": _severity_from_score(avg_severity),
        })

    rows.sort(
        key=lambda row: (
            int(row.get("critical_count") or 0),
            int(row.get("high_count") or 0),
            int(row.get("review_count") or 0),
        ),
        reverse=True,
    )
    return rows[:limit]


def _store_insights(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    topics = _topic_rows(reviews, limit=5)
    top = topics[0] if topics else None
    negative_count = sum(1 for review in reviews if review.get("sentiment") == "negative")
    sev_scores = [_severity_score(review.get("severity")) for review in reviews]
    sev_scores = [s for s in sev_scores if s is not None]
    avg_severity = round(sum(sev_scores) / len(sev_scores), 2) if sev_scores else None
    return {
        "review_count": len(reviews),
        "negative_count": negative_count,
        "pct_negative": round(negative_count / len(reviews), 2) if reviews else None,
        "avg_severity_score": avg_severity,
        "severity": _severity_from_score(avg_severity),
        "top_issue": top.get("main_topic") if top else None,
        "top_issue_label": top.get("topic_label") if top else None,
        "suggested_action": _suggested_action(top.get("main_topic") if top else None),
    }


def _trend_from_reviews(reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"positive": 0, "neutral": 0, "negative": 0, "total": 0}
    )
    for review in reviews:
        rd = _parse_review_date(review.get("review_date"))
        if not rd:
            continue
        week = rd - timedelta(days=rd.weekday())
        bucket = buckets[week.isoformat()]
        sentiment = review.get("sentiment")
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


def list_granada_stores(store_family: str | None = None) -> list[dict[str, Any]]:
    reviews_by_store = _reviews_by_store_id()
    stores: list[dict[str, Any]] = []
    for base in _load_granada_store_catalog():
        if store_family and store_family != "all" and base.get("store_family") != store_family:
            continue
        reviews = reviews_by_store.get(str(base.get("store_id") or ""), [])
        enriched = dict(base)
        enriched.update(_store_stats(reviews))
        stores.append(enriched)
    stores.sort(key=_sort_store_key)
    return stores


def granada_retail_overview(
    *,
    store_family: str | None = None,
    days: int = 365,
) -> dict[str, Any]:
    reviews = _filter_reviews(
        _load_local_store_reviews(),
        store_family=store_family,
        days=days,
    )
    stats = _store_stats(reviews)
    topics = _topic_rows(reviews, limit=1)
    top = topics[0] if topics else None
    severity = top.get("severity") if top else stats.get("severity")
    impact = 0.0
    if top:
        severity_score = float(top.get("avg_severity_score") or 1)
        impact = round(math.log(int(top.get("review_count") or 0) + 1) * severity_score, 1)

    return {
        "brand": store_family or "retail",
        "days": days,
        "n_feedback": stats["review_count"],
        "avg_rating": stats["avg_rating"],
        "pct_negative": stats["pct_negative"],
        "pct_positive": round(
            sum(1 for review in reviews if review.get("sentiment") == "positive")
            / max(len(reviews), 1),
            3,
        ) if reviews else None,
        "top_topic": top.get("main_topic") if top else stats.get("top_issue"),
        "top_topic_label": top.get("topic_label") if top else stats.get("top_issue_label"),
        "top_main_topic": top.get("main_topic") if top else stats.get("top_issue"),
        "severity_split": _severity_split(reviews),
        "territory": "Granada",
        "sources_active": 1,
        "window_label": "tiendas fisicas",
        "retail_highlight": {
            "main_topic": top.get("main_topic") if top else stats.get("top_issue"),
            "topic_label": top.get("topic_label") if top else stats.get("top_issue_label"),
            "cluster_label": (
                f"{top.get('topic_label')} en tiendas fisicas"
                if top else "Sin friccion prioritaria en tiendas fisicas"
            ),
            "review_count": top.get("review_count") if top else stats["review_count"],
            "avg_rating": top.get("avg_rating") if top else stats["avg_rating"],
            "avg_severity_score": top.get("avg_severity_score") if top else stats["avg_severity_score"],
            "severity": severity,
            "impact_score": impact,
        },
    }


def granada_retail_trend(
    *,
    store_family: str | None = None,
    days: int = 365,
) -> list[dict[str, Any]]:
    reviews = _filter_reviews(
        _load_local_store_reviews(),
        store_family=store_family,
        days=days,
    )
    return _trend_from_reviews(reviews)


def list_granada_risk_stores(
    *,
    store_family: str | None = None,
    main_topic: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    reviews_by_store = _reviews_by_store_id()
    rows: list[dict[str, Any]] = []
    for store in list_granada_stores(store_family=store_family):
        store_id = str(store.get("store_id") or "")
        store_reviews = reviews_by_store.get(store_id, [])
        topic = main_topic or store.get("top_issue")
        focus_reviews = [
            review for review in store_reviews
            if not topic or review.get("main_topic") == topic
        ]
        risk_reviews = [
            review for review in focus_reviews
            if review.get("severity") in {"high", "critical"}
        ]
        if not risk_reviews:
            continue
        highest = max((_severity_score(r.get("severity")) or 0 for r in risk_reviews), default=0)
        severity = _severity_from_score(highest)
        ratings = [float(r["rating"]) for r in focus_reviews if r.get("rating") is not None]
        rows.append({
            **store,
            "main_topic": topic,
            "topic_label": _topic_label(str(topic) if topic else None),
            "severity": severity,
            "affected_review_count": len(risk_reviews),
            "topic_review_count": len(focus_reviews),
            "critical_count": sum(1 for r in risk_reviews if r.get("severity") == "critical"),
            "high_count": sum(1 for r in risk_reviews if r.get("severity") == "high"),
            "topic_avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        })

    rows.sort(
        key=lambda row: (
            1 if row.get("severity") == "critical" else 0,
            int(row.get("affected_review_count") or 0),
            -(float(row.get("topic_avg_rating") or row.get("avg_rating") or 5)),
        ),
        reverse=True,
    )
    return rows[:limit]


def get_granada_store_detail(store_id: str) -> dict[str, Any] | None:
    store = _store_catalog_by_id().get(store_id)
    if not store:
        return None
    reviews = list(_reviews_by_store_id().get(store_id, []))
    reviews.sort(key=_sort_review_key, reverse=True)
    stats = _store_stats(reviews)
    insights = _store_insights(reviews)
    return {
        "store": {
            **dict(store),
            **stats,
        },
        "reviews": reviews[:20],
        "insights_summary": insights,
        "severity_split": _severity_split(reviews),
        "top_topics": _topic_rows(reviews, limit=5),
    }


def search_granada_retail_feedback(
    *,
    store_family: str | None = None,
    source: str | None = None,
    sentiment: str | None = None,
    severity: str | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    if source and source != "google_reviews":
        return [], 0

    q_norm = _norm(q) if q else None
    rows = _filter_reviews(
        _load_local_store_reviews(),
        store_family=store_family,
    )
    matched: list[dict[str, Any]] = []
    for row in rows:
        if sentiment and row.get("sentiment") != sentiment:
            continue
        if severity and row.get("severity") != severity:
            continue
        if q_norm:
            haystacks = [
                _norm(row.get("review_text")),
                _norm(row.get("location_name")),
                _norm(row.get("city")),
            ]
            if not any(q_norm in hay for hay in haystacks):
                continue
        matched.append(row)

    matched.sort(key=_sort_review_key, reverse=True)
    total = len(matched)
    page = matched[offset: offset + limit]
    return page, total


def search_granada_store_feedback(
    *,
    store_id: str,
    brand: str | None = None,
    source: str | None = None,
    sentiment: str | None = None,
    severity: str | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    rows = list(_reviews_by_store_id().get(store_id, []))
    q_norm = _norm(q) if q else None

    matched: list[dict[str, Any]] = []
    for row in rows:
        if brand and row.get("brand") != brand:
            continue
        if source and row.get("source") != source:
            continue
        if sentiment and row.get("sentiment") != sentiment:
            continue
        if severity and row.get("severity") != severity:
            continue
        if q_norm:
            haystacks = [
                _norm(row.get("review_text")),
                _norm(row.get("location_name")),
                _norm(row.get("city")),
            ]
            if not any(q_norm in hay for hay in haystacks):
                continue
        matched.append(row)

    matched.sort(key=_sort_review_key, reverse=True)
    total = len(matched)
    page = matched[offset: offset + limit]
    return page, total
