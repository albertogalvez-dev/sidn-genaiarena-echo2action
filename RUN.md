# FeedBack2Action — RUN.md

Guía operativa de Alberto para dejar el MVP listo y correr la demo de mañana (2026-04-22) contra BigQuery + Vertex AI en vivo.

Esto mapea 1 a 1 los slots A1-A13 del §8.2 del `docs/PLAN_MVP_DEFINITIVO.md`.

---

## 0. Pre-flight (antes de empezar)

Comprueba que tienes disponibles:

- [ ] Una terminal local con `python3 >= 3.11`, `node >= 20`, `gcloud`, `bq`, `gh`.
- [ ] Acceso al proyecto GCP `sidn-genaiarena-sandbox` con los permisos:
  - `roles/bigquery.dataEditor` + `roles/bigquery.jobUser` (confirmado funcionando)
  - `roles/aiplatform.user` (concedido por el admin)
  - API `aiplatform.googleapis.com` habilitada en el proyecto
- [ ] Conexión decente a internet (las llamadas Vertex van contra `europe-west4`).
- [ ] 2 GB libres en disco (el warehouse local puede crecer si haces pruebas en offline).

---

## A1 — Credenciales y APIs (15 min)

```bash
cd /ruta/al/repo/main

# Autenticación para librerías Python (google-cloud-bigquery + vertexai)
gcloud auth application-default login

# Elige el proyecto por defecto
gcloud config set project sidn-genaiarena-sandbox

# Verifica que ambas APIs están habilitadas
gcloud services list --enabled --project=sidn-genaiarena-sandbox \
  | grep -E "bigquery|aiplatform"
# Debe mostrar:
#   bigquery.googleapis.com
#   aiplatform.googleapis.com

# Smoke test Vertex en vivo (should return "Hola"):
curl -s -X POST \
  -H "Authorization: Bearer $(gcloud auth application-default print-access-token)" \
  -H "Content-Type: application/json" \
  "https://europe-west4-aiplatform.googleapis.com/v1/projects/sidn-genaiarena-sandbox/locations/europe-west4/publishers/google/models/gemini-2.5-flash-lite:generateContent" \
  -d '{"contents":[{"role":"user","parts":[{"text":"Di hola en una palabra."}]}]}' \
  | python3 -m json.tool | head -30
```

Si el `curl` devuelve un JSON con `candidates[0].content.parts[0].text` ≈ "Hola", Vertex está OK.

---

## A2 — Backend: instalar dependencias (10 min)

```bash
cd backend
cp .env.example .env   # ya trae los defaults buenos

# Edita .env y pon:
#   USE_BIGQUERY=true
#   USE_VERTEX=true
#   GCP_PROJECT_ID=sidn-genaiarena-sandbox
#   BQ_DATASET=feedback2action_granada
#   BQ_LOCATION=EU
#   VERTEX_LOCATION=europe-west4
#   VERTEX_LLM_MODEL=gemini-2.5-flash-lite

make install
# equivalente a: pip install -r requirements.txt --break-system-packages
```

---

## A3 — BigQuery schema (10 min)

```bash
cd backend
make bq-schema
# Crea dataset feedback2action_granada en EU si no existe.
# Aplica bigquery/schema.sql (7 tablas + 3 views).
```

### CP1 — verificación

```bash
bq --project_id=sidn-genaiarena-sandbox ls feedback2action_granada
# Debe listar: chat_messages, chat_sessions, core_feedback_master,
# import_runs, insight_clusters, raw_feedback, recommended_actions,
# v_overview_by_brand, v_clusters_ranked, v_stores_granada.
```

---

## A4 — Carga de reseñas a raw_feedback (20 min)

```bash
cd backend
make bq-load
# Sube:
#   granada_store_reviews.csv   → ~3.542 filas
#   google_play_reviews.csv     → ~18.850 filas
#   trustpilot_reviews.csv      → 800 filas
# MERGE idempotente: puedes re-ejecutarlo sin duplicar.
```

### CP1bis — verificación

