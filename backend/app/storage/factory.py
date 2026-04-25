"""Pick the right Store based on env config."""
from __future__ import annotations

from functools import lru_cache

from ..settings import get_settings
from .base import Store
from .local_store import LocalStore


@lru_cache
def get_store() -> Store:
    s = get_settings()
    if s.use_bigquery:
        from .bq_store import BigQueryStore
        return BigQueryStore()
    return LocalStore(root=s.data_dir / "warehouse")
