"""Builds the list of enabled FeedbackSource instances.

Granada MVP: una sola fuente, el scrape de Google Maps de Dani sobre tiendas
fisicas de Granada (granada_store_reviews.csv).

El resto de fuentes (Google Play, Trustpilot, App Store, GBP/Places) quedan
fuera del alcance del MVP y se presentan en el pitch como "escalabilidad".
"""
from __future__ import annotations

from ..settings import get_settings
from .base import FeedbackSource
from .csv_source import GoogleMapsGranadaSource


def build_sources() -> list[FeedbackSource]:
    s = get_settings()
    raw = s.data_dir / "raw"

    sources: list[FeedbackSource] = [
        GoogleMapsGranadaSource(path=raw / "granada_store_reviews.csv"),
    ]

    return sources