```bash
bq query --project_id=sidn-genaiarena-sandbox --use_legacy_sql=false \
  "SELECT source, COUNT(*) AS n
   FROM \`sidn-genaiarena-sandbox.feedback2action_granada.raw_feedback\`
   GROUP BY source ORDER BY n DESC"
# Esperado: google_play ~18.8k, google_reviews ~3.5k, trustpilot ~800.
```

---

## A5 — Clasificación con Vertex AI (60–90 min, en background)

Lanza la clasificación en paralelo mientras sigues con A6-A8:

```bash
cd backend
make ingest     # normaliza raw → core_feedback_master (sin clasificar aún)
make classify & # Vertex Gemini 2.5 Flash Lite, en batches, con retry exponencial
CLASSIFY_PID=$!
echo "classify corriendo con PID $CLASSIFY_PID"
```

Para ver progreso:

```bash
tail -f backend/classify.log   # si el script escribe log; si no:
jobs; ps -p $CLASSIFY_PID
```

Puedes cortar y reanudar: el script es idempotente (solo toca filas con `main_topic IS NULL`).

### CP2 — muestreo cuando termine

```bash
bq query --project_id=sidn-genaiarena-sandbox --use_legacy_sql=false \
  "SELECT brand, main_topic, severity, sentiment, LEFT(review_text, 80) AS txt
   FROM \`sidn-genaiarena-sandbox.feedback2action_granada.core_feedback_master\`
   WHERE main_topic IS NOT NULL
   ORDER BY RAND() LIMIT 10"
# Comprueba que los 10 labels tienen sentido respecto al texto.
```

---

## A6 — Clustering + labels (15 min)

```bash
cd backend
make cluster
# - SQL groupby brand/service/issue/main_topic/stage con HAVING >= 5 reseñas.
# - Vertex genera el cluster_label humano y elige 3 evidence_example_ids.
# - Calcula impact_score = log(n+1) * avg_severity * max(0, Δrating_global).
```

### CP3a — verificación

```bash
bq query --project_id=sidn-genaiarena-sandbox --use_legacy_sql=false \
  "SELECT cluster_label, review_count, avg_rating, avg_severity_score,
          ROUND(impact_score, 2) AS impact, priority_rank
   FROM \`sidn-genaiarena-sandbox.feedback2action_granada.insight_clusters\`
   ORDER BY impact_score DESC LIMIT 10"
```

Debes ver ≥ 15 clusters y el TOP-1 debería ser el de primera factura / unexpected_charge (si el dataset contiene suficientes casos; si no, otro relacionado con billing o support).

---

## A7 — Acciones por cluster (20 min)

```bash
cd backend
make actions
# Para los top-20 clusters por impact_score, llama a Vertex con el prompt §5.4
# y genera: faq, copy_improvement, ad_hook, cx_recommendation,
# opcional public_reply (si severidad alta) y ab_test (si hay hipótesis clara).
```

### CP3b — verificación

```bash
bq query --project_id=sidn-genaiarena-sandbox --use_legacy_sql=false \
  "SELECT cluster_id, action_type, COUNT(*) AS n
   FROM \`sidn-genaiarena-sandbox.feedback2action_granada.recommended_actions\`
   GROUP BY cluster_id, action_type
   ORDER BY cluster_id, action_type"
# Esperado: ≥ 4 acciones por cluster top-10, ≥ 80 filas totales.
```

---

## A8 — Geocodificar tiendas Granada (10 min)

```bash
cd backend
make geocode
# Lee granada_orange_stores.csv + granada_neksus_stores.csv.
# Geocodifica con Nominatim (gratis, sin API key) las que no tengan lat/lng.
# Output: data/warehouse/stores_granada.jsonl (15 tiendas con coordenadas).
```

Fallback automático: si Nominatim falla o no hay red, el script reparte las tiendas en un círculo alrededor de Granada (37.1773, -3.5986) — demo-safe pero aproximado. Mira el log para confirmar si usó Nominatim o el fallback.

---

## A9 — Frontend: levantar Next.js (10 min)

En otra terminal:

```bash
cd frontend
cp .env.local.example .env.local
# Asegúrate de que dice:
#   NEXT_PUBLIC_API_URL=http://localhost:8765

npm install   # primera vez
npm run dev
# → http://localhost:3000
```

