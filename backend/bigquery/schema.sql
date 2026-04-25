-- ======================================================================
-- FeedBack2Action · BigQuery schema
-- Dataset:  ${DATASET}          (default: feedback2action_granada)
-- Location: EU  (dataset created in europe-west4)
-- Project:  sidn-genaiarena-sandbox
-- ======================================================================
-- Idempotent DDL. Safe to re-run.
-- The Makefile target `bq-schema` substitutes ${DATASET} before execution.
-- Standard SQL. Partitioning + clustering tuned for the MVP query patterns.
-- ======================================================================


-- ----------------------------------------------------------------------
-- 1) import_runs — trazabilidad de cada ejecucion del pipeline
-- ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `${DATASET}.import_runs` (
    import_run_id       STRING NOT NULL,        -- uuid, PK
    source              STRING NOT NULL,        -- google_reviews | google_play | trustpilot
    brand               STRING,                 -- Orange | Jazztel | Yoigo | MasMovil | Neksus | NULL for multi-brand
    status              STRING NOT NULL,        -- running | ok | failed
    started_at          TIMESTAMP NOT NULL,
    finished_at         TIMESTAMP,
    records_raw         INT64,
    records_normalized  INT64,
    error_message       STRING
)
PARTITION BY DATE(started_at)
CLUSTER BY source, brand;


-- ----------------------------------------------------------------------
-- 2) raw_feedback — payload original, sin tocar
-- ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `${DATASET}.raw_feedback` (
    raw_id              STRING NOT NULL,        -- uuid, PK
    import_run_id       STRING NOT NULL,        -- FK -> import_runs
    source              STRING NOT NULL,        -- google_reviews | google_play | trustpilot
    brand               STRING NOT NULL,
    source_record_id    STRING,                 -- provider id (reviewId / tp id / place review id)
    location_name       STRING,                 -- store name when applicable
    source_url          STRING,
    raw_payload_json    JSON,                   -- payload original sin tocar
    ingested_at         TIMESTAMP NOT NULL
)
PARTITION BY DATE(ingested_at)
CLUSTER BY brand, source;


-- ----------------------------------------------------------------------
-- 3) core_feedback_master — tabla maestra normalizada + enriquecida
-- ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `${DATASET}.core_feedback_master` (
    -- Identifiers
    feedback_id                 STRING NOT NULL,   -- uuid, PK
    import_run_id               STRING,
    raw_id                      STRING,
    source                      STRING NOT NULL,   -- google_reviews | google_play | trustpilot
    source_record_id            STRING,

    -- Brand / company / location
    brand                       STRING NOT NULL,
    company_group               STRING,            -- MasOrange
    location_name               STRING,
    province                    STRING,
    city                        STRING,
    latitude                    FLOAT64,
    longitude                   FLOAT64,
    touchpoint                  STRING,            -- physical_store | app | web | customer_support | technician_visit | call_center

    -- Core review content
    review_date                 DATE,
    review_timestamp            TIMESTAMP,
    rating                      INT64,
    review_title                STRING,
    review_text                 STRING,
    clean_text                  STRING,
    language                    STRING,
    text_length                 INT64,
    source_url                  STRING,
    imported_at                 TIMESTAMP,
    author_has_multiple_reviews BOOL,
    has_owner_response          BOOL,
    owner_response_text         STRING,

    -- Classification (Vertex AI)
    service_type                STRING,            -- fiber | mobile | convergent_pack | tv | billing | customer_support | store | app_management | general
    issue_area                  STRING,            -- billing | support | network | sales | installation | portability | app | store_experience
    main_topic                  STRING,            -- unexpected_charge | billing_error | misleading_offer | outage | ...
    customer_stage              STRING,            -- acquisition | onboarding | daily_use | support | renewal | cancellation | post_resolution
    sentiment                   STRING,            -- positive | neutral | negative | mixed
    severity                    STRING,            -- low | medium | high | critical
    action_recommended          STRING,            -- no_action | reply_publicly | review_sales_process | ...
    confidence_score            FLOAT64,           -- 0..1

    -- Insight fields
    objection_detected          STRING,
    motivator_detected          STRING,
    frustration_detected        STRING,
    customer_language_phrase    STRING,
    repeated_theme              STRING,
    cluster_id                  STRING,
    impact_score                FLOAT64,
    priority_rank               INT64,

    -- Pipeline metadata
    classified_at               TIMESTAMP,
    model_version               STRING
)
PARTITION BY review_date
CLUSTER BY brand, main_topic, severity;


-- ----------------------------------------------------------------------
-- 4) insight_clusters — patrones repetidos priorizados
-- ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `${DATASET}.insight_clusters` (
    cluster_id            STRING NOT NULL,          -- PK
    brand                 STRING NOT NULL,
    service_type          STRING,
    issue_area            STRING,
    main_topic            STRING,
    customer_stage        STRING,
    cluster_label         STRING,                   -- frase humana en español
    review_count          INT64,
    avg_rating            FLOAT64,
    avg_severity_score    FLOAT64,                  -- 1..4
    impact_score          FLOAT64,
    priority_rank         INT64,
    evidence_example_ids  ARRAY<STRING>,            -- 3 feedback_id verbatim
    created_at            TIMESTAMP NOT NULL,
    model_version         STRING
)
PARTITION BY DATE(created_at)
CLUSTER BY brand, main_topic;


