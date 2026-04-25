"""Management endpoints: run pipeline + live classification demo."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Query

from ..models import ClassifyOneRequest
from ..pipeline.classifier import build_classifier
from ..pipeline.clusters import build_actions, build_clusters
from ..pipeline.ingestor import run as run_ingest


log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

# Classifier is built once per process to amortize the Vertex init cost.
_CLASSIFIER = None


def _classifier():
    global _CLASSIFIER
    if _CLASSIFIER is None:
        _CLASSIFIER = build_classifier()
    return _CLASSIFIER


@router.post("/ingest")
def ingest(brand: str | None = Query(None), limit: int | None = Query(None)):
    return run_ingest(brand=brand, max_items=limit)


@router.post("/cluster")
def cluster(brand: str | None = Query(None), min_size: int = Query(5, ge=2, le=500)):
    clusters = build_clusters(brand=brand, min_cluster_size=min_size)
    actions = build_actions(clusters)
    return {"clusters": len(clusters), "actions": len(actions)}


@router.post("/full")
def full(brand: str | None = Query(None), min_size: int = Query(5, ge=2, le=500),
         limit: int | None = Query(None)):
    ingest_stats = run_ingest(brand=brand, max_items=limit)
    clusters = build_clusters(brand=brand, min_cluster_size=min_size)
    actions = build_actions(clusters)
    return {
        "ingest": ingest_stats,
        "clusters": len(clusters),
        "actions": len(actions),
    }


# ---------------------------------------------------------------------------
# Live classification for the demo (§9.2 of the plan).
# POST /api/pipeline/classify-one
# body: ClassifyOneRequest
# ---------------------------------------------------------------------------
@router.post("/classify-one")
def classify_one(req: ClassifyOneRequest) -> dict[str, Any]:
    """Classify a single review LIVE with Vertex (or the rule-based fallback).

    If severity >= high we also produce a public_reply suggestion so the demo
    can chain both results in one click.
    """
    clf = _classifier()
    try:
        result = clf.classify(
            text=req.text,
            rating=req.rating,
            brand=req.brand,
            source=req.source,
            location_name=req.location or "",
            city=req.location or "",
            province="Granada" if req.location else "",
            review_date="",
            owner_response_text="",
        )
    except Exception as e:
        log.exception("[classify-one] classification failed")
        return {"error": "classification_failed", "detail": str(e)}

    payload = result.model_dump(mode="json")
    public_reply: str | None = None
    if payload.get("severity") in {"high", "critical"}:
        public_reply = _generate_public_reply(
            text=req.text, brand=req.brand,
            main_topic=payload.get("main_topic"),
            location=req.location or "",
        )

    return {
        "request": req.model_dump(),
        "classification": payload,
        "public_reply": public_reply,
        "model_version": getattr(clf, "model_version", "unknown"),
    }


def _generate_public_reply(*, text: str, brand: str, main_topic: str | None,
                           location: str) -> str:
    """Return an empathetic public reply in Spanish.

    Uses Vertex if available; otherwise returns a deterministic template.
    """
    from ..settings import get_settings
    s = get_settings()
    if s.use_vertex:
        try:
            import vertexai  # type: ignore
            from vertexai.generative_models import GenerativeModel  # type: ignore
            vertexai.init(project=s.project_id, location=s.vertex_location)
            model = GenerativeModel(
                s.llm_model,
                system_instruction=(
                    "Eres el community manager de MasOrange. Tu trabajo es "
                    "redactar respuestas públicas empáticas a reseñas negativas. "
                    "Tono: cercano, humano, proactivo. Máximo 90 palabras."
                ),
            )
            prompt = (
                f"Reseña negativa de un cliente de {brand}"
                + (f" en {location}" if location else "") + ":\n"
                f"«{text[:1000]}»\n\n"
                f"Tema detectado: {main_topic or 'desconocido'}.\n"
                "Redacta la respuesta pública SOLO (sin saludo firma corporativa, "
                "sin hashtags), en español, en primera persona plural."
            )
            resp = model.generate_content(
                prompt, generation_config={"temperature": 0.4, "max_output_tokens": 180}
            )
            return (resp.text or "").strip()
        except Exception as e:
            log.warning("[public_reply] Vertex failed (%s); using template.", e)

    return (
        f"Hola, sentimos mucho esta experiencia con {brand}"
        + (f" en {location}" if location else "")
        + ". Nos gustaría revisar tu caso en detalle: escríbenos por mensaje "
        "privado con tu número de cliente y lo escalamos hoy mismo al equipo "
        "responsable. Queremos resolverlo contigo y aprender de lo sucedido. "
        "Gracias por tomarte el tiempo de contárnoslo."
    )
