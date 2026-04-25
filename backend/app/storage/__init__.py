"""Storage layer.

Two implementations live behind the same Store interface:

- `BigQueryStore` — production, writes to `sidn-genaiarena-sandbox:feedback2action`
- `LocalStore`    — dev fallback, persists to JSONL files in data/warehouse/

The rest of the app talks to `get_store()` and does not care which one is
behind it. This lets Dani work on the frontend against real endpoints even
when GCP credentials are not yet set on the machine.
"""
from .base import Store
from .factory import get_store

__all__ = ["Store", "get_store"]
