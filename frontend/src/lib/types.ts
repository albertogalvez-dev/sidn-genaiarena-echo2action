/**
 * Tipos compartidos del dominio FeedBack2Action.
 *
 * Los nombres siguen el esquema del plan §4 (BigQuery) y §7 (endpoints).
 * Mantenemos los campos opcionales porque el backend puede aún no
 * exponerlos todos durante la demo.
 */

export type Brand = "Orange" | "MASLIFE";
export type BrandFilter = "all" | Brand;
export type ChannelFilter = "all" | "physical_store" | "online";
export type RetailFamilyFilter = "all" | "MASLIFE" | "Orange";

export type Severity = "low" | "medium" | "high" | "critical";
export type Sentiment = "positive" | "neutral" | "negative" | "mixed";

export type Touchpoint =
  | "physical_store"
  | "app"
  | "web"
  | "customer_support"
  | "technician_visit"
  | "call_center"
  | "unknown";

export type CustomerStage =
  | "acquisition"
  | "onboarding"
  | "daily_use"
  | "support"
  | "renewal"
  | "cancellation"
  | "post_resolution";

export type ActionType =
  | "faq"
  | "copy_improvement"
  | "ad_hook"
  | "ab_test"
  | "public_reply"
  | "cx_recommendation";

export type ActionStatus =
  | "new"
  | "in_review"
  | "approved"
  | "dismissed"
  // compat con modelos antiguos del backend
  | "proposed"
  | "accepted"
  | "in_progress"
  | "done"
  | "rejected";

export type AssistantMode = "vertex" | "offline" | "unknown";

// ---------------------------------------------------------------------------
// Health
// ---------------------------------------------------------------------------
export interface HealthResponse {
  status: string;
  use_bigquery?: boolean;
  use_vertex?: boolean;
  project_id?: string | null;
  dataset?: string | null;
  llm_model?: string | null;
  mode?: AssistantMode;
  last_sync_at?: string | null;
}

// ---------------------------------------------------------------------------
// Overview
// ---------------------------------------------------------------------------
export interface OverviewResponse {
  brand: string;
  days: number;
  n_feedback: number;
  avg_rating: number | null;
  pct_negative: number | null;
  churn_risk_avg?: number | null;
  top_topic?: string | null;
  top_main_topic?: string | null;
  top_topic_label?: string | null;
  urgency_split?: Record<string, number>;
  severity_split?: Record<Severity, number>;
  sources_active?: number;
  window_label?: string;
  territory?: string;
  retail_highlight?: RetailHighlight | null;
}

// ---------------------------------------------------------------------------
// Trend
// ---------------------------------------------------------------------------
export interface TrendPoint {
  week: string; // ISO date (lunes de la semana)
  label?: string;
  positive: number;
  neutral: number;
  negative: number;
  total?: number;
}

// ---------------------------------------------------------------------------
// Stores (Granada)
// ---------------------------------------------------------------------------
export interface GranadaStore {
  store_id: string;
  brand: Brand | string;
  name: string;
  store_family?: "MASLIFE" | "Orange" | string;
  store_name?: string;
  store_name_display?: string;
  store_name_raw?: string;
  marker_key?: "maslife" | "orange" | string;
  address?: string | null;
  city?: string | null;
  province?: string | null;
  latitude: number;
  longitude: number;
  review_count: number;
  avg_rating: number | null;
  avg_severity_score: number | null; // 1–4
  dominant_topic?: string | null;
  top_issue?: string | null;
  top_issue_label?: string | null;
  pct_negative?: number | null;
  severity?: Severity | string | null;
}

export interface StoreTopicSummary {
  main_topic: string;
  topic_label: string;
  review_count: number;
  critical_count?: number;
  high_count?: number;
  avg_rating?: number | null;
  avg_severity_score?: number | null;
  severity?: Severity | string | null;
}

export interface StoreInsightsSummary {
  review_count: number;
  negative_count: number;
  pct_negative: number | null;
  avg_severity_score: number | null;
  severity?: Severity | string | null;
  top_issue?: string | null;
  top_issue_label?: string | null;
  suggested_action?: string | null;
}

export interface RetailHighlight {
  main_topic?: string | null;
  topic_label?: string | null;
  cluster_label?: string | null;
  review_count: number;
  avg_rating?: number | null;
  avg_severity_score?: number | null;
  severity?: Severity | string | null;
  impact_score?: number | null;
}

