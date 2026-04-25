"""Store interface. Every backend (BQ or local) implements this contract."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Any

from ..models import (
    ChatMessage,
    ChatSession,
    CoreFeedback,
    InsightCluster,
    RawFeedback,
    RecommendedAction,
)


class Store(ABC):
    # ---- raw & core --------------------------------------------------------
    @abstractmethod
    def insert_raw_batch(self, run_id: str, items: list[RawFeedback]) -> int: ...

    @abstractmethod
    def insert_core_batch(self, items: list[CoreFeedback]) -> int: ...

    @abstractmethod
    def list_core(
        self,
        brand: str | None = None,
        since: date | None = None,
        limit: int = 500,
    ) -> list[CoreFeedback]: ...

    @abstractmethod
    def search_feedback(
        self,
        brand: str | None = None,
        source: str | None = None,
        sentiment: str | None = None,
        severity: str | None = None,
        store_id: str | None = None,
        q: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[CoreFeedback], int]:
        """Search + paginate over core_feedback_master.

        Returns (items, total) where total is the total matching count
        (ignoring limit/offset) so the UI can paginate.
        """
        ...

    # ---- clusters & actions -----------------------------------------------
    @abstractmethod
    def upsert_cluster(self, cluster: InsightCluster) -> None: ...

    @abstractmethod
    def list_clusters(self, brand: str | None = None, limit: int = 50) -> list[InsightCluster]: ...

    @abstractmethod
    def get_cluster(self, cluster_id: str) -> InsightCluster | None: ...

    @abstractmethod
    def upsert_action(self, action: RecommendedAction) -> None: ...

    @abstractmethod
    def list_actions(self, brand: str | None = None, status: str | None = None,
                     cluster_id: str | None = None, limit: int = 200) -> list[RecommendedAction]: ...

    # ---- assistant memory --------------------------------------------------
    @abstractmethod
    def create_session(self, session: ChatSession) -> None: ...

    @abstractmethod
    def get_session(self, session_id: str) -> ChatSession | None: ...

    @abstractmethod
    def touch_session(self, session_id: str, summary: str | None = None) -> None: ...

    @abstractmethod
    def append_message(self, msg: ChatMessage) -> None: ...

    @abstractmethod
    def list_messages(self, session_id: str, limit: int = 50) -> list[ChatMessage]: ...

    # ---- aggregate queries used by the dashboard ---------------------------
    @abstractmethod
    def brand_pulse(self, brand: str | None = None, days: int = 30) -> list[dict[str, Any]]: ...

    @abstractmethod
    def touchpoint_heat(self, brand: str | None = None) -> list[dict[str, Any]]: ...

    @abstractmethod
    def cluster_leaderboard(self, brand: str | None = None, limit: int = 10) -> list[dict[str, Any]]: ...
