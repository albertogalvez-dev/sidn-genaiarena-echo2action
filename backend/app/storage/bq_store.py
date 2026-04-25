"""BigQuery-backed Store. Used when USE_BIGQUERY=true and credentials exist.

Aligned with the §4 schema of the MVP plan (dataset `feedback2action_granada`).
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from typing import Any

from google.api_core.exceptions import BadRequest

from ..models import (
    ChatMessage,
    ChatSession,
    CoreFeedback,
    InsightCluster,
    RawFeedback,
    RecommendedAction,
)
from ..settings import get_settings
from .base import Store


log = logging.getLogger(__name__)


def _tbl(project: str, dataset: str, name: str) -> str:
    return f"{project}.{dataset}.{name}"


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


class BigQueryStore(Store):
    def __init__(self) -> None:
        from google.cloud import bigquery  # type: ignore

        self.bigquery = bigquery
        s = get_settings()
        self.project = s.project_id
        self.dataset = s.dataset
        self.client = bigquery.Client(project=self.project, location=s.location)

    # ---- raw & core --------------------------------------------------------
    def insert_raw_batch(self, run_id: str, items: list[RawFeedback]) -> int:
        if not items:
            return 0
        rows = []
        now = datetime.now(timezone.utc).isoformat()
        for i in items:
            d = i.model_dump(mode="json")
            rows.append({
                "raw_id": f"{i.source}:{i.source_record_id}" if i.source_record_id else run_id,
                "import_run_id": run_id,
                "source": i.source,
                "brand": i.brand,
                "source_record_id": i.source_record_id,
                "location_name": i.location_name,
                "source_url": i.source_url,
                "raw_payload_json": json.dumps(d, default=str, ensure_ascii=False),
                "ingested_at": now,
            })
        errors = self.client.insert_rows_json(_tbl(self.project, self.dataset, "raw_feedback"), rows)
        if errors:
            raise RuntimeError(f"insert_raw_batch errors: {errors[:3]}")
        return len(rows)

    def insert_core_batch(self, items: list[CoreFeedback]) -> int:
        if not items:
            return 0
        rows = []
        for i in items:
            d = i.model_dump(mode="json")
            # BQ expects plain dict; normalize types
            d["review_date"] = _iso(i.review_date)
            d["review_timestamp"] = _iso(i.review_timestamp)
            d["imported_at"] = _iso(i.imported_at)
            d["classified_at"] = _iso(i.classified_at)
            rows.append(d)
        errors = self.client.insert_rows_json(
            _tbl(self.project, self.dataset, "core_feedback_master"), rows,
        )
        if errors:
            raise RuntimeError(f"insert_core_batch errors: {errors[:3]}")
        return len(rows)

    def search_feedback(self, brand=None, source=None, sentiment=None, severity=None,
                        store_id=None, q=None, limit=100, offset=0):
        """Filtered + paginated search over core_feedback_master.

        Decision: the MVP does NOT keep a separate `stores` table in BQ. The
        `store_id` filter is interpreted as an exact match on `location_name`
        (the UI currently builds store_id = location_name for BQ-backed
        listings; the LocalStore resolves synthetic ids via stores_granada.jsonl).
        """
        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))

        where: list[str] = []
        params: list[Any] = []
        if brand:
            where.append("brand = @brand")
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        if source:
            where.append("source = @source")
            params.append(self.bigquery.ScalarQueryParameter("source", "STRING", source))
        if sentiment:
            where.append("sentiment = @sentiment")
            params.append(self.bigquery.ScalarQueryParameter("sentiment", "STRING", sentiment))
        if severity:
            where.append("severity = @severity")
            params.append(self.bigquery.ScalarQueryParameter("severity", "STRING", severity))
        if store_id:
            where.append("LOWER(location_name) = LOWER(@store_id)")
            params.append(self.bigquery.ScalarQueryParameter("store_id", "STRING", store_id))
        if q:
            where.append(
                "(LOWER(COALESCE(clean_text,'')) LIKE LOWER(CONCAT('%', @q, '%'))"
                " OR LOWER(COALESCE(review_text,'')) LIKE LOWER(CONCAT('%', @q, '%'))"
                " OR LOWER(COALESCE(location_name,'')) LIKE LOWER(CONCAT('%', @q, '%')))"
            )
            params.append(self.bigquery.ScalarQueryParameter("q", "STRING", q))

        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        tbl = _tbl(self.project, self.dataset, "core_feedback_master")
        # Single round-trip: page + total via window COUNT.
        sql = f"""
        SELECT *, COUNT(*) OVER() AS _total_count
        FROM `{tbl}`
        {where_sql}
        ORDER BY review_timestamp DESC
        LIMIT {int(limit)} OFFSET {int(offset)}
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        rows = list(job.result())
        total = int(rows[0]["_total_count"]) if rows else 0

        if not rows:
            # We still need a total when the page is empty but other pages exist.
            count_sql = f"SELECT COUNT(*) AS n FROM `{tbl}` {where_sql}"
            cjob = self.client.query(
                count_sql,
                job_config=self.bigquery.QueryJobConfig(query_parameters=params),
            )
            for r in cjob.result():
                total = int(r["n"])
                break

        out: list[CoreFeedback] = []
        for r in rows:
            d = {k: v for k, v in r.items() if k != "_total_count"}
            try:
                out.append(CoreFeedback.model_validate(d))
            except Exception as e:
                log.warning("search_feedback: row failed validation: %s", e)
        return out, total

    def list_core(self, brand=None, since=None, limit=500):
        params = []
        where = []
        if brand:
            where.append("brand = @brand")
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        if since:
            where.append("review_date >= @since")
            params.append(self.bigquery.ScalarQueryParameter("since", "DATE", since.isoformat()))
        sql = f"""
        SELECT *
        FROM `{_tbl(self.project, self.dataset, 'core_feedback_master')}`
        {"WHERE " + " AND ".join(where) if where else ""}
        ORDER BY review_timestamp DESC
        LIMIT {int(limit)}
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        out: list[CoreFeedback] = []
        for r in job.result():
            d = dict(r.items())
            try:
                out.append(CoreFeedback.model_validate(d))
            except Exception as e:
                log.warning("list_core: row failed validation: %s", e)
        return out

    # ---- clusters & actions -----------------------------------------------
    def upsert_cluster(self, cluster: InsightCluster) -> None:
        d = cluster.model_dump(mode="json")
        sql = f"""
        MERGE `{_tbl(self.project, self.dataset, 'insight_clusters')}` T
        USING (SELECT @cluster_id AS cluster_id) S
        ON T.cluster_id = S.cluster_id
        WHEN MATCHED THEN UPDATE SET
          brand=@brand, service_type=@service_type, issue_area=@issue_area,
          main_topic=@main_topic, customer_stage=@customer_stage,
          cluster_label=@cluster_label, review_count=@review_count,
          avg_rating=@avg_rating, avg_severity_score=@avg_severity_score,
          impact_score=@impact_score, priority_rank=@priority_rank,
          evidence_example_ids=@evidence_example_ids,
          created_at=@created_at, model_version=@model_version
        WHEN NOT MATCHED THEN INSERT (cluster_id, brand, service_type, issue_area,
          main_topic, customer_stage, cluster_label, review_count, avg_rating,
          avg_severity_score, impact_score, priority_rank, evidence_example_ids,
          created_at, model_version)
        VALUES (@cluster_id, @brand, @service_type, @issue_area, @main_topic,
          @customer_stage, @cluster_label, @review_count, @avg_rating,
          @avg_severity_score, @impact_score, @priority_rank,
          @evidence_example_ids, @created_at, @model_version)
        """
        params = [
            self.bigquery.ScalarQueryParameter("cluster_id", "STRING", cluster.cluster_id),
            self.bigquery.ScalarQueryParameter("brand", "STRING", cluster.brand),
            self.bigquery.ScalarQueryParameter("service_type", "STRING", cluster.service_type),
            self.bigquery.ScalarQueryParameter("issue_area", "STRING", cluster.issue_area),
            self.bigquery.ScalarQueryParameter("main_topic", "STRING", cluster.main_topic),
            self.bigquery.ScalarQueryParameter("customer_stage", "STRING", cluster.customer_stage),
            self.bigquery.ScalarQueryParameter("cluster_label", "STRING", cluster.cluster_label),
            self.bigquery.ScalarQueryParameter("review_count", "INT64", cluster.review_count),
            self.bigquery.ScalarQueryParameter("avg_rating", "FLOAT64", cluster.avg_rating),
            self.bigquery.ScalarQueryParameter("avg_severity_score", "FLOAT64", cluster.avg_severity_score),
            self.bigquery.ScalarQueryParameter("impact_score", "FLOAT64", cluster.impact_score),
            self.bigquery.ScalarQueryParameter("priority_rank", "INT64", cluster.priority_rank),
            self.bigquery.ArrayQueryParameter("evidence_example_ids", "STRING", cluster.evidence_example_ids),
            self.bigquery.ScalarQueryParameter("created_at", "TIMESTAMP", cluster.created_at.isoformat()),
            self.bigquery.ScalarQueryParameter("model_version", "STRING", cluster.model_version),
        ]
        self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params)).result()

    def list_clusters(self, brand=None, limit=50) -> list[InsightCluster]:
        params = []
        where = ""
        if brand:
            where = "WHERE brand = @brand"
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'insight_clusters')}`
        {where}
        ORDER BY impact_score DESC, review_count DESC
        LIMIT {int(limit)}
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        out: list[InsightCluster] = []
        for r in job.result():
            try:
                out.append(InsightCluster.model_validate(dict(r.items())))
            except Exception as e:
                log.warning("list_clusters: row failed: %s", e)
        return out

    def get_cluster(self, cluster_id):
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'insight_clusters')}`
        WHERE cluster_id = @cid LIMIT 1
        """
        params = [self.bigquery.ScalarQueryParameter("cid", "STRING", cluster_id)]
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        rows = list(job.result())
        return InsightCluster.model_validate(dict(rows[0].items())) if rows else None

    def upsert_action(self, action: RecommendedAction) -> None:
        d = action.model_dump(mode="json")
        errors = self.client.insert_rows_json(
            _tbl(self.project, self.dataset, "recommended_actions"), [d],
        )
        if errors:
            raise RuntimeError(f"upsert_action errors: {errors[:3]}")

    def list_actions(self, brand=None, status=None, cluster_id=None, limit=200):
        where = []
        params = []
        if brand:
            where.append("brand = @brand"); params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        if status:
            where.append("status = @status"); params.append(self.bigquery.ScalarQueryParameter("status", "STRING", status))
        if cluster_id:
            where.append("cluster_id = @cid"); params.append(self.bigquery.ScalarQueryParameter("cid", "STRING", cluster_id))
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'recommended_actions')}`
        {"WHERE " + " AND ".join(where) if where else ""}
        ORDER BY priority_rank ASC, created_at DESC
        LIMIT {int(limit)}
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        out: list[RecommendedAction] = []
        for r in job.result():
            try:
                out.append(RecommendedAction.model_validate(dict(r.items())))
            except Exception as e:
                log.warning("list_actions: row failed: %s", e)
        return out

    # ---- assistant memory --------------------------------------------------
    def create_session(self, session: ChatSession) -> None:
        d = session.model_dump(mode="json")
        d["metadata_json"] = json.dumps(d.pop("metadata", {}) or {}, ensure_ascii=False)
        errors = self.client.insert_rows_json(
            _tbl(self.project, self.dataset, "chat_sessions"), [d],
        )
        if errors:
            raise RuntimeError(f"create_session errors: {errors[:3]}")

    def get_session(self, session_id):
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'chat_sessions')}`
        WHERE session_id = @sid LIMIT 1
        """
        params = [self.bigquery.ScalarQueryParameter("sid", "STRING", session_id)]
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        rows = list(job.result())
        if not rows:
            return None
        r = dict(rows[0].items())
        meta = r.pop("metadata_json", None)
        r["metadata"] = json.loads(meta) if meta else {}
        return ChatSession.model_validate(r)

    def touch_session(self, session_id, summary=None):
        sql = f"""
        UPDATE `{_tbl(self.project, self.dataset, 'chat_sessions')}`
        SET last_active_at = CURRENT_TIMESTAMP(),
            message_count  = message_count + 1
            {", summary = @summary" if summary is not None else ""}
        WHERE session_id = @sid
        """
        params = [self.bigquery.ScalarQueryParameter("sid", "STRING", session_id)]
        if summary is not None:
            params.append(self.bigquery.ScalarQueryParameter("summary", "STRING", summary))
        try:
            self.client.query(
                sql,
                job_config=self.bigquery.QueryJobConfig(query_parameters=params),
            ).result()
        except BadRequest as exc:
            msg = str(exc)
            if "streaming buffer" in msg and "chat_sessions" in msg:
                log.warning(
                    "touch_session skipped for %s: chat_sessions row still in streaming buffer",
                    session_id,
                )
                return
            raise

    def append_message(self, msg: ChatMessage) -> None:
        d = msg.model_dump(mode="json")
        errors = self.client.insert_rows_json(
            _tbl(self.project, self.dataset, "chat_messages"), [d],
        )
        if errors:
            raise RuntimeError(f"append_message errors: {errors[:3]}")

    def list_messages(self, session_id, limit=50):
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'chat_messages')}`
        WHERE session_id = @sid
        ORDER BY created_at ASC
        LIMIT {int(limit)}
        """
        params = [self.bigquery.ScalarQueryParameter("sid", "STRING", session_id)]
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        out: list[ChatMessage] = []
        for r in job.result():
            try:
                out.append(ChatMessage.model_validate(dict(r.items())))
            except Exception as e:
                log.warning("list_messages: row failed: %s", e)
        return out

    # ---- aggregates --------------------------------------------------------
    def brand_pulse(self, brand=None, days=30):
        params = [self.bigquery.ScalarQueryParameter("days", "INT64", days)]
        where = "review_date >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)"
        if brand:
            where += " AND brand = @brand"
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        sql = f"""
        SELECT brand, review_date AS day,
               COUNT(*) AS n_feedback,
               AVG(rating) AS avg_rating,
               SAFE_DIVIDE(COUNTIF(sentiment='negative'), COUNT(*)) AS pct_negative,
               SAFE_DIVIDE(COUNTIF(sentiment='positive'), COUNT(*)) AS pct_positive,
               SAFE_DIVIDE(COUNTIF(sentiment='neutral'),  COUNT(*)) AS pct_neutral
        FROM `{_tbl(self.project, self.dataset, 'core_feedback_master')}`
        WHERE {where}
        GROUP BY brand, day
        ORDER BY day
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        return [dict(r.items()) for r in job.result()]

    def touchpoint_heat(self, brand=None):
        params = []
        where = ""
        if brand:
            where = "WHERE brand = @brand"
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        sql = f"""
        SELECT brand, touchpoint, main_topic,
               COUNT(*) AS n,
               SAFE_DIVIDE(COUNTIF(sentiment='negative'), COUNT(*)) AS pct_negative,
               AVG(rating) AS avg_rating
        FROM `{_tbl(self.project, self.dataset, 'core_feedback_master')}`
        {where}
        GROUP BY brand, touchpoint, main_topic
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        return [dict(r.items()) for r in job.result()]

    def cluster_leaderboard(self, brand=None, limit=10):
        params = []
        where = ""
        if brand:
            where = "WHERE brand = @brand"
            params.append(self.bigquery.ScalarQueryParameter("brand", "STRING", brand))
        sql = f"""
        SELECT * FROM `{_tbl(self.project, self.dataset, 'v_clusters_ranked')}` {where}
        ORDER BY impact_score DESC
        LIMIT {int(limit)}
        """
        job = self.client.query(sql, job_config=self.bigquery.QueryJobConfig(query_parameters=params))
        return [dict(r.items()) for r in job.result()]
