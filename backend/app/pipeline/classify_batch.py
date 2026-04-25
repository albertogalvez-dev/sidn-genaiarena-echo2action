"""Classify feedback rows that don't yet have `main_topic`.

Works in both modes:
  - USE_BIGQUERY=true : reads/writes to BigQuery (`core_feedback_master`).
  - USE_BIGQUERY=false: reads/writes to LocalStore (JSONL files).

Calls `VertexClassifier` in live mode or `RuleClassifier` in offline mode,
with exponential-backoff retries and batched logging.

Usage:
    python -m app.pipeline.classify_batch --limit 200
    python -m app.pipeline.classify_batch --brand Orange
    python -m app.pipeline.classify_batch --dry-run
"""
from __future__ import annotations

import argparse
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from ..models import CoreFeedback
from ..settings import get_settings
from ..storage import get_store
from .classifier import build_classifier


log = logging.getLogger(__name__)

# Paralelización: Gemini Flash Lite aguanta bien 10-20 peticiones concurrentes.
# Overrideable por env si durante la demo topamos con rate-limit.
_CLASSIFY_WORKERS = int(os.getenv("CLASSIFY_WORKERS", "10"))
_PROGRESS_EVERY = int(os.getenv("CLASSIFY_PROGRESS_EVERY", "5"))


def _needs_classification(row: dict | CoreFeedback) -> bool:
    if isinstance(row, CoreFeedback):
        return row.main_topic is None and row.sentiment is None
    return not row.get("main_topic") and not row.get("sentiment")


def _load_local_unclassified(limit: int | None, brand: str | None) -> list[dict]:
    from ..storage.local_store import LocalStore  # type: ignore
    store = get_store()
    assert isinstance(store, LocalStore)
    rows = store._read_all(store.core_path)  # type: ignore[attr-defined]
    picks = []
    for r in rows:
        if brand and r.get("brand") != brand:
            continue
        if not _needs_classification(r):
            continue
        picks.append(r)
        if limit and len(picks) >= limit:
            break
    return picks


def _persist_local(all_rows: list[dict], updates: dict[str, dict]) -> int:
    """Rewrite the core JSONL, merging updates keyed by feedback_id."""
    from ..storage.local_store import LocalStore  # type: ignore
    store = get_store()
    assert isinstance(store, LocalStore)
    merged = []
    count = 0
    for r in all_rows:
        u = updates.get(r.get("feedback_id"))
        if u:
            r = {**r, **u}
            count += 1
        merged.append(r)
    store._rewrite(store.core_path, merged)  # type: ignore[attr-defined]
    return count


def _load_bq_unclassified(limit: int | None, brand: str | None):
    store = get_store()
    client = store.client  # type: ignore[attr-defined]
    bigquery = store.bigquery  # type: ignore[attr-defined]
    where = "main_topic IS NULL"
    params = []
    if brand:
        where += " AND brand = @brand"
        params.append(bigquery.ScalarQueryParameter("brand", "STRING", brand))
    limit_clause = f"LIMIT {int(limit)}" if limit else ""
    sql = f"""
    SELECT feedback_id, source, brand, rating, review_text, review_title,
           location_name, city, province, review_date, owner_response_text
    FROM `{store.project}.{store.dataset}.core_feedback_master`
    WHERE {where}
    ORDER BY review_date DESC
    {limit_clause}
    """
    job = client.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return [dict(r.items()) for r in job.result()]