export interface RiskStoreItem extends GranadaStore {
  main_topic?: string | null;
  topic_label?: string | null;
  affected_review_count: number;
  topic_review_count?: number;
  critical_count?: number;
  high_count?: number;
  topic_avg_rating?: number | null;
}

export interface StoreDetailResponse {
  store: GranadaStore;
  reviews: FeedbackRow[];
  insights_summary?: StoreInsightsSummary | null;
  severity_split?: Record<Severity, number>;
  top_topics?: StoreTopicSummary[];
}

// ---------------------------------------------------------------------------
// Clusters
// ---------------------------------------------------------------------------
export interface InsightCluster {
  cluster_id: string;
  brand: Brand | string;
  service_type?: string;
  issue_area?: string;
  main_topic?: string;
  customer_stage?: CustomerStage | string;
  touchpoint?: Touchpoint | string;
  cluster_label: string;
  review_count: number;
  avg_rating: number | null;
  avg_severity_score: number | null;
  severity?: Severity;
  impact_score: number;
  priority_rank?: number;
  evidence_example_ids?: string[];
  created_at?: string;
}

export interface ClusterDetail {
  cluster: InsightCluster;
  actions: RecommendedAction[];
  evidence?: FeedbackRow[];
}

// ---------------------------------------------------------------------------
// Feedback rows (Review Explorer)
// ---------------------------------------------------------------------------
export interface FeedbackRow {
  feedback_id: string;
  source: string;
  reviewer_name?: string | null;
  brand: Brand | string;
  location_name?: string | null;
  store_id?: string | null;
  city?: string | null;
  province?: string | null;
  review_date?: string | null;
  rating?: number | null;
  review_title?: string | null;
  review_text: string;
  owner_response_text?: string | null;
  has_owner_response?: boolean;
  service_type?: string | null;
  issue_area?: string | null;
  main_topic?: string | null;
  customer_stage?: CustomerStage | string | null;
  touchpoint?: Touchpoint | string | null;
  sentiment?: Sentiment | null;
  severity?: Severity | null;
  action_recommended?: string | null;
  confidence_score?: number | null;
  impact_score?: number | null;
  objection_detected?: string | null;
  motivator_detected?: string | null;
  frustration_detected?: string | null;
  customer_language_phrase?: string | null;
  source_url?: string | null;
}

// ---------------------------------------------------------------------------
// Acciones
// ---------------------------------------------------------------------------
export interface RecommendedAction {
  action_id: string;
  cluster_id: string;
  brand: Brand | string;
  action_type: ActionType | string;
  business_area_owner?: string | null;
  owner_team?: string | null;
  title: string;
  description?: string | null;
  generated_content?: string | null;
  why_now?: string | null;
  expected_impact?: string | null;
  priority_rank?: number | null;
  status: ActionStatus | string;
  created_at?: string;
  updated_at?: string;
}

// ---------------------------------------------------------------------------
// Asistente
// ---------------------------------------------------------------------------
export type AskEvent =
  | "session"
  | "token"
  | "tool_call"
  | "tool_result"
  | "final"
  | "error";

export interface AskChunk {
  event: AskEvent;
  data: Record<string, unknown>;
}

export interface ChatMessage {
  message_id: string;
  session_id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string;
  tool_name?: string | null;
  tool_input_json?: string | null;
  tool_output_json?: string | null;
  created_at?: string;
}

// ---------------------------------------------------------------------------
// Clasificación en vivo
// ---------------------------------------------------------------------------
export interface ClassifyOneRequest {
  text: string;
  brand?: Brand | string;
  source?: string;
  location_name?: string;
  city?: string;
  province?: string;
  rating?: number;
  review_date?: string;
}

export interface ClassifyOneResponse {
  service_type?: string;
  issue_area?: string;
  main_topic?: string;
  customer_stage?: string;
  touchpoint?: string;
  sentiment?: Sentiment;
  severity?: Severity;
  action_recommended?: string;
  confidence_score?: number;
  objection_detected?: string | null;
  motivator_detected?: string | null;
  frustration_detected?: string | null;
  customer_language_phrase?: string | null;
  public_reply?: string | null;
  latency_ms?: number;
  model?: string;
}
