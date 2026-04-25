"""Classifier with two modes:

1. `VertexClassifier` — calls Gemini 2.5 Flash Lite with a strict JSON schema
   following the §5.1/§5.2 taxonomy of the MVP plan.

2. `RuleClassifier` — deterministic, dependency-free fallback so the pipeline
   runs end-to-end without any AI call. Used for local dev and as a safety
   net if Vertex is rate-limited during the demo.

Both return a `Classification` object matching `app.models.Classification`.
"""
from __future__ import annotations

import json
import logging
import os
import random
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..models import Classification
from ..settings import get_settings


log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Taxonomy (closed enums — §5.1)
# ---------------------------------------------------------------------------
SERVICE_TYPE_ENUM = [
    "fiber", "mobile", "convergent_pack", "tv", "billing",
    "customer_support", "store", "app_management", "general",
]
ISSUE_AREA_ENUM = [
    "billing", "support", "network", "sales", "installation",
    "portability", "app", "store_experience",
]
MAIN_TOPIC_ENUM = [
    "unexpected_charge", "billing_error", "misleading_offer", "outage",
    "poor_coverage", "slow_speed", "long_wait", "not_resolved", "bad_attention",
    "installation_delay", "installation_issue", "portability_issue",
    "login_issue", "app_issue", "good_attention", "good_price",
]
CUSTOMER_STAGE_ENUM = [
    "acquisition", "onboarding", "daily_use", "support",
    "renewal", "cancellation", "post_resolution",
]
TOUCHPOINT_ENUM = [
    "physical_store", "app", "web", "customer_support",
    "technician_visit", "call_center",
]
SENTIMENT_ENUM = ["positive", "neutral", "negative", "mixed"]
SEVERITY_ENUM = ["low", "medium", "high", "critical"]
ACTION_RECOMMENDED_ENUM = [
    "no_action", "reply_publicly", "review_sales_process",
    "escalate_support", "escalate_billing", "escalate_network",
    "fix_copy", "create_faq", "churn_risk", "reputation_case", "opportunity",
]


class _Classifier(Protocol):
    model_version: str

    def classify(self, *, text: str, rating: int | None, brand: str,
                 source: str = "", location_name: str = "",
                 city: str = "", province: str = "",
                 review_date: str = "", owner_response_text: str = "") -> Classification:
        ...


# ---------------------------------------------------------------------------
# Rule-based classifier (deterministic fallback)
# ---------------------------------------------------------------------------
_TOPIC_KEYWORDS: dict[str, list[str]] = {
    "unexpected_charge":  ["factura de", "cobro inesperado", "me cobran", "cargo extra",
                           "primera factura", "sorpresa en la factura", "cargos inesperados",
                           "me cobraron", "factura mayor", "cargo de"],
    "billing_error":      ["error en la factura", "error factura", "mal facturado",
                           "mal cobrado", "factura incorrecta"],
    "misleading_offer":   ["oferta engañosa", "me prometieron", "engaño", "falsa promesa",
                           "promocion", "promoción", "descuento no aplicado", "publicidad engañosa"],
    "outage":             ["caida", "caída", "sin servicio", "no funciona", "sin internet",
                           "sin cobertura hoy", "se cayo", "se cayó"],
    "poor_coverage":      ["cobertura", "señal", "senal", "zona rural", "sin señal"],
    "slow_speed":         ["velocidad", "lenta", "lento", "lentisima", "lentísima", "mbps"],
    "long_wait":          ["espera", "me cuelgan", "no contestan", "horas esperando",
                           "me dejaron en espera", "cola"],
    "not_resolved":       ["no resuelven", "no me resolvieron", "sin resolver",
                           "no lo solucionan", "sigue sin", "no me han solucionado"],
    "bad_attention":      ["mala atencion", "mala atención", "mal trato", "borde",
                           "pesimo trato", "pésimo trato", "grosero", "maleducado"],
    "installation_delay": ["instalacion retrasa", "instalación retrasa", "llevan semanas",
                           "no vienen a instalar", "retraso instalacion"],
    "installation_issue": ["instalacion mal", "instalación mal", "tecnico no vino",
                           "técnico no vino", "router no funciona"],
    "portability_issue":  ["portabilidad", "portarme", "cambiar compañia", "cambiar compañía",
                           "no me portan", "falla portabilidad"],
    "login_issue":        ["login", "no puedo entrar", "contraseña", "no me deja entrar",
                           "no entra app"],
    "app_issue":          ["app", "aplicacion", "aplicación", "se cierra", "crash", "bug"],
    "good_attention":     ["excelente atencion", "excelente atención", "muy amables",
                           "me atendieron genial", "muy profesional", "atención fantástica"],
    "good_price":         ["buen precio", "buena oferta", "precio competitivo"],
}

