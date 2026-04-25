"""Pydantic models shared by API and internal pipeline.

Aligned with the §5.1 taxonomy of the MVP plan (closed enums).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Brand / source domain
# ---------------------------------------------------------------------------
Brand = Literal["Orange", "Jazztel", "Yoigo", "MasMovil", "Neksus"]
Source = Literal["google_reviews", "google_play", "trustpilot"]


# ---------------------------------------------------------------------------
# Taxonomy enums (frozen MVP — §5.1 of the plan)
# ---------------------------------------------------------------------------
Touchpoint = Literal[
    "physical_store", "app", "web", "customer_support", "technician_visit", "call_center"
]
ServiceType = Literal[
    "fiber", "mobile", "convergent_pack", "tv", "billing",
    "customer_support", "store", "app_management", "general",
]
IssueArea = Literal[
    "billing", "support", "network", "sales", "installation",
    "portability", "app", "store_experience",
]
MainTopic = Literal[
    "unexpected_charge", "billing_error", "misleading_offer", "outage",
    "poor_coverage", "slow_speed", "long_wait", "not_resolved", "bad_attention",
    "installation_delay", "installation_issue", "portability_issue",
    "login_issue", "app_issue", "good_attention", "good_price",
]
CustomerStage = Literal[
    "acquisition", "onboarding", "daily_use", "support",
    "renewal", "cancellation", "post_resolution",
]
Sentiment = Literal["positive", "neutral", "negative", "mixed"]
Severity = Literal["low", "medium", "high", "critical"]
ActionRecommended = Literal[
    "no_action", "reply_publicly", "review_sales_process",
    "escalate_support", "escalate_billing", "escalate_network",
    "fix_copy", "create_faq", "churn_risk", "reputation_case", "opportunity",
]

ActionType = Literal[
    "faq", "copy_improvement", "ad_hook", "ab_test",
    "public_reply", "cx_recommendation",
]
ActionStatus = Literal["new", "in_review", "approved", "dismissed"]
BusinessOwner = Literal["marketing", "CX", "retail", "soporte", "producto"]


# ---------------------------------------------------------------------------
# Raw + classified feedback
# ---------------------------------------------------------------------------
class RawFeedback(BaseModel):
    """Normalized shape that every FeedbackSource must emit."""
    source_record_id: str
    brand: str                              # looser here: ingestor will validate downstream
    source: str                             # google_reviews | google_play | trustpilot
    rating: int | None = None
    title: str = ""
    text: str = ""
    language: str | None = "es"
    country: str | None = "ES"
    location_name: str | None = None
    city: str | None = None
    province: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    touchpoint: str | None = None
    experienced_date: date | None = None
    published_date: datetime
    review_date: date | None = None
    has_reply: bool = False
    owner_response_text: str | None = None
    source_url: str | None = None
    extra: dict = Field(default_factory=dict)


class Classification(BaseModel):
    """Structured output of the Vertex classifier (§5.1 taxonomy)."""
    service_type: ServiceType = "general"
    issue_area: IssueArea | None = None
    main_topic: MainTopic | None = None
    customer_stage: CustomerStage = "daily_use"
    touchpoint: Touchpoint = "app"
    sentiment: Sentiment = "neutral"
    severity: Severity = "low"
    action_recommended: ActionRecommended = "no_action"
    confidence_score: float = Field(default=0.5, ge=0.0, le=1.0)

    # Insight fields
    objection_detected: str | None = None
    motivator_detected: str | None = None
    frustration_detected: str | None = None
    customer_language_phrase: str | None = None


class CoreFeedback(BaseModel):
    """Analysis-ready feedback row (maps 1:1 to core_feedback_master)."""
    feedback_id: str
    import_run_id: str | None = None
    raw_id: str | None = None
    source: str
    source_record_id: str | None = None

    brand: str
    company_group: str = "MasOrange"
    location_name: str | None = None
    province: str | None = None
    city: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    touchpoint: Touchpoint = "app"

    review_date: date | None = None
    review_timestamp: datetime
    rating: int | None = None
    review_title: str = ""
    review_text: str = ""
    clean_text: str = ""
    language: str | None = "es"
    text_length: int = 0
    source_url: str | None = None
    imported_at: datetime
    author_has_multiple_reviews: bool = False
    has_owner_response: bool = False
    owner_response_text: str | None = None

    # Classification (None until classify_batch runs)
    service_type: str | None = None
    issue_area: str | None = None
    main_topic: str | None = None
    customer_stage: str | None = None
    sentiment: str | None = None
    severity: str | None = None
    action_recommended: str | None = None
    confidence_score: float | None = None

    # Insight fields
    objection_detected: str | None = None
    motivator_detected: str | None = None
    frustration_detected: str | None = None
    customer_language_phrase: str | None = None
    repeated_theme: str | None = None
    cluster_id: str | None = None
    impact_score: float | None = None
    priority_rank: int | None = None

    classified_at: datetime | None = None
    model_version: str | None = None


# ---------------------------------------------------------------------------
# Insight clusters and recommended actions
# ---------------------------------------------------------------------------
class InsightCluster(BaseModel):
    cluster_id: str
    brand: str
    service_type: str | None = None
    issue_area: str | None = None
    main_topic: str | None = None
    customer_stage: str | None = None
    cluster_label: str = ""
    review_count: int = 0
    avg_rating: float | None = None
    avg_severity_score: float | None = None
    impact_score: float = 0.0
    priority_rank: int = 0
    evidence_example_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    model_version: str = ""


class RecommendedAction(BaseModel):
    action_id: str
    cluster_id: str
    brand: str
    action_type: ActionType
    business_area_owner: BusinessOwner | None = None
    title: str = ""
    description: str = ""
    generated_content: str = ""
    why_now: str = ""
    expected_impact: str = ""
    priority_rank: int = 0
    status: ActionStatus = "new"
    created_at: datetime
    model_version: str = ""


# ---------------------------------------------------------------------------
# Chat / assistant
# ---------------------------------------------------------------------------
class ChatMessage(BaseModel):
    message_id: str
    session_id: str
    role: Literal["user", "assistant", "system", "tool"]
    content: str
    tool_name: str | None = None
    tool_input_json: str | None = None
    tool_output_json: str | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    latency_ms: int | None = None
    model_version: str | None = None
    referenced_cluster_ids: list[str] = Field(default_factory=list)
    referenced_action_ids: list[str] = Field(default_factory=list)
    created_at: datetime


class ChatSession(BaseModel):
    session_id: str
    user_id: str | None = None
    brand_context: str = "all"
    title: str = ""
    created_at: datetime
    last_active_at: datetime
    message_count: int = 0
    summary: str = ""
    metadata: dict = Field(default_factory=dict)


class AskRequest(BaseModel):
    session_id: str | None = None
    question: str
    brand_context: str | None = None
    pinned_cluster_ids: list[str] = Field(default_factory=list)


class AskResponseChunk(BaseModel):
    """One Server-Sent Event payload."""
    event: Literal["token", "tool_call", "tool_result", "final", "error", "session"]
    data: dict


# ---------------------------------------------------------------------------
# Demo payload — POST /api/pipeline/classify-one
# ---------------------------------------------------------------------------
class ClassifyOneRequest(BaseModel):
    text: str
    brand: str = "Orange"
    source: str = "trustpilot"
    rating: int | None = None
    location: str | None = None
    title: str = ""
