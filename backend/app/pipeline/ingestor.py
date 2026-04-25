"""Ingestor: pulls feedback from FeedbackSources, classifies it, persists it.

Ingests reviews from:
  - google_reviews  (Granada store scrape)
  - google_play     (Orange app reviews)
  - trustpilot      (Orange Trustpilot)

Normalizes them to `CoreFeedback` and writes them to the active Store
(LocalStore or BigQueryStore). Classification is deferred to
`app.pipeline.classify_batch` in production, but a classification is
attached in-line if `USE_VERTEX` or the offline rule classifier is used,
so the pipeline is runnable end-to-end in either mode.

Run standalone:
    python -m app.pipeline.ingestor --limit 500
"""
from __future__ import annotations

import argparse
import logging
import time
import uuid
from datetime import date, datetime, timedelta, timezone

from ..models import CoreFeedback, RawFeedback
from ..sources import build_sources
from ..storage import get_store
from .classifier import build_classifier


log = logging.getLogger(__name__)

# BigQuery streaming insert sólo admite partitions dentro de +-3650/+366 días
# respecto a hoy. Usamos un margen de seguridad de 3600 días (~9.86 años).
# Reviews más antiguas se acotan al límite — así conservamos volumen sin meter
# datos de 2014 que escapan a la ventana permitida.
_BQ_PAST_LIMIT_DAYS = 3600


def _clamp_date(d: date | None, *, today: date) -> date | None:
    if d is None:
        return None
    oldest_allowed = today - timedelta(days=_BQ_PAST_LIMIT_DAYS)
    if d < oldest_allowed:
        return oldest_allowed
    newest_allowed = today + timedelta(days=360)
    if d > newest_allowed:
        return newest_allowed
    return d


def _clamp_datetime(dt: datetime | None, *, today: date) -> datetime | None:
    if dt is None:
        return None
    clamped_date = _clamp_date(dt.date(), today=today)
    if clamped_date == dt.date():
        return dt
    # Rebuild datetime preserving timezone and time-of-day where possible.
    return datetime.combine(clamped_date, dt.time(), tzinfo=dt.tzinfo)


def _clean_text(t: str) -> str:
    return (t or "").replace("\r", " ").replace("\n", " ").strip()


def _raw_id(item: RawFeedback) -> str:
    base = f"{item.source}:{item.source_record_id}" if item.source_record_id else ""
    return base or str(uuid.uuid4())


def _build_core(item: RawFeedback, *, import_run_id: str, classify) -> CoreFeedback:
    rid = _raw_id(item)
    review_text = item.text or item.title or ""
    cleaned = _clean_text(f"{item.title} {item.text}".strip())
    classification = None
    if classify is not None:
        classification = classify.classify(
            text=review_text,
            rating=item.rating,
            brand=item.brand,
            source=item.source,
            location_name=item.location_name or "",
            city=item.city or "",
            province=item.province or "",
            review_date=item.review_date.isoformat() if item.review_date else "",
            owner_response_text=item.owner_response_text or "",
        )

    today = datetime.now(timezone.utc).date()
    safe_review_date = _clamp_date(
        item.review_date or (item.published_date.date() if item.published_date else None),
        today=today,
    )
    safe_review_ts = _clamp_datetime(item.published_date, today=today)

    return CoreFeedback(
        feedback_id=rid,
        import_run_id=import_run_id,
        raw_id=rid,
        source=item.source,
        source_record_id=item.source_record_id,
        brand=item.brand,
        company_group="MasOrange",
        location_name=item.location_name,
        province=item.province,
        city=item.city,
        latitude=item.latitude,
        longitude=item.longitude,
        touchpoint=(classification.touchpoint if classification else (item.touchpoint or "app")),  # type: ignore[arg-type]
        review_date=safe_review_date,
        review_timestamp=safe_review_ts,
        rating=item.rating,
        review_title=item.title,
        review_text=item.text,
        clean_text=cleaned,
        language=item.language,
        text_length=len(item.text or ""),
        source_url=item.source_url,
        imported_at=datetime.now(timezone.utc),
        author_has_multiple_reviews=bool(item.extra.get("author_has_more_reviews", False)),
        has_owner_response=item.has_reply,
        owner_response_text=item.owner_response_text,
        service_type=classification.service_type if classification else None,
        issue_area=classification.issue_area if classification else None,
        main_topic=classification.main_topic if classification else None,
        customer_stage=classification.customer_stage if classification else None,
        sentiment=classification.sentiment if classification else None,
        severity=classification.severity if classification else None,
        action_recommended=classification.action_recommended if classification else None,
        confidence_score=classification.confidence_score if classification else None,
        objection_detected=classification.objection_detected if classification else None,
        motivator_detected=classification.motivator_detected if classification else None,
        frustration_detected=classification.frustration_detected if classification else None,
        customer_language_phrase=classification.customer_language_phrase if classification else None,
        classified_at=datetime.now(timezone.utc) if classification else None,
        model_version=getattr(classify, "model_version", None) if classify else None,
    )


def run(brand: str | None = None, max_items: int | None = None,
        skip_classify: bool = False) -> dict:
    store = get_store()
    classifier = None if skip_classify else build_classifier()
    run_id = str(uuid.uuid4())
    started = time.time()

    raw_buf: list[RawFeedback] = []
    core_buf: list[CoreFeedback] = []
    stats: dict = {"by_source": {}, "total_raw": 0, "total_core": 0}

    for src in build_sources():
        ok, msg = src.healthcheck()
        log.info("[ingestor] %s: %s", src.name, msg)
        if not ok:
            continue
        produced = 0
        for item in src.fetch(brand=brand):
            raw_buf.append(item)
            produced += 1
            core_buf.append(_build_core(item, import_run_id=run_id, classify=classifier))

            if max_items and produced >= max_items:
                break

            # Flush every 500 to keep memory bounded
            if len(raw_buf) >= 500:
                store.insert_raw_batch(run_id, raw_buf)
                raw_buf.clear()
                store.insert_core_batch(core_buf)
                core_buf.clear()
                log.info("[ingestor] %s: %d items flushed", src.name, produced)
        stats["by_source"][src.name] = produced

    if raw_buf:
        store.insert_raw_batch(run_id, raw_buf)
    if core_buf:
        store.insert_core_batch(core_buf)

    stats["total_raw"]  = sum(stats["by_source"].values())
    stats["total_core"] = stats["total_raw"]
    stats["run_id"]     = run_id
    stats["seconds"]    = round(time.time() - started, 2)
    log.info("[ingestor] done: %s", stats)
    return stats


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", default=None, help="Filter by brand (Orange/Jazztel/Yoigo/MasMovil/Neksus)")
    ap.add_argument("--limit", type=int, default=None, help="Max items per source (debug)")
    ap.add_argument("--skip-classify", action="store_true",
                    help="Ingest only; leave classification null (use classify_batch after)")
    args = ap.parse_args()
    print(run(brand=args.brand, max_items=args.limit, skip_classify=args.skip_classify))


if __name__ == "__main__":
    main()