def _persist_bq(updates: list[dict]) -> int:
    """Apply classification updates to core_feedback_master.

    Problema: `insert_core_batch` usa streaming inserts (insert_rows_json), lo
    que coloca las filas en el streaming buffer de BigQuery. BQ prohíbe
    UPDATE/DELETE/MERGE sobre filas en el buffer durante ~30-90 min, lo que
    bloquea totalmente el pipeline de clasificación justo después de ingestar.

    Solución: en vez de MERGE (DML), usamos `CREATE OR REPLACE TABLE ... AS
    SELECT` (DDL) con un LEFT JOIN + COALESCE para mezclar el estado actual
    con las nuevas clasificaciones. El CREATE OR REPLACE es atómico, no está
    sujeto al bloqueo del streaming buffer, y además lo drena (la tabla se
    recrea desde cero), así que los MERGE futuros también funcionarán.
    """
    if not updates:
        return 0
    store = get_store()
    client = store.client  # type: ignore[attr-defined]
    bigquery = store.bigquery  # type: ignore[attr-defined]

    # Cargamos los updates en una staging table vía batch load (no streaming).
    temp_table = f"{store.project}.{store.dataset}._stg_classify_{int(time.time())}"
    schema = [
        bigquery.SchemaField("feedback_id", "STRING"),
        bigquery.SchemaField("service_type", "STRING"),
        bigquery.SchemaField("issue_area", "STRING"),
        bigquery.SchemaField("main_topic", "STRING"),
        bigquery.SchemaField("customer_stage", "STRING"),
        bigquery.SchemaField("touchpoint", "STRING"),
        bigquery.SchemaField("sentiment", "STRING"),
        bigquery.SchemaField("severity", "STRING"),
        bigquery.SchemaField("action_recommended", "STRING"),
        bigquery.SchemaField("confidence_score", "FLOAT64"),
        bigquery.SchemaField("objection_detected", "STRING"),
        bigquery.SchemaField("motivator_detected", "STRING"),
        bigquery.SchemaField("frustration_detected", "STRING"),
        bigquery.SchemaField("customer_language_phrase", "STRING"),
        bigquery.SchemaField("classified_at", "TIMESTAMP"),
        bigquery.SchemaField("model_version", "STRING"),
    ]
    job_config = bigquery.LoadJobConfig(schema=schema, write_disposition="WRITE_TRUNCATE")
    client.load_table_from_json(updates, temp_table, job_config=job_config).result()

    target = f"`{store.project}.{store.dataset}.core_feedback_master`"
    staging = f"`{temp_table}`"
    create_or_replace_sql = f"""
    CREATE OR REPLACE TABLE {target}
    PARTITION BY review_date
    CLUSTER BY brand, main_topic, severity
    AS
    SELECT
      f.feedback_id,
      f.import_run_id,
      f.raw_id,
      f.source,
      f.source_record_id,
      f.brand,
      f.company_group,
      f.location_name,
      f.province,
      f.city,
      f.latitude,
      f.longitude,
      COALESCE(s.touchpoint, f.touchpoint) AS touchpoint,
      f.review_date,
      f.review_timestamp,
      f.rating,
      f.review_title,
      f.review_text,
      f.clean_text,
      f.language,
      f.text_length,
      f.source_url,
      f.imported_at,
      f.author_has_multiple_reviews,
      f.has_owner_response,
      f.owner_response_text,
      COALESCE(s.service_type, f.service_type) AS service_type,
      COALESCE(s.issue_area, f.issue_area) AS issue_area,
      COALESCE(s.main_topic, f.main_topic) AS main_topic,
      COALESCE(s.customer_stage, f.customer_stage) AS customer_stage,
      COALESCE(s.sentiment, f.sentiment) AS sentiment,
      COALESCE(s.severity, f.severity) AS severity,
      COALESCE(s.action_recommended, f.action_recommended) AS action_recommended,
      COALESCE(s.confidence_score, f.confidence_score) AS confidence_score,
      COALESCE(s.objection_detected, f.objection_detected) AS objection_detected,
      COALESCE(s.motivator_detected, f.motivator_detected) AS motivator_detected,
      COALESCE(s.frustration_detected, f.frustration_detected) AS frustration_detected,
      COALESCE(s.customer_language_phrase, f.customer_language_phrase) AS customer_language_phrase,
      f.repeated_theme,
      f.cluster_id,
      f.impact_score,
      f.priority_rank,
      COALESCE(s.classified_at, f.classified_at) AS classified_at,
      COALESCE(s.model_version, f.model_version) AS model_version
    FROM {target} f
    LEFT JOIN {staging} s USING (feedback_id)
    """
    client.query(create_or_replace_sql).result()
    client.delete_table(temp_table, not_found_ok=True)
    return len(updates)