En paralelo, deja el backend corriendo:

```bash
cd backend
make dev   # uvicorn :8765
```

### CP4 — checklist visual

- [ ] `/` (Overview) muestra 22k reseñas, rating medio, % negativas, mapa de Granada con 15 pins, trend chart semanal.
- [ ] `/insights` muestra top-3 cards con evidencia verbatim y 4-6 acciones IA por card.
- [ ] `/review-explorer` muestra tabla con reseñas reales, filtros funcionan, click en fila abre drawer.
- [ ] Dock del asistente (botón flotante) abre drawer, los 4 chips enlatados responden por SSE.
- [ ] El header dice "modo: Vertex online" (no "offline").

Si algo falla, revisa:

```bash
# Backend logs:
tail -f backend/.uvicorn.log   # si lo rediriges; si no, en la terminal donde corre make dev

# Frontend network: F12 en el navegador, pestaña Network, mira que /api/* devuelve 200.
```

---

## A10 — QA end-to-end (60 min)

Ver §10 y §13 del plan. Checklist rápido:

- [ ] Botón "Clasificar con Vertex AI en vivo" en Review Explorer:
  1. Abre una fila, copia la reseña estrella (§10 del plan).
  2. Pulsa el botón "Generar respuesta pública con IA".
  3. Debe devolver JSON con `main_topic: unexpected_charge`, `severity: high` y una respuesta pública en español en < 3 s.
- [ ] Asistente, chip "Genérame un hook contra la confusión en primera factura":
  1. Debe hacer stream SSE visible token a token.
  2. Debe mostrar chip de tool-call `get_top_clusters(brand=Orange, ...)`.
  3. Debe devolver una frase < 80 chars coherente.
- [ ] Map click en pin de Almuñécar → navega a `/review-explorer?store_id=...` y filtra correctamente.
- [ ] Aprobar / Descartar una acción en `/insights` → se refleja en la UI y el `PATCH /api/actions/{id}` devuelve 200.

### CP4 — fix rápidos

Si un endpoint devuelve 500 o shape raro, corre:

```bash
cd backend && make smoke
# Ejecuta el smoke_test.py contra /api/health, /api/overview, /api/clusters,
# /api/feedback, /api/actions, /api/pipeline/classify-one, y un roundtrip de chat.
```

---

## A11 — Ensayo pitch con pptx (60 min)

Abre `docs/FeedBack2Action_pitch.pptx` en vista presentador y sigue `docs/GUION_DEMO.md`.

- Deja `http://localhost:3000` abierto en una pestaña, `http://localhost:8765/api/health` en otra (sanidad del backend).
- Ensaya 2 veces con cronómetro. Total ~7 min incluyendo los 3 SALTOS a web.
- Marca mentalmente los momentos de transición pptx → web → pptx.

### CP5 — sello final

- [ ] El timing completo cae ≤ 7:30.
- [ ] Los 3 saltos fluyen sin buscar ventanas.
- [ ] Sabes qué decir si se cae Vertex (cambia a `USE_VERTEX=false`, reinicia `make dev`, el asistente pasa a modo offline y se sigue demostrando).

---

## A12 — Buffer (2 h)

Tiempo libre para:
- Cambiar copy si algo suena raro.
- Añadir screenshots a las slides si alguna transición a web es incómoda.
- Probar desde cero en una tercera máquina (importantísimo si puedes).

---

## A13 — Presentación

Tips de último minuto:

- **Antes de entrar:** silencia el móvil, cierra Slack/Discord/Telegram, cierra notificaciones del SO.
- **Ventanas abiertas:** pptx en pantalla completa en P2 (proyector) con vista presentador en P1; Chrome con las 2 pestañas (front + health) en P1.
- **Backend + frontend ya corriendo** en terminales minimizadas. NO reinicies nada al empezar.
- **La reseña estrella** está en `docs/GUION_DEMO.md` — tenla en una nota sticky o en el portapapeles lista para pegar en el input del Live Vertex.
- **Si Vertex cae en medio:** di la frase `"dejadme enseñaros el modo offline"`, en otra terminal `sed -i 's/USE_VERTEX=true/USE_VERTEX=false/' backend/.env && touch backend/app/main.py` (el `--reload` recarga solo) y continúa. El OfflineAssistant responde con reglas deterministas razonables.
- **Si BigQuery cae:** `sed -i 's/USE_BIGQUERY=true/USE_BIGQUERY=false/' backend/.env`, el LocalStore JSONL ya tiene los datos.

