# ============================================================================
# FeedBack2Action · backend Makefile
# Convenience targets for local dev, pipeline runs and Cloud Run deploys.
# Run `make help` for the full list.
# ============================================================================

PYTHON      ?= python3
PIP         ?= $(PYTHON) -m pip
PORT        ?= 8765

PROJECT     ?= sidn-genaiarena-sandbox
REGION      ?= europe-west4
BQ_DATASET  ?= feedback2action_granada
BQ_LOCATION ?= EU

SERVICE     ?= echo2action-backend
IMAGE       ?= gcr.io/$(PROJECT)/$(SERVICE):local

.PHONY: help install dev health \
        ingest classify cluster actions geocode pipeline pipeline-full \
        smoke \
        bq-schema bq-load \
        docker-build docker-run deploy \
        clean-warehouse

help:
	@echo "FeedBack2Action backend — main targets:"
	@echo "  install           Install Python deps"
	@echo "  dev               Run uvicorn reload server on :$(PORT)"
	@echo "  health            Curl /api/health"
	@echo ""
	@echo "  ingest            Normalize raw sources -> core_feedback_master"
	@echo "  classify          Vertex-classify un-classified rows"
	@echo "  cluster           Build insight_clusters (impact-score ranked)"
	@echo "  actions           Generate recommended_actions per cluster"
	@echo "  geocode           Geocode granada stores -> warehouse JSONL"
	@echo "  pipeline-full     ingest -> classify -> cluster -> actions -> geocode"
	@echo ""
	@echo "  bq-schema         Apply BigQuery DDL (dataset=$(BQ_DATASET))"
	@echo "  bq-load           Load raw CSVs into BigQuery"
	@echo "  smoke             End-to-end HTTP smoke test against the backend"
	@echo ""
	@echo "  docker-build / docker-run / deploy (Cloud Run)"

# ---- Setup ----------------------------------------------------------------
install:
	$(PIP) install -r requirements.txt --break-system-packages

# ---- Local server ---------------------------------------------------------
dev:
	$(PYTHON) -m uvicorn app.main:app --reload --port $(PORT)

health:
	curl -s http://127.0.0.1:$(PORT)/api/health | $(PYTHON) -m json.tool

# ---- Pipeline -------------------------------------------------------------
ingest:
	$(PYTHON) -m app.pipeline.ingestor

classify:
	$(PYTHON) -m app.pipeline.classify_batch

cluster:
	$(PYTHON) -m app.pipeline.cluster_and_label --min-size 5

actions:
	$(PYTHON) -m app.pipeline.generate_actions --top 20

geocode:
	$(PYTHON) -m app.pipeline.geocode_stores

# Legacy shim (kept so older docs keep working)
pipeline: ingest classify cluster actions

# Full demo-ready pipeline: raw -> core -> classified -> clusters -> actions -> geocode
pipeline-full: ingest classify cluster actions geocode
	@echo ""
	@echo "pipeline-full done. Start the server with: make dev"

smoke:
	$(PYTHON) -m app.pipeline.smoke_test --host http://127.0.0.1:$(PORT)

clean-warehouse:
	rm -f data/warehouse/*.jsonl || true

# ---- BigQuery -------------------------------------------------------------
# Substitute ${DATASET} in schema.sql with $(BQ_DATASET) before piping to bq.
bq-schema:
	@echo "Applying DDL to $(PROJECT):$(BQ_DATASET) (location=$(BQ_LOCATION))"
	@if ! bq --project_id=$(PROJECT) --location=$(BQ_LOCATION) show $(PROJECT):$(BQ_DATASET) >/dev/null 2>&1; then \
	    echo "Creating dataset $(BQ_DATASET)..."; \
	    bq --location=$(BQ_LOCATION) mk -d $(PROJECT):$(BQ_DATASET); \
	fi
	sed 's/$${DATASET}/$(PROJECT).$(BQ_DATASET)/g' bigquery/schema.sql \
	  | bq query --project_id=$(PROJECT) --use_legacy_sql=false --location=$(BQ_LOCATION)

bq-load:
	PROJECT=$(PROJECT) DATASET=$(BQ_DATASET) LOCATION=$(BQ_LOCATION) \
	  bash bigquery/load_raw_from_csv.sh

# ---- Docker / Cloud Run ---------------------------------------------------
docker-build:
	docker build -t $(IMAGE) .

docker-run: docker-build
	docker run --rm -p 8080:8080 --env-file .env $(IMAGE)

deploy:
	gcloud run deploy $(SERVICE) \
	  --project $(PROJECT) --region $(REGION) \
	  --source . --allow-unauthenticated \
	  --set-env-vars USE_BIGQUERY=true,USE_VERTEX=true,GCP_PROJECT_ID=$(PROJECT),BQ_DATASET=$(BQ_DATASET)
