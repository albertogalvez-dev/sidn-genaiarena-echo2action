#!/usr/bin/env bash
# Load the collected CSVs into BigQuery as raw_feedback rows.
#
# Idempotent: stages each CSV into a `stg_*` table and then INSERTs into
# raw_feedback with a freshly minted raw_id/import_run_id.
#
# Env overrides:
#   PROJECT    (default: sidn-genaiarena-sandbox)
#   DATASET    (default: feedback2action_granada)
#   LOCATION   (default: EU)
#
# Requires:
#   - gcloud auth login (ADC) + bq CLI in PATH
#   - schema.sql already applied (run `make bq-schema` first)

set -euo pipefail

PROJECT="${PROJECT:-sidn-genaiarena-sandbox}"
DATASET="${DATASET:-feedback2action_granada}"
LOCATION="${LOCATION:-EU}"
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA_DIR="$HERE/../data/raw"

echo "Project : $PROJECT"
echo "Dataset : $DATASET"
echo "Source  : $DATA_DIR"

# Create dataset if missing
if ! bq --project_id="$PROJECT" --location="$LOCATION" show "$PROJECT:$DATASET" >/dev/null 2>&1; then
    echo "Creating dataset $DATASET..."
    bq --location="$LOCATION" mk -d "$PROJECT:$DATASET"
fi

# ----------------------------------------------------------------------------
# Stage each CSV into its own staging table
# ----------------------------------------------------------------------------
if [ -f "$DATA_DIR/trustpilot_reviews.csv" ]; then
  echo "Loading Trustpilot CSV..."
  bq load --project_id="$PROJECT" --location="$LOCATION" \
      --source_format=CSV --skip_leading_rows=1 --autodetect --replace \
      "$PROJECT:$DATASET.stg_trustpilot" \
      "$DATA_DIR/trustpilot_reviews.csv"
fi

if [ -f "$DATA_DIR/google_play_reviews.csv" ]; then
  echo "Loading Google Play CSV..."
  bq load --project_id="$PROJECT" --location="$LOCATION" \
      --source_format=CSV --skip_leading_rows=1 --autodetect --replace \
      "$PROJECT:$DATASET.stg_google_play" \
      "$DATA_DIR/google_play_reviews.csv"
fi

if [ -f "$DATA_DIR/granada_store_reviews.csv" ]; then
  echo "Loading Granada store reviews CSV..."
  bq load --project_id="$PROJECT" --location="$LOCATION" \
      --source_format=CSV --skip_leading_rows=1 --autodetect --replace \
      --allow_quoted_newlines \
      "$PROJECT:$DATASET.stg_granada_reviews" \
      "$DATA_DIR/granada_store_reviews.csv"
fi

# ----------------------------------------------------------------------------
# MERGE into import_runs + raw_feedback
# ----------------------------------------------------------------------------
echo "Writing import_runs + raw_feedback..."

bq query --project_id="$PROJECT" --use_legacy_sql=false --location="$LOCATION" "$(cat <<SQL
-- Trustpilot run
INSERT INTO \`$PROJECT.$DATASET.import_runs\`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'trustpilot', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM \`$PROJECT.$DATASET.stg_trustpilot\`
WHERE EXISTS (SELECT 1 FROM \`$PROJECT.$DATASET.stg_trustpilot\`);

INSERT INTO \`$PROJECT.$DATASET.raw_feedback\`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM \`$PROJECT.$DATASET.import_runs\`
   WHERE source='trustpilot' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'trustpilot' AS source,
  CAST(brand AS STRING) AS brand,
  CAST(source_record_id AS STRING) AS source_record_id,
  NULL AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(t)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM \`$PROJECT.$DATASET.stg_trustpilot\` t;

-- Google Play run
INSERT INTO \`$PROJECT.$DATASET.import_runs\`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'google_play', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM \`$PROJECT.$DATASET.stg_google_play\`
WHERE EXISTS (SELECT 1 FROM \`$PROJECT.$DATASET.stg_google_play\`);

INSERT INTO \`$PROJECT.$DATASET.raw_feedback\`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM \`$PROJECT.$DATASET.import_runs\`
   WHERE source='google_play' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'google_play' AS source,
  CAST(brand AS STRING) AS brand,
  CAST(source_record_id AS STRING) AS source_record_id,
  NULL AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(g)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM \`$PROJECT.$DATASET.stg_google_play\` g;

-- Granada store reviews run (physical_store touchpoint, Neksus/Orange mostly)
INSERT INTO \`$PROJECT.$DATASET.import_runs\`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'google_reviews', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM \`$PROJECT.$DATASET.stg_granada_reviews\`
WHERE EXISTS (SELECT 1 FROM \`$PROJECT.$DATASET.stg_granada_reviews\`);

INSERT INTO \`$PROJECT.$DATASET.raw_feedback\`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM \`$PROJECT.$DATASET.import_runs\`
   WHERE source='google_reviews' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'google_reviews' AS source,
  -- brand is inferred from the store name (Neksus by default, Orange/Jazztel/etc when present)
  CASE
    WHEN LOWER(tienda) LIKE '%jazztel%'   THEN 'Jazztel'
    WHEN LOWER(tienda) LIKE '%yoigo%'     THEN 'Yoigo'
    WHEN LOWER(tienda) LIKE '%masmovil%'  THEN 'MasMovil'
    WHEN LOWER(tienda) LIKE '%másmóvil%'  THEN 'MasMovil'
    WHEN LOWER(tienda) LIKE '%orange%'    THEN 'Orange'
    ELSE 'Neksus'
  END AS brand,
  NULL AS source_record_id,
  tienda AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(r)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM \`$PROJECT.$DATASET.stg_granada_reviews\` r;
SQL
)"

echo ""
echo "Done. Quick check:"
echo "  bq query --use_legacy_sql=false 'SELECT source, brand, COUNT(*) AS n FROM \`$PROJECT.$DATASET.raw_feedback\` GROUP BY 1,2 ORDER BY 1,2'"
