"""Configuration via environment variables. One source of truth."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

# Cargar backend/.env si está disponible. Esto asegura que CUALQUIER entry point
# (uvicorn, python -m app.pipeline.*, scripts ad-hoc) ve las variables definidas
# en el fichero, no sólo el que las haya exportado manualmente en la shell.
try:
    from dotenv import load_dotenv

    _BACKEND_DIR = Path(__file__).resolve().parent.parent
    _ENV_FILE = _BACKEND_DIR / ".env"
    if _ENV_FILE.exists():
        # override=False: si una variable ya existe en OS env, la respetamos
        # (útil para override puntual desde la shell / CI).
        load_dotenv(_ENV_FILE, override=False)
except ImportError:
    # python-dotenv no instalado: caemos limpios a os.environ puro.
    pass


def _bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y", "on"}


def _parse_origins(val: str | None) -> list[str]:
    raw = (val or "http://localhost:3000,http://localhost:3001").strip()
    return [o.strip() for o in raw.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    # GCP
    project_id: str
    dataset: str
    location: str

    # Vertex AI
    vertex_location: str
    llm_model: str
    embedding_model: str

    # Runtime
    use_bigquery: bool          # if False, falls back to LocalStore (JSONL)
    use_vertex: bool            # if False, falls back to RuleClassifier + OfflineAssistant
    data_dir: Path
    allow_origins: list[str]

    # Assistant
    max_history_messages: int
    summary_after_turns: int

    # Classifier tuning
    classify_batch_size: int
    classify_max_retries: int


@lru_cache
def get_settings() -> Settings:
    here = Path(__file__).resolve()
    default_data = here.parent.parent / "data"

    return Settings(
        project_id=os.getenv("GCP_PROJECT_ID", "sidn-genaiarena-sandbox"),
        dataset=os.getenv("BQ_DATASET", "feedback2action_granada"),
        location=os.getenv("BQ_LOCATION", "EU"),
        vertex_location=os.getenv("VERTEX_LOCATION", "europe-west4"),
        llm_model=os.getenv("VERTEX_LLM_MODEL", "gemini-2.5-flash-lite"),
        embedding_model=os.getenv("VERTEX_EMBEDDING_MODEL", "text-embedding-004"),
        use_bigquery=_bool(os.getenv("USE_BIGQUERY"), default=False),
        use_vertex=_bool(os.getenv("USE_VERTEX"), default=False),
        data_dir=Path(os.getenv("DATA_DIR", str(default_data))),
        allow_origins=_parse_origins(os.getenv("CORS_ORIGINS")),
        max_history_messages=int(os.getenv("MAX_HISTORY_MESSAGES", "16")),
        summary_after_turns=int(os.getenv("SUMMARY_AFTER_TURNS", "20")),
        classify_batch_size=int(os.getenv("CLASSIFY_BATCH_SIZE", "25")),
        classify_max_retries=int(os.getenv("CLASSIFY_MAX_RETRIES", "4")),
    )
