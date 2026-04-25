"""Generate recommended actions (FAQ, copy, ad hook, CX rec, ...) per cluster.

For each of the top-N clusters (by impact_score), ask Vertex to produce a
JSON payload with 4 base actions + optional `public_reply` and `ab_test`.
Inserts rows into `recommended_actions` with `status='new'`.

Usage:
    python -m app.pipeline.generate_actions --top 20
"""
from __future__ import annotations

import argparse
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from ..models import InsightCluster, RecommendedAction
from ..settings import get_settings
from ..storage import get_store


log = logging.getLogger(__name__)


SYSTEM_PROMPT = """Eres un estratega de marketing y CX en telco español.
Recibes un cluster de reseñas agrupadas por problema recurrente de clientes de MasOrange.
Tu trabajo es devolver un JSON con acciones concretas listas para marketing, CX o retail.
Cada acción debe ir con su owner, evidencia y "why_now".
Nunca inventes datos que no estén en la evidencia. Usa el lenguaje real del cliente.
"""


USER_PROMPT_TEMPLATE = """Cluster:
- Marca: {brand}
- Tema: {cluster_label}
- Volumen: {review_count} reseñas en {window} meses
- Rating medio del cluster: {avg_rating}
- Severidad media: {avg_severity_score}
- Touchpoint: {touchpoint}
- Momento del cliente: {customer_stage}

Evidencia (reseñas verbatim):
1. "{evidence_1}"
2. "{evidence_2}"
3. "{evidence_3}"

Devuelve un JSON con 4 acciones, una por cada action_type:
- faq: {{title, generated_content (pregunta + respuesta), owner}}
- copy_improvement: {{title, generated_content (nuevo texto sugerido), owner}}
- ad_hook: {{title, generated_content (frase corta < 80 chars), owner}}
- cx_recommendation: {{title, description, owner, why_now, expected_impact}}

Si la severidad es critical o alta y no hay respuesta del propietario,
añade también:
- public_reply: {{title, generated_content (respuesta pública empática)}}

Si hay clara hipótesis comercial testeable, añade:
- ab_test: {{title, generated_content (hipótesis + variante A vs B)}}

Owners posibles: marketing, CX, retail, soporte, producto.
"""


# Vertex 1.74 exige types en MAYÚSCULAS (OpenAPI-Schema). Pasar "object"
# lowercase dispara KeyError('object') silenciosamente y cae a template.
ACTIONS_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "faq": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "generated_content": {"type": "STRING"},
                "owner": {"type": "STRING"},
            },
            "required": ["title", "generated_content", "owner"],
        },
        "copy_improvement": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "generated_content": {"type": "STRING"},
                "owner": {"type": "STRING"},
            },
            "required": ["title", "generated_content", "owner"],
        },
        "ad_hook": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "generated_content": {"type": "STRING"},
                "owner": {"type": "STRING"},
            },
            "required": ["title", "generated_content", "owner"],
        },
        "cx_recommendation": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "description": {"type": "STRING"},
                "owner": {"type": "STRING"},
                "why_now": {"type": "STRING"},
                "expected_impact": {"type": "STRING"},
            },
            "required": ["title", "description", "owner"],
        },
        "public_reply": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "generated_content": {"type": "STRING"},
            },
        },
        "ab_test": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "generated_content": {"type": "STRING"},
            },
        },
    },
    "required": ["faq", "copy_improvement", "ad_hook", "cx_recommendation"],
}


_OWNER_NORMALIZE = {
    "marketing": "marketing",
    "cx": "CX",
    "customer experience": "CX",
    "atencion al cliente": "CX",
    "atención al cliente": "CX",
    "retail": "retail",
    "tienda": "retail",
    "soporte": "soporte",
    "support": "soporte",
    "producto": "producto",
    "product": "producto",
}


def _normalize_owner(owner: str | None) -> str:
    if not owner:
        return "CX"
    return _OWNER_NORMALIZE.get(owner.strip().lower(), "CX")