---

## Targets del Makefile (cheatsheet)

| Target | Qué hace |
|---|---|
| `make install` | pip install requirements |
| `make dev` | uvicorn :8765 con reload |
| `make health` | curl /api/health bonito |
| `make bq-schema` | Aplica DDL a `feedback2action_granada` |
| `make bq-load` | Sube CSV reales a `raw_feedback` |
| `make ingest` | Normaliza raw → core_feedback_master (sin IA) |
| `make classify` | Vertex clasificación batch |
| `make cluster` | SQL clustering + Vertex labels + impact_score |
| `make actions` | Vertex genera acciones por top-20 clusters |
| `make geocode` | Nominatim → stores_granada.jsonl |
| `make pipeline-full` | ingest → classify → cluster → actions → geocode |
| `make smoke` | HTTP smoke test end-to-end |
| `make deploy` | gcloud run deploy a Cloud Run (opcional, si da tiempo) |

---

## Variables de entorno clave

### Backend (`backend/.env`)

```
USE_BIGQUERY=true           # false → LocalStore JSONL
USE_VERTEX=true             # false → RuleClassifier + OfflineAssistant

GCP_PROJECT_ID=sidn-genaiarena-sandbox
BQ_DATASET=feedback2action_granada
BQ_LOCATION=EU

VERTEX_LOCATION=europe-west4
VERTEX_LLM_MODEL=gemini-2.5-flash-lite

MAX_HISTORY_MESSAGES=16
CORS_ORIGINS=http://localhost:3000,http://localhost:3001
```

### Frontend (`frontend/.env.local`)

```
NEXT_PUBLIC_API_URL=http://localhost:8765
```

---

## Troubleshooting rápido

| Síntoma | Causa probable | Fix |
|---|---|---|
| `403 aiplatform.googleapis.com` | API no habilitada o rol faltante | `gcloud services enable aiplatform.googleapis.com` + rol `roles/aiplatform.user` |
| `404 Dataset not found` | Te saltaste A3 | `make bq-schema` |
| `GET /api/overview` devuelve 0 reseñas | Te saltaste A4 o A5 | `make bq-load && make classify` |
| Mapa sin pins | Te saltaste A8 | `make geocode` |
| Asistente dice "modo: offline" aunque USE_VERTEX=true | No hay credenciales ADC | `gcloud auth application-default login` |
| Frontend 500 en /api/feedback | Backend no arrancó | Mira la terminal de `make dev` |
| Vertex da `RESOURCE_EXHAUSTED` | rate limit | Espera 60s; el classify_batch reintenta con backoff automáticamente |

---

## Definition of done

Antes de cerrar la portátil la noche del 21:

- [ ] BigQuery con las 7 tablas y > 20k reseñas en `raw_feedback`.
- [ ] > 20k filas en `core_feedback_master` con `main_topic` NOT NULL.
- [ ] ≥ 15 clusters en `insight_clusters`, top-3 con `impact_score` calculado.
- [ ] ≥ 80 filas en `recommended_actions`.
- [ ] 15 tiendas en `data/warehouse/stores_granada.jsonl` con lat/lng.
- [ ] `http://localhost:3000` navegable en las 3 pantallas con datos reales.
- [ ] Live Vertex funciona en Review Explorer con la reseña estrella.
- [ ] Asistente responde a los 4 chips enlatados.
- [ ] `docs/FeedBack2Action_pitch.pptx` ensayado 2 veces.
- [ ] Backup: `make pipeline-full` ejecutado con `USE_VERTEX=false` al menos 1 vez — demuestra que el fallback funciona (por si el día de la demo hay que bajarlo en vivo).

---

*Si algo se cae el día de la demo, respira, abre `docs/GUION_DEMO.md` sección "Plan B si algo falla", y ejecuta una de las 3 opciones documentadas. Tienes una salida para cada fallo.*
