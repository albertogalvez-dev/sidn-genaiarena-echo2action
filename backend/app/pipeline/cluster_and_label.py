"""Build `insight_clusters` from `core_feedback_master`.

Steps (per §5.3 / §4.4 of the plan):

1. SQL group-by over classified rows -> rows with >=5 members become a cluster.
2. `impact_score` = log(n+1) * avg_severity * max(0, global_avg_rating - avg_rating).
3. For each cluster, pick 3 evidence feedback_ids (the lowest-rating,
   highest-severity examples).
4. Ask Vertex to generate a human-readable `cluster_label` in Spanish.
   Fall back to a deterministic template in offline mode.
5. Upsert into `insight_clusters` and set `priority_rank` by impact_score DESC.

Usage:
    python -m app.pipeline.cluster_and_label --min-size 5 --top-label 50
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import time
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any

from ..models import InsightCluster
from ..settings import get_settings
from ..storage import get_store


log = logging.getLogger(__name__)


_SEVERITY_TO_SCORE = {"low": 1.0, "medium": 2.0, "high": 3.0, "critical": 4.0}


def _impact_score(review_count: int, avg_severity: float, avg_rating: float | None,
                  global_avg_rating: float) -> float:
    delta = max(0.0, global_avg_rating - (avg_rating or global_avg_rating))
    return round(math.log(review_count + 1) * avg_severity * delta, 3)


def _load_classified_local() -> list[dict]:
    from ..storage.local_store import LocalStore  # type: ignore
    store = get_store()
    assert isinstance(store, LocalStore)
    rows = store._read_all(store.core_path)  # type: ignore[attr-defined]
    return [r for r in rows if r.get("main_topic") and r.get("severity")]


def _load_classified_bq() -> list[dict]:
    store = get_store()
    client = store.client  # type: ignore[attr-defined]
    sql = f"""
    SELECT feedback_id, brand, service_type, issue_area, main_topic,
           customer_stage, severity, rating, review_text, review_date,
           location_name
    FROM `{store.project}.{store.dataset}.core_feedback_master`
    WHERE main_topic IS NOT NULL AND severity IS NOT NULL
    """
    return [dict(r.items()) for r in client.query(sql).result()]


def _group(rows: list[dict]) -> dict[tuple, list[dict]]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        key = (
            r.get("brand"),
            r.get("service_type") or "general",
            r.get("issue_area") or "support",
            r.get("main_topic"),
            r.get("customer_stage") or "daily_use",
        )
        groups[key].append(r)
    return groups


def _pick_evidence(members: list[dict]) -> list[str]:
    """Pick 3 representative feedback_ids: lowest rating, longest text."""
    sorted_members = sorted(
        members,
        key=lambda m: (
            int(m.get("rating") or 5),
            -len(m.get("review_text") or ""),
        ),
    )
    seen = set()
    out: list[str] = []
    for m in sorted_members:
        fid = m.get("feedback_id")
        if fid and fid not in seen:
            out.append(fid)
            seen.add(fid)
        if len(out) >= 3:
            break
    return out


def _default_label(*, brand: str, main_topic: str, customer_stage: str) -> str:
    topic_map = {
        "unexpected_charge": "Cargos inesperados en factura",
        "billing_error": "Errores de facturación",
        "misleading_offer": "Oferta comercial engañosa",
        "outage": "Caídas de servicio",
        "poor_coverage": "Cobertura insuficiente",
        "slow_speed": "Velocidad de internet insuficiente",
        "long_wait": "Tiempos de espera excesivos",
        "not_resolved": "Incidencias sin resolver",
        "bad_attention": "Mala atención al cliente",
        "installation_delay": "Retrasos en instalación",
        "installation_issue": "Problemas de instalación",
        "portability_issue": "Problemas con la portabilidad",
        "login_issue": "Problemas de acceso a la app",
        "app_issue": "Errores recurrentes en la app",
        "good_attention": "Buena atención en tienda",
        "good_price": "Precio percibido como competitivo",
    }
    stage_map = {
        "onboarding": "onboarding",
        "acquisition": "captación",
        "cancellation": "baja",
        "renewal": "renovación",
        "post_resolution": "tras reclamación",
        "support": "soporte",
        "daily_use": "uso diario",
    }
    topic_es = topic_map.get(main_topic, main_topic or "patrón")
    stage_es = stage_map.get(customer_stage or "", customer_stage or "")
    return f"{topic_es} en {brand} ({stage_es})" if stage_es else f"{topic_es} en {brand}"


class _LabelGenerator:
    """Small Vertex wrapper to produce spanish cluster_label with evidence.

    Falls back to deterministic template if Vertex is not configured.
    """

    def __init__(self) -> None:
        s = get_settings()
        self.model = None
        self.model_version = "label-rule-v1"
        if s.use_vertex:
            try:
                import vertexai  # type: ignore
                from vertexai.generative_models import GenerativeModel  # type: ignore
                vertexai.init(project=s.project_id, location=s.vertex_location)
                self.model = GenerativeModel(
                    s.llm_model,
                    system_instruction=(
                        "Eres analista CX telco. Resume en español un cluster de "
                        "reseñas reales en una frase corta (<12 palabras), natural, "
                        "sin jerga y fiel al lenguaje de los clientes."
                    ),
                )
                self.model_version = s.llm_model
                log.info("[label] using Vertex model %s", s.llm_model)
            except Exception as e:
                log.warning("[label] Vertex unavailable (%s); using template labels.", e)
                self.model = None

    def label(self, *, brand: str, main_topic: str, customer_stage: str,
              evidence_texts: list[str]) -> str:
        fallback = _default_label(brand=brand, main_topic=main_topic,
                                  customer_stage=customer_stage)
        if self.model is None:
            return fallback

        joined = "\n".join(f"- {e[:280]}" for e in evidence_texts[:3])
        prompt = (
            f"Marca: {brand}\n"
            f"Tema: {main_topic}\n"
            f"Etapa del cliente: {customer_stage}\n"
            f"Reseñas verbatim:\n{joined}\n\n"
            "Devuelve SOLO la frase etiqueta, sin comillas, sin prefijos."
        )
        try:
            resp = self.model.generate_content(
                prompt, generation_config={"temperature": 0.2, "max_output_tokens": 60}
            )
            text = (resp.text or "").strip().splitlines()[0].strip(' "\'.')
            return text[:140] or fallback
        except Exception as e:
            log.warning("[label] Vertex call failed: %s — using template.", e)
            return fallback


def run(min_size: int = 5, top_label: int | None = None,
        window_days: int = 365) -> dict:
    s = get_settings()
    store = get_store()
    labeler = _LabelGenerator()

    log.info("[cluster] loading classified rows...")
    rows = _load_classified_bq() if s.use_bigquery else _load_classified_local()
    log.info("[cluster] %d classified rows available", len(rows))
    if not rows:
        return {"clusters": 0, "note": "no classified rows"}

    ratings = [float(r["rating"]) for r in rows if r.get("rating") is not None]
    global_avg_rating = round(mean(ratings), 2) if ratings else 3.5
    log.info("[cluster] global_avg_rating=%.2f", global_avg_rating)

    groups = _group(rows)
    log.info("[cluster] %d candidate groups", len(groups))

    # First pass: score and keep those >= min_size
    scored: list[tuple[float, tuple, list[dict]]] = []
    for key, members in groups.items():
        if len(members) < min_size:
            continue
        severities = [_SEVERITY_TO_SCORE.get(m.get("severity") or "low", 1.0) for m in members]
        ratings = [float(m["rating"]) for m in members if m.get("rating") is not None]
        avg_sev = round(mean(severities), 3)
        avg_rating = round(mean(ratings), 2) if ratings else None
        score = _impact_score(len(members), avg_sev, avg_rating, global_avg_rating)
        scored.append((score, key, members))

    scored.sort(key=lambda x: x[0], reverse=True)
    log.info("[cluster] %d clusters pass min_size=%d", len(scored), min_size)

    built: list[InsightCluster] = []
    label_budget = top_label if top_label is not None else len(scored)

    now = datetime.now(timezone.utc)
    for rank, (score, key, members) in enumerate(scored, start=1):
        brand, service_type, issue_area, main_topic, customer_stage = key
        severities = [_SEVERITY_TO_SCORE.get(m.get("severity") or "low", 1.0) for m in members]
        ratings = [float(m["rating"]) for m in members if m.get("rating") is not None]
        avg_sev = round(mean(severities), 3)
        avg_rating = round(mean(ratings), 2) if ratings else None

        evidence_ids = _pick_evidence(members)
        evidence_texts = [
            (m.get("review_text") or "")
            for m in members if m.get("feedback_id") in set(evidence_ids)
        ]

        if rank <= label_budget:
            label = labeler.label(brand=brand, main_topic=main_topic,
                                  customer_stage=customer_stage,
                                  evidence_texts=evidence_texts)
        else:
            label = _default_label(brand=brand, main_topic=main_topic,
                                   customer_stage=customer_stage)

        cluster_id = f"c-{brand}-{main_topic}-{customer_stage}".lower()
        cluster = InsightCluster(
            cluster_id=cluster_id,
            brand=brand,
            service_type=service_type,
            issue_area=issue_area,
            main_topic=main_topic,
            customer_stage=customer_stage,
            cluster_label=label,
            review_count=len(members),
            avg_rating=avg_rating,
            avg_severity_score=avg_sev,
            impact_score=score,
            priority_rank=rank,
            evidence_example_ids=evidence_ids,
            created_at=now,
            model_version=labeler.model_version,
        )
        store.upsert_cluster(cluster)
        built.append(cluster)
        if rank % 10 == 0:
            log.info("[cluster] upserted %d/%d", rank, len(scored))

    log.info("[cluster] done: %d clusters upserted", len(built))
    return {"clusters": len(built), "global_avg_rating": global_avg_rating}


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-size", type=int, default=5)
    ap.add_argument("--top-label", type=int, default=50,
                    help="How many clusters to relabel with Vertex (cost cap)")
    ap.add_argument("--window-days", type=int, default=365)
    args = ap.parse_args()
    print(run(min_size=args.min_size, top_label=args.top_label,
              window_days=args.window_days))


if __name__ == "__main__":
    main()