class _ActionGenerator:
    """Thin Vertex wrapper. Falls back to a deterministic template in offline mode."""

    def __init__(self) -> None:
        s = get_settings()
        self.settings = s
        self.model = None
        self.model_version = "action-rule-v1"
        self._gen_config = None
        if s.use_vertex:
            try:
                import vertexai  # type: ignore
                from vertexai.generative_models import GenerationConfig, GenerativeModel  # type: ignore
                vertexai.init(project=s.project_id, location=s.vertex_location)
                self.model = GenerativeModel(s.llm_model, system_instruction=SYSTEM_PROMPT)
                self.model_version = s.llm_model
                # GenerationConfig objeto (dict es silenciosamente ignorado por
                # algunas keys en Vertex SDK 1.74). 2048 tokens hold holgado
                # para FAQ + copy + ad_hook + cx_reco + opcional public_reply.
                self._gen_config = GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=2048,
                    response_mime_type="application/json",
                    response_schema=ACTIONS_RESPONSE_SCHEMA,
                )
                log.info("[actions] using Vertex model %s", s.llm_model)
            except Exception as e:
                log.warning("[actions] Vertex unavailable (%s); using templates.", e)
                self.model = None

    def generate(self, *, cluster: InsightCluster, evidence_texts: list[str],
                 include_public_reply: bool) -> dict[str, Any]:
        if self.model is None:
            return self._fallback(cluster=cluster,
                                  include_public_reply=include_public_reply)

        e1 = (evidence_texts[0] if len(evidence_texts) > 0 else "")[:500]
        e2 = (evidence_texts[1] if len(evidence_texts) > 1 else "")[:500]
        e3 = (evidence_texts[2] if len(evidence_texts) > 2 else "")[:500]
        prompt = USER_PROMPT_TEMPLATE.format(
            brand=cluster.brand,
            cluster_label=cluster.cluster_label,
            review_count=cluster.review_count,
            window=12,
            avg_rating=cluster.avg_rating if cluster.avg_rating is not None else "-",
            avg_severity_score=cluster.avg_severity_score or "-",
            touchpoint=(cluster.customer_stage or "-"),  # touchpoint inferred in the cluster itself
            customer_stage=cluster.customer_stage or "-",
            evidence_1=e1, evidence_2=e2, evidence_3=e3,
        )
        try:
            resp = self.model.generate_content(
                prompt,
                generation_config=self._gen_config,
            )
            payload = json.loads(resp.text)
            return payload
        except Exception as e:
            log.warning("[actions] Vertex call failed (%s): falling back to template.", e)
            return self._fallback(cluster=cluster,
                                  include_public_reply=include_public_reply)

    def _fallback(self, *, cluster: InsightCluster,
                  include_public_reply: bool) -> dict[str, Any]:
        brand = cluster.brand
        topic = cluster.main_topic or "general"
        label = cluster.cluster_label or topic

        faq = {
            "title": f"FAQ sobre {label}",
            "generated_content": (
                f"**¿Qué hago si {label.lower()}?**\n"
                f"Si detectas {label.lower()} en {brand}, contacta con nuestro equipo "
                f"de atención: revisaremos tu caso y te daremos una solución en menos de 48h. "
                f"Además puedes consultar los detalles de tu servicio en Mi {brand}."
            ),
            "owner": "CX",
        }
        copy_improvement = {
            "title": f"Mejora de copy comercial — {label}",
            "generated_content": (
                f"Nueva caja explicativa en el flujo de alta de {brand}: "
                f"«Tu cuota es X€/mes. La primera factura puede variar por el periodo "
                f"proporcional desde tu alta. Aquí te explicamos cómo y por qué.»"
            ),
            "owner": "marketing",
        }
        ad_hook = {
            "title": f"Hook publicitario — {label}",
            "generated_content": f"Empieza con {brand} sin sorpresas: te lo explicamos antes de firmar.",
            "owner": "marketing",
        }
        cx_recommendation = {
            "title": f"Recomendación CX — {label}",
            "description": (
                f"Formación obligatoria al equipo de {brand} sobre cómo explicar "
                f"{label.lower()} al cliente antes del alta. Plantilla de email "
                f"transaccional en onboarding con los mismos mensajes."
            ),
            "owner": "retail",
            "why_now": (
                f"{cluster.review_count} reseñas con severidad media "
                f"{cluster.avg_severity_score or 'N/D'}; impacto "
                f"{cluster.impact_score:.2f}."
            ),
            "expected_impact": "Reducción estimada del 20% en reseñas negativas por este tema.",
        }
        out: dict[str, Any] = {
            "faq": faq,
            "copy_improvement": copy_improvement,
            "ad_hook": ad_hook,
            "cx_recommendation": cx_recommendation,
        }
        if include_public_reply:
            out["public_reply"] = {
                "title": "Respuesta pública empática",
                "generated_content": (
                    f"Hola, sentimos mucho lo ocurrido. Entendemos la frustración por "
                    f"{label.lower()}. Ya hemos escalado tu caso al equipo responsable "
                    f"y te vamos a contactar por mensaje privado para resolverlo cuanto antes. "
                    f"Gracias por darnos la oportunidad de mejorar."
                ),
            }
        return out