_SERVICE_TYPE_KEYWORDS: dict[str, list[str]] = {
    "fiber":            ["fibra", "router", "wifi casa", "internet casa"],
    "mobile":           ["movil", "móvil", "linea movil", "línea móvil", "telefono movil"],
    "convergent_pack":  ["pack", "convergente", "fibra y movil", "fibra y móvil"],
    "tv":               ["tv", "television", "televisión", "canal"],
    "billing":          ["factura", "cobro", "cargo", "cuota"],
    "customer_support": ["atencion al cliente", "atención al cliente", "soporte", "call center"],
    "store":            ["tienda", "comercial de tienda"],
    "app_management":   ["app", "aplicacion", "aplicación", "mi orange", "mi yoigo"],
}

_ISSUE_AREA_KEYWORDS: dict[str, list[str]] = {
    "billing":          ["factura", "cobro", "cargo"],
    "support":          ["soporte", "atencion", "atención", "agente"],
    "network":          ["cobertura", "señal", "velocidad", "wifi", "mbps"],
    "sales":            ["oferta", "alta", "contratar", "promocion", "promoción"],
    "installation":     ["instalacion", "instalación", "tecnico", "técnico"],
    "portability":      ["portabilidad", "portarme"],
    "app":              ["app", "aplicacion", "aplicación", "login"],
    "store_experience": ["tienda", "en la tienda"],
}


def _kw_hit(text: str, kws: list[str]) -> int:
    return sum(1 for k in kws if k in text)


def _best(text: str, table: dict[str, list[str]], default: str) -> tuple[str, int]:
    best, best_hits = default, 0
    for k, kws in table.items():
        hits = _kw_hit(text, kws)
        if hits > best_hits:
            best, best_hits = k, hits
    return best, best_hits


