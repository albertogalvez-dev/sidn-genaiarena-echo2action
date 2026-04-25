"""Abstract base class for feedback providers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

from ..models import RawFeedback


class FeedbackSource(ABC):
    """A pullable source of customer feedback.

    Implementations must be idempotent and return a stream of RawFeedback.
    They should NEVER invent rows. If the provider is not reachable, yield
    nothing and let the ingestor mark the run as failed/partial.
    """

    name: str = "unknown"           # Trustpilot | GooglePlay | GBP | Places | CSV

    @abstractmethod
    def fetch(self, brand: str | None = None) -> Iterator[RawFeedback]:
        """Yield RawFeedback items."""
        raise NotImplementedError

    def healthcheck(self) -> tuple[bool, str]:
        """Return (ok, message). Default: assume healthy."""
        return True, "ok"