def _load_cluster_evidence_local(cluster: InsightCluster) -> list[str]:
    from ..storage.local_store import LocalStore  # type: ignore
    store = get_store()
    assert isinstance(store, LocalStore)
    by_id = {r.get("feedback_id"): r for r in store._read_all(store.core_path)}  # type: ignore[attr-defined]
    out = []
    for fid in cluster.evidence_example_ids:
        r = by_id.get(fid)
        if r and r.get("review_text"):
            out.append(r["review_text"])
    return out


def _load_cluster_evidence_bq(cluster: InsightCluster) -> list[str]:
    store = get_store()
    client = store.client  # type: ignore[attr-defined]
    bigquery = store.bigquery  # type: ignore[attr-defined]
    ids = cluster.evidence_example_ids or []
    if not ids:
        return []
    sql = f"""
    SELECT feedback_id, review_text, has_owner_response
    FROM `{store.project}.{store.dataset}.core_feedback_master`
    WHERE feedback_id IN UNNEST(@ids)
    """
    params = [bigquery.ArrayQueryParameter("ids", "STRING", ids)]
    job = client.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    texts = {r["feedback_id"]: r["review_text"] for r in job.result()}
    return [texts.get(fid) or "" for fid in ids if texts.get(fid)]


def _flatten(cluster: InsightCluster, payload: dict[str, Any]) -> list[RecommendedAction]:
    now = datetime.now(timezone.utc)
    actions: list[RecommendedAction] = []
    # Mandatory types
    fixed_priority = {
        "faq": 1, "copy_improvement": 2, "ad_hook": 3,
        "cx_recommendation": 4, "public_reply": 5, "ab_test": 6,
    }
    for atype, data in payload.items():
        if not data:
            continue
        if atype not in fixed_priority:
            continue
        title = data.get("title", "") or f"{atype} — {cluster.cluster_label}"
        description = data.get("description", "")
        generated = data.get("generated_content", "")
        owner_raw = data.get("owner")
        actions.append(RecommendedAction(
            action_id=str(uuid.uuid4()),
            cluster_id=cluster.cluster_id,
            brand=cluster.brand,
            action_type=atype,                                          # type: ignore[arg-type]
            business_area_owner=_normalize_owner(owner_raw),            # type: ignore[arg-type]
            title=title[:240],
            description=description[:4000],
            generated_content=generated[:6000],
            why_now=data.get("why_now", "")[:800],
            expected_impact=data.get("expected_impact", "")[:800],
            priority_rank=fixed_priority[atype],
            status="new",
            created_at=now,
            model_version="action-v1",
        ))
    return actions


def run(top: int = 20) -> dict:
    s = get_settings()
    store = get_store()
    generator = _ActionGenerator()

    clusters = store.list_clusters(limit=top)
    log.info("[actions] generating for %d top clusters", len(clusters))
    if not clusters:
        return {"clusters": 0, "actions": 0}

    total_actions = 0
    t0 = time.time()
    for idx, cluster in enumerate(clusters, start=1):
        # Load evidence texts for the cluster
        if s.use_bigquery:
            evidence = _load_cluster_evidence_bq(cluster)
        else:
            evidence = _load_cluster_evidence_local(cluster)

        include_public = (
            (cluster.avg_severity_score or 0) >= 3.0
            and cluster.review_count >= 5
        )

        payload = generator.generate(
            cluster=cluster, evidence_texts=evidence,
            include_public_reply=include_public,
        )
        actions = _flatten(cluster, payload)
        for a in actions:
            store.upsert_action(a)
            total_actions += 1
        log.info("[actions] %d/%d cluster=%s → %d actions",
                 idx, len(clusters), cluster.cluster_id, len(actions))

    log.info("[actions] done: %d actions in %.2fs", total_actions, time.time() - t0)
    return {"clusters": len(clusters), "actions": total_actions}


def main():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=20,
                    help="Number of top clusters to generate actions for")
    args = ap.parse_args()
    print(run(top=args.top))


if __name__ == "__main__":
    main()
