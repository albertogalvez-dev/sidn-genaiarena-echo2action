# FeedBack2Action — backend

Motor que convierte reseñas reales del grupo **MasOrange** (Orange, Jazztel, Yoigo, MasMovil, Neksus) en **hallazgos y acciones priorizadas** para negocio, con un asistente conversacional con memoria y un piloto de tiendas físicas en Granada.

## TL;DR

- Piloto geográfico: **Granada**. Incluye 25 tiendas físicas (Orange + Neksus) con reseñas reales de Google Maps + CSVs de Trustpilot y Google Play para todo el grupo.
- FastAPI con endpoints REST para el dashboard, mapa de Granada y `/api/ask` SSE para el asistente.
- Capa de almacenamiento dual: `LocalStore` (JSONL, sin GCP) y `BigQueryStore` (USE_BIGQUERY=true).
- Clasificación dual: `VertexClassifier` (Gemini 2.5 Flash Lite con JSON schema, §5.1 taxonomía cerrada) o `RuleClassifier` determinista offline.
- Asistente dual: `VertexAssistant` con tool calling nativo sobre las 5 herramientas canónicas (§5.5) o `OfflineAssistant` (mismas tools, reglas deterministas).
- Todo funciona con o sin credenciales GCP.

## Arranque rapido (modo OFFLINE)

Sin GCP, solo con los CSV ya comiteados:

```bash
cd backend
pip install -r requirements.txt --break-system-packages
cp .env.example .env          # USE_BIGQUERY=false · USE_VERTEX=false por defecto
make pipeline-full            # ingest -> classify -> cluster -> actions -> geocode
make dev                      # uvicorn en :8765
make smoke                    # end-to-end check de los endpoints
```

El frontend puede apuntar a `http://localhost:8765` y ver ya el dashboard completo, el mapa de Granada y el asistente con los datos reales.

## Arranque con GCP (modo LIVE)

1. `cp .env.example .env` y ajusta `GCP_PROJECT_ID=sidn-genaiarena-sandbox`, `USE_BIGQUERY=true`, `USE_VERTEX=true`.
2. `gcloud auth application-default login` (o `GOOGLE_APPLICATION_CREDENTIALS`).
3. `make bq-schema` — aplica el DDL al dataset `feedback2action_granada`.
4. `make bq-load` — stage de los 3 CSV + INSERT en `raw_feedback` (idempotente).
5. `make pipeline-full` — ingest + classify (Gemini) + cluster (impact_score) + actions + geocode.
6. `make dev` y apunta el frontend. `make smoke` valida el backend completo.

## Targets principales

| Target             | Acción |
|--------------------|--------|
| `make dev`         | uvicorn reload en :8765 |
| `make health`      | curl `/api/health` |
| `make ingest`      | Raw → `core_feedback_master` (sin classification) |
| `make classify`    | Vertex classifica filas no clasificadas (batch) |
| `make cluster`     | Construye `insight_clusters` rankeados por impact_score |
| `make actions`     | Genera `recommended_actions` por cluster |
| `make geocode`     | Geocodifica tiendas de Granada → `data/warehouse/stores_granada.jsonl` |
| `make pipeline-full` | Cadena completa ingest→classify→cluster→actions→geocode |
| `make bq-schema`   | Aplica DDL sustituyendo `${DATASET}` por `$(BQ_DATASET)` |
| `make bq-load`     | bq load de los CSV staging + MERGE a `raw_feedback` |
| `make smoke`       | Smoke test HTTP de todos los endpoints |
| `make deploy`      | `gcloud run deploy` con las env vars LIVE |

## Estructura

