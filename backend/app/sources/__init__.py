"""Feedback source abstraction.

Design goal: the rest of the pipeline should not care whether feedback comes
from a CSV, Trustpilot, Google Play, Google Business Profile or Places.
Every source emits RawFeedback objects with the same shape.

Add a new provider by subclassing FeedbackSource.
"""
from .base import FeedbackSource
from .csv_source import GoogleMapsGranadaSource
from .registry import build_sources

__all__ = ["FeedbackSource", "GoogleMapsGranadaSource", "build_sources"]