-- ----------------------------------------------------------------------
-- 5) recommended_actions — acciones generadas por Vertex por cluster
-- ----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `${DATASET}.recommended_actions` (
    action_id            STRING NOT NULL,           -- PK
    cluster_id           STRING NOT NULL,           -- FK -> insight_clusters
    brand                STRING NOT NULL,
    action_type          STRING NOT NULL,           -- faq | copy_improvement | ad_hook | ab_test | public_reply | cx_recommendation
    business_area_owner  STRING,                    -- marketing | CX | retail | soporte | producto
    title                STRING,
    description          STRING,
    generated_content    STRING,
    why_now              STRING,
    expected_impact      STRING,
    priority_rank        INT64,
    status               STRING NOT NULL,           -- new | in_review | approved | dismissed
    created_at           TIMESTAMP NOT NULL,
    model_version        STRING
)
PARTITION BY DATE(created_at)
CLUSTER BY brand, status, action_type;


-- ======================================================================
-- Views
-- ======================================================================

-- v_overview_by_brand: KPIs por marca (volumen, rating medio, % negativas, top_main_topic)
CREATE OR REPLACE VIEW `${DATASET}.v_overview_by_brand` AS
WITH base AS (
  SELECT
    brand,
    rating,
    sentiment,
    main_topic
  FROM `${DATASET}.core_feedback_master`
  WHERE review_date IS NULL
     OR review_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 365 DAY)
),
topics AS (
  SELECT brand, main_topic, COUNT(*) AS n
  FROM base
  WHERE main_topic IS NOT NULL AND main_topic NOT IN ('good_attention', 'good_price')
  GROUP BY brand, main_topic
),
top_per_brand AS (
  SELECT brand, ARRAY_AGG(main_topic ORDER BY n DESC LIMIT 1)[OFFSET(0)] AS top_main_topic
  FROM topics
  GROUP BY brand
)
SELECT
  b.brand,
  COUNT(*)                                                     AS review_count,
  AVG(b.rating)                                                AS avg_rating,
  SAFE_DIVIDE(COUNTIF(b.sentiment = 'negative'), COUNT(*))     AS pct_negative,
  SAFE_DIVIDE(COUNTIF(b.sentiment = 'positive'), COUNT(*))     AS pct_positive,
  t.top_main_topic
FROM base b
LEFT JOIN top_per_brand t USING (brand)
GROUP BY b.brand, t.top_main_topic;


-- v_clusters_ranked: clusters + rank por impact_score
CREATE OR REPLACE VIEW `${DATASET}.v_clusters_ranked` AS
SELECT
  cluster_id,
  brand,
  service_type,
  issue_area,
  main_topic,
  customer_stage,
  cluster_label,
  review_count,
  avg_rating,
  avg_severity_score,
  impact_score,
  ROW_NUMBER() OVER (PARTITION BY brand ORDER BY impact_score DESC) AS rank_in_brand,
  ROW_NUMBER() OVER (ORDER BY impact_score DESC)                    AS rank_global,
  evidence_example_ids,
  created_at
FROM `${DATASET}.insight_clusters`;


-- v_stores_granada: agregado por tienda con lat/lng + stats, solo Granada
CREATE OR REPLACE VIEW `${DATASET}.v_stores_granada` AS
WITH agg AS (
  SELECT
    location_name,
    ANY_VALUE(brand)     AS brand,
    ANY_VALUE(city)      AS city,
    ANY_VALUE(province)  AS province,
    ANY_VALUE(latitude)  AS latitude,
    ANY_VALUE(longitude) AS longitude,
    COUNT(*)             AS review_count,
    AVG(rating)          AS avg_rating,
    AVG(CASE severity
          WHEN 'low' THEN 1
          WHEN 'medium' THEN 2
          WHEN 'high' THEN 3
          WHEN 'critical' THEN 4
        END)             AS avg_severity_score,
    SAFE_DIVIDE(COUNTIF(sentiment='negative'), COUNT(*)) AS pct_negative
  FROM `${DATASET}.core_feedback_master`
  WHERE touchpoint = 'physical_store'
    AND province = 'Granada'
    AND location_name IS NOT NULL
  GROUP BY location_name
),
top_topic AS (
  SELECT
    location_name,
    ARRAY_AGG(main_topic ORDER BY n DESC LIMIT 1)[OFFSET(0)] AS top_issue
  FROM (
    SELECT location_name, main_topic, COUNT(*) AS n
    FROM `${DATASET}.core_feedback_master`
    WHERE touchpoint = 'physical_store'
      AND province = 'Granada'
      AND main_topic IS NOT NULL
      AND main_topic NOT IN ('good_attention', 'good_price')
    GROUP BY location_name, main_topic
  )
  GROUP BY location_name
)
SELECT
  a.location_name AS store_name,
  a.brand,
  a.city,
  a.province,
  a.latitude,
  a.longitude,
  a.review_count,
  a.avg_rating,
  a.avg_severity_score,
  a.pct_negative,
  t.top_issue
FROM agg a
LEFT JOIN top_topic t USING (location_name);