```
backend/
├─ app/
│  ├─ main.py                 # FastAPI factory + routers
│  ├─ settings.py             # env tipado (USE_BIGQUERY, USE_VERTEX, BQ_DATASET, ...)
│  ├─ models.py               # pydantic (§5.1 enums + CoreFeedback + ChatMessage)
│  ├─ sources/                # CSVSource + GoogleMapsGranadaSource + GBP/Places stubs
│  ├─ storage/                # LocalStore (JSONL) + BigQueryStore + factory
│  ├─ pipeline/
│  │   ├─ ingestor.py          # Raw -> core_feedback_master
│  │   ├─ classifier.py        # VertexClassifier + RuleClassifier (§5.1 taxonomía)
│  │   ├─ classify_batch.py    # Clasifica rows IS NULL main_topic
│  │   ├─ cluster_and_label.py # Agrupa por (service_type,issue_area,main_topic,stage)
│  │   ├─ generate_actions.py  # Vertex → 4-6 acciones por cluster
│  │   ├─ geocode_stores.py    # Nominatim / fallback circular
│  │   └─ smoke_test.py        # CLI urllib-only que prueba endpoints
│  ├─ assistant/              # engine (Vertex/Offline) + 5 tools canónicas
│  └─ api/                    # dashboard.py + chat.py + pipeline.py
├─ bigquery/
│  ├─ schema.sql              # 7 tablas + 3 views, ${DATASET}-parametrizado
│  └─ load_raw_from_csv.sh    # Load idempotente de los 3 CSVs
├─ collectors/                # trustpilot + google-play scrapers
├─ data/raw/                  # CSVs reales (Trustpilot, Play, Google Maps Granada)
├─ Dockerfile                 # Cloud Run ready (8080)
├─ Makefile
└─ requirements.txt
```

## Endpoints REST

| Método | Ruta | Propósito |
|--------|------|-----------|
| GET    | `/api/health`                          | ping + modo (vertex/offline) |
| GET    | `/api/brands`                          | marcas + volumen |
| GET    | `/api/overview?brand=&days=`           | KPIs hero panel + severity_split |
| GET    | `/api/trend?brand=&days=`              | serie temporal |
| GET    | `/api/heatmap/touchpoints?brand=`      | mapa de calor de fricción |
| GET    | `/api/leaderboard?brand=&limit=`       | ranking de clusters |
| GET    | `/api/clusters?brand=&limit=`          | listado de clusters |
| GET    | `/api/clusters/{id}`                   | detalle + evidencia + acciones |
| GET    | `/api/clusters/{id}/feedback?limit=`   | muestras de reseñas |
| GET    | `/api/actions?brand=&status=&limit=`   | acciones recomendadas |
| PATCH  | `/api/actions/{id}?new_status=`        | cambiar estado |
| GET    | `/api/stores/granada`                  | tiendas del piloto (mapa) |
| GET    | `/api/stores/{id}`                     | tienda + últimas 10 reseñas |
| POST   | `/api/pipeline/classify-one`           | clasifica LIVE una reseña demo |
| POST   | `/api/pipeline/full`                   | compat legacy (ingest+cluster+actions) |
| POST   | `/api/ask` (SSE)                       | asistente con memoria |
| GET    | `/api/sessions/{id}/messages`          | transcripción del hilo |

## Asistente — 5 herramientas canónicas (§5.5)

- `get_overview(brand?, days?)` — KPIs agregados
- `get_top_clusters(brand?, limit?)` — rank por impact_score
- `get_cluster_detail(cluster_id)` — cluster + evidencia + acciones
- `get_store_worst(province?, city?, limit?)` — peores tiendas físicas
- `generate_public_reply(feedback_id)` — respuesta pública empática

Cada conversación persiste en `chat_sessions` + `chat_messages`. Memoria = `summary rodante + últimos N turnos verbatim` (`MAX_HISTORY_MESSAGES`, default 16). El frontend guarda el `session_id` en `sessionStorage`.

## Variables de entorno

Ver `.env.example`. Las que conmutan modo:

| Var              | Default                        | Rol |
|------------------|--------------------------------|-----|
| `USE_BIGQUERY`   | `false`                        | `true` → BigQueryStore |
| `USE_VERTEX`     | `false`                        | `true` → VertexClassifier + VertexAssistant |
| `GCP_PROJECT_ID` | `sidn-genaiarena-sandbox`      | proyecto |
| `VERTEX_LOCATION`| `europe-west4`                 | region Vertex |
| `BQ_DATASET`     | `feedback2action_granada`      | dataset BQ |
| `VERTEX_LLM_MODEL` | `gemini-2.5-flash-lite`      | modelo Vertex |
| `CORS_ORIGINS`   | `http://localhost:3000,...`    | lista separada por comas |

## Despliegue en Cloud Run

```bash
make deploy PROJECT=sidn-genaiarena-sandbox REGION=europe-west4
```

El `Dockerfile` expone `8080` y usa `uvicorn` directamente. El servicio hereda las credenciales de la service account de Cloud Run, sin JSONs montados.