@dataclass
class RuleClassifier:
    """Deterministic fallback (no AI call). Runs anywhere."""

    model_version: str = "rule-v2"

    def classify(self, *, text: str, rating: int | None, brand: str,
                 source: str = "", location_name: str = "",
                 city: str = "", province: str = "",
                 review_date: str = "", owner_response_text: str = "") -> Classification:
        t = (text or "").lower()
        r = rating or 0

        # ---- sentiment from rating + keywords -------------------------------
        if r == 0:
            sentiment = "neutral"
        elif r <= 2:
            sentiment = "negative"
        elif r == 3:
            sentiment = "neutral"
        elif r == 4:
            sentiment = "positive"
        else:
            sentiment = "positive"

        # ---- main_topic -----------------------------------------------------
        topic, topic_hits = _best(t, _TOPIC_KEYWORDS, default="")
        if not topic:
            if sentiment == "positive":
                topic = "good_attention"
            elif sentiment == "negative":
                topic = "bad_attention"
            else:
                topic = None  # type: ignore[assignment]

        # ---- service_type ---------------------------------------------------
        service_type, _ = _best(t, _SERVICE_TYPE_KEYWORDS, default="general")
        if source == "google_play" and service_type == "general":
            service_type = "app_management"

        # ---- issue_area -----------------------------------------------------
        issue_area, _ = _best(t, _ISSUE_AREA_KEYWORDS, default="support")
        if source == "google_reviews":
            issue_area = "store_experience" if "tienda" in t or "atencion" in t or "atención" in t else issue_area

        # ---- touchpoint -----------------------------------------------------
        if source == "google_play":
            touchpoint = "app"
        elif source == "google_reviews":
            touchpoint = "physical_store"
        elif "tecnico" in t or "técnico" in t or "instalacion" in t or "instalación" in t:
            touchpoint = "technician_visit"
        elif "llamada" in t or "call center" in t or "me cuelgan" in t:
            touchpoint = "call_center"
        elif "web" in t:
            touchpoint = "web"
        else:
            touchpoint = "customer_support"

        # ---- customer_stage -------------------------------------------------
        if any(k in t for k in ["alta", "contratar", "me di de alta", "acabo de contratar"]):
            customer_stage = "onboarding"
        elif any(k in t for k in ["me voy", "baja", "darme de baja", "cancelar"]):
            customer_stage = "cancellation"
        elif any(k in t for k in ["renovar", "renovación", "renovacion", "me han renovado"]):
            customer_stage = "renewal"
        elif any(k in t for k in ["no resuelven", "sigue sin", "despues de reclamar", "después de reclamar"]):
            customer_stage = "post_resolution"
        elif any(k in t for k in ["llamada", "soporte", "atencion", "atención", "agente"]):
            customer_stage = "support"
        elif any(k in t for k in ["me han vendido", "oferta", "promocion", "promoción"]):
            customer_stage = "acquisition"
        else:
            customer_stage = "daily_use"

        # ---- severity -------------------------------------------------------
        if "estafa" in t or "fraude" in t or "abusivo" in t or r == 1:
            severity = "critical" if "estafa" in t or "fraude" in t else "high"
        elif sentiment == "negative":
            severity = "high" if topic in {"unexpected_charge", "billing_error", "misleading_offer",
                                           "outage", "not_resolved"} else "medium"
        elif sentiment == "neutral":
            severity = "low"
        else:
            severity = "low"

        # ---- action_recommended --------------------------------------------
        if topic in {"unexpected_charge", "billing_error"}:
            action_recommended = "escalate_billing"
        elif topic == "misleading_offer":
            action_recommended = "review_sales_process"
        elif topic in {"outage", "poor_coverage", "slow_speed"}:
            action_recommended = "escalate_network"
        elif topic in {"long_wait", "not_resolved", "bad_attention"}:
            action_recommended = "escalate_support"
        elif topic in {"good_attention", "good_price"}:
            action_recommended = "opportunity"
        elif severity in {"high", "critical"}:
            action_recommended = "reply_publicly"
        else:
            action_recommended = "no_action"

        # ---- insight fields -------------------------------------------------
        objection = None
        frustration = None
        motivator = None
        phrase = None

        if sentiment == "negative":
            if topic == "unexpected_charge":
                objection = "La primera factura no coincide con la tarifa anunciada"
                frustration = "Sensacion de engaño en el precio"
            elif topic == "misleading_offer":
                objection = "La oferta prometida no se cumple"
            elif topic == "bad_attention":
                frustration = "Mal trato por parte del personal"
            elif topic == "long_wait":
                frustration = "Tiempos de espera excesivos"
            elif topic == "outage":
                frustration = "Caida del servicio sin informacion"
        elif sentiment == "positive":
            if topic == "good_attention":
                motivator = "Atencion personalizada y resolutiva"
            elif topic == "good_price":
                motivator = "Buen precio"

        # pull a short phrase from the review as customer_language_phrase
        if text:
            raw = text.strip().split(".")
            candidate = (raw[0] or "").strip()
            if 10 <= len(candidate) <= 180:
                phrase = candidate
            elif text:
                phrase = text.strip()[:140]

        # ---- confidence_score -----------------------------------------------
        # Higher when we hit clear keywords, lower otherwise.
        confidence = 0.55 + 0.05 * min(topic_hits, 4) + (0.1 if rating else 0.0)
        confidence = max(0.4, min(confidence, 0.9))

        return Classification(
            service_type=service_type,                          # type: ignore[arg-type]
            issue_area=issue_area,                              # type: ignore[arg-type]
            main_topic=topic,                                   # type: ignore[arg-type]
            customer_stage=customer_stage,                      # type: ignore[arg-type]
            touchpoint=touchpoint,                              # type: ignore[arg-type]
            sentiment=sentiment,                                # type: ignore[arg-type]
            severity=severity,                                  # type: ignore[arg-type]
            action_recommended=action_recommended,              # type: ignore[arg-type]
            confidence_score=round(confidence, 2),
            objection_detected=objection,
            motivator_detected=motivator,
            frustration_detected=frustration,
            customer_language_phrase=phrase,
        )


