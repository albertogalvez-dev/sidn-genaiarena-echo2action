"""Back-compat wrapper around cluster_and_label + generate_actions.

Kept so the old `POST /api/pipeline/full` endpoint and the `make cluster`
Makefile target keep working. New code should call:

  - app.pipeline.cluster_and_label.run(...)
  - app.pipeline.generate_actions.run(...)

directly.
"""
from __future__ import annotations

from ..models import InsightCluster, RecommendedAction
from . import cluster_and_label as _cl
from . import generate_actions as _ga


def build_clusters(brand: str | None = None, min_cluster_size: int = 5,
                   window_days: int = 365) -> list[InsightCluster]:
    _cl.run(min_size=min_cluster_size, top_label=None, window_days=window_days)
    # Pull from store (respecting brand filter if given)
    from ..storage import get_store
    return get_store().list_clusters(brand=brand, limit=100)


def build_actions(clusters: list[InsightCluster]) -> list[RecommendedAction]:
    _ga.run(top=min(20, max(1, len(clusters))))
    from ..storage import get_store
    return get_store().list_actions(limit=500)