def run(limit: int | None = None, brand: str | None = None,
        dry_run: bool = False) -> dict:
    s = get_settings()
    classifier = build_classifier()
    batch_size = s.classify_batch_size

    log.info("[classify_batch] mode=%s brand=%s limit=%s batch=%d",
             "vertex" if s.use_vertex else "offline",
             brand or "all", limit, batch_size)

    t0 = time.time()

    if s.use_bigquery:
        rows = _load_bq_unclassified(limit, brand)
    else:
        rows = _load_local_unclassified(limit, brand)

    log.info("[classify_batch] %d rows pending classification", len(rows))

    if dry_run:
        log.info("[classify_batch] dry-run: skipping classification")
        return {"pending": len(rows), "classified": 0, "seconds": 0.0}

    updates_by_id: dict[str, dict] = {}
    updates_list: list[dict] = []

    def _classify_one(r: dict) -> dict | None:
        """Worker: classify one row, return update dict or None on failure."""
        try:
            classification = classifier.classify(
                text=r.get("review_text") or r.get("clean_text") or "",
                rating=r.get("rating"),
                brand=r.get("brand") or "",
                source=r.get("source") or "",
                location_name=r.get("location_name") or "",
                city=r.get("city") or "",
                province=r.get("province") or "",
                review_date=str(r.get("review_date") or ""),
                owner_response_text=r.get("owner_response_text") or "",
            )
        except Exception as e:
            log.warning("[classify_batch] classify failed for %s: %s",
                        r.get("feedback_id"), e)
            return None

        return {
            "feedback_id": r["feedback_id"],
            "service_type": classification.service_type,
            "issue_area": classification.issue_area,
            "main_topic": classification.main_topic,
            "customer_stage": classification.customer_stage,
            "touchpoint": classification.touchpoint,
            "sentiment": classification.sentiment,
            "severity": classification.severity,
            "action_recommended": classification.action_recommended,
            "confidence_score": classification.confidence_score,
            "objection_detected": classification.objection_detected,
            "motivator_detected": classification.motivator_detected,
            "frustration_detected": classification.frustration_detected,
            "customer_language_phrase": classification.customer_language_phrase,
            "classified_at": datetime.now(timezone.utc).isoformat(),
            "model_version": getattr(classifier, "model_version", "unknown"),
        }

    total = len(rows)
    log.info("[classify_batch] launching ThreadPoolExecutor workers=%d total=%d",
             _CLASSIFY_WORKERS, total)

    t_last = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=_CLASSIFY_WORKERS) as ex:
        futures = {ex.submit(_classify_one, r): r for r in rows}
        for fut in as_completed(futures):
            done += 1
            upd = fut.result()
            if upd is not None:
                updates_by_id[upd["feedback_id"]] = upd
                updates_list.append(upd)

            if done % _PROGRESS_EVERY == 0 or done == total:
                dt = time.time() - t_last
                rate = _PROGRESS_EVERY / dt if dt > 0 else 0.0
                eta_s = (total - done) / rate if rate > 0 else 0.0
                log.info("[classify_batch] progress %d/%d (%.1f%%) ok=%d rate=%.1f rps eta=%.0fs",
                         done, total, 100.0 * done / total, len(updates_list),
                         rate, eta_s)
                t_last = time.time()

    # Persist
    if s.use_bigquery:
        persisted = _persist_bq(updates_list)
    else:
        from ..storage.local_store import LocalStore  # type: ignore
        store = get_store()
        assert isinstance(store, LocalStore)
        all_rows = store._read_all(store.core_path)  # type: ignore[attr-defined]
        persisted = _persist_local(all_rows, updates_by_id)

    elapsed = round(time.time() - t0, 2)
    log.info("[classify_batch] classified=%d persisted=%d elapsed=%.2fs",
             len(updates_list), persisted, elapsed)
    return {"pending": len(rows), "classified": len(updates_list),
            "persisted": persisted, "seconds": elapsed}


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="Max rows to classify")
    ap.add_argument("--brand", default=None, help="Filter by brand")
    ap.add_argument("--dry-run", action="store_true", help="Count candidates and exit")
    args = ap.parse_args()
    print(run(limit=args.limit, brand=args.brand, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