# ---------------------------------------------------------------------------
# Vertex classifier (Gemini 2.5 Flash Lite)
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """Eres un analista de experiencia de cliente especializado en telecomunicaciones en España.
Recibes una reseña real de un cliente de MasOrange (Orange, Jazztel, Yoigo, MasMovil o red Neksus).
Tu trabajo es clasificarla en un JSON que se va a cargar en BigQuery.
Responde SOLO con el JSON, sin explicaciones.
Usa EXACTAMENTE los valores del enum. Si no aplica, usa "general".
Si la reseña es ambigua, baja confidence_score.
"""


USER_PROMPT_TEMPLATE = """Reseña:
---
Fuente: {source}
Marca: {brand}
Localización: {location_name}, {city}, {province}
Rating: {rating}
Fecha: {review_date}
Texto: {review_text}
Respuesta del propietario: {owner_response_text}
---

Devuelve un JSON con los campos:
service_type, issue_area, main_topic, customer_stage, touchpoint,
sentiment, severity, action_recommended, confidence_score (0-1),
objection_detected (string | null), motivator_detected (string | null),
frustration_detected (string | null), customer_language_phrase (string | null)
"""


def _build_response_schema() -> dict[str, Any]:
    # Nota: Vertex AI (google-cloud-aiplatform 1.74) espera los types en
    # MAYÚSCULAS siguiendo OpenAPI-Schema ("OBJECT", "STRING", "NUMBER").
    # Pasarlos en minúsculas dispara KeyError('object') al construir el schema.
    return {
        "type": "OBJECT",
        "properties": {
            "service_type":              {"type": "STRING", "enum": SERVICE_TYPE_ENUM},
            "issue_area":                {"type": "STRING", "enum": ISSUE_AREA_ENUM},
            "main_topic":                {"type": "STRING", "enum": MAIN_TOPIC_ENUM},
            "customer_stage":            {"type": "STRING", "enum": CUSTOMER_STAGE_ENUM},
            "touchpoint":                {"type": "STRING", "enum": TOUCHPOINT_ENUM},
            "sentiment":                 {"type": "STRING", "enum": SENTIMENT_ENUM},
            "severity":                  {"type": "STRING", "enum": SEVERITY_ENUM},
            "action_recommended":        {"type": "STRING", "enum": ACTION_RECOMMENDED_ENUM},
            "confidence_score":          {"type": "NUMBER"},
            "objection_detected":        {"type": "STRING"},
            "motivator_detected":        {"type": "STRING"},
            "frustration_detected":      {"type": "STRING"},
            "customer_language_phrase":  {"type": "STRING"},
        },
        "required": [
            "service_type", "customer_stage", "touchpoint",
            "sentiment", "severity", "action_recommended", "confidence_score",
        ],
    }


class VertexClassifier:
    """Schema-constrained classification via vertexai.generative_models."""

    def __init__(self, project: str, location: str, model: str,
                 max_retries: int = 4) -> None:
        import vertexai  # type: ignore
        from vertexai.generative_models import GenerationConfig, GenerativeModel  # type: ignore

        vertexai.init(project=project, location=location)
        self.model_name = model
        self.model_version = model
        self.max_retries = max_retries
        self.model = GenerativeModel(model, system_instruction=SYSTEM_PROMPT)
        self._schema = _build_response_schema()
        # Construimos el GenerationConfig UNA vez y lo reutilizamos. El SDK 1.74
        # a veces ignora silenciosamente keys de dict; pasar el objeto explícito
        # asegura que max_output_tokens se aplica de verdad.
        self._gen_config = GenerationConfig(
            temperature=0.1,
            max_output_tokens=1024,
            response_mime_type="application/json",
            response_schema=self._schema,
        )

    def _build_user_prompt(self, *, text: str, rating: int | None, brand: str,
                           source: str, location_name: str, city: str,
                           province: str, review_date: str,
                           owner_response_text: str) -> str:
        return USER_PROMPT_TEMPLATE.format(
            source=source or "-",
            brand=brand or "-",
            location_name=location_name or "-",
            city=city or "-",
            province=province or "-",
            rating=rating if rating is not None else "-",
            review_date=review_date or "-",
            review_text=(text or "").strip()[:4000],
            owner_response_text=(owner_response_text or "-")[:800],
        )

    def classify(self, *, text: str, rating: int | None, brand: str,
                 source: str = "", location_name: str = "",
                 city: str = "", province: str = "",
                 review_date: str = "", owner_response_text: str = "") -> Classification:
        prompt = self._build_user_prompt(
            text=text, rating=rating, brand=brand, source=source,
            location_name=location_name, city=city, province=province,
            review_date=review_date, owner_response_text=owner_response_text,
        )
        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.model.generate_content(
                    prompt,
                    generation_config=self._gen_config,
                )
                raw_text = resp.text
                try:
                    payload = json.loads(raw_text)
                except json.JSONDecodeError:
                    # Volcamos los primeros 400 chars + finish_reason para
                    # diagnosticar truncados por MAX_TOKENS u otros finish reasons.
                    finish = None
                    try:
                        finish = resp.candidates[0].finish_reason  # type: ignore[index]
                    except Exception:
                        pass
                    log.warning("[classifier] raw dump (finish=%s, len=%d): %r",
                                finish, len(raw_text), raw_text[:400])
                    raise
                return Classification.model_validate(payload)
            except Exception as e:  # pragma: no cover — network path
                last_err = e
                wait = (2 ** attempt) + random.uniform(0, 0.5)
                log.warning("[classifier] Vertex attempt %d/%d failed: %s — retrying in %.1fs",
                            attempt, self.max_retries, e, wait)
                time.sleep(wait)
        # Give up, fall back to RuleClassifier output rather than failing a batch
        log.error("[classifier] Vertex exhausted retries: %s. Falling back to rules.", last_err)
        return RuleClassifier().classify(
            text=text, rating=rating, brand=brand, source=source,
            location_name=location_name, city=city, province=province,
            review_date=review_date, owner_response_text=owner_response_text,
        )


def build_classifier() -> _Classifier:
    """Factory. Prefer Vertex if configured, fall back to rule-based."""
    s = get_settings()
    if s.use_vertex and s.project_id:
        try:
            log.info("[classifier] Building VertexClassifier project=%s model=%s",
                     s.project_id, s.llm_model)
            return VertexClassifier(project=s.project_id, location=s.vertex_location,
                                    model=s.llm_model, max_retries=s.classify_max_retries)
        except Exception as e:  # pragma: no cover
            log.warning("[classifier] Vertex unavailable (%s); using rule-based.", e)
    log.info("[classifier] Using RuleClassifier (offline mode).")
    return RuleClassifier()
