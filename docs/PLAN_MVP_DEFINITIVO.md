# FeedBack2Action — Plan MVP definitivo

**Fecha:** 2026-04-21
**Autores:** Alberto + Dani (SIDN / GenAI Arena)
**Estado:** decisiones congeladas, empezar build
**Entrega:** 2026-04-22 (mañana)

---

## 0. TL;DR — decisiones congeladas

| Área | Decisión |
|---|---|
| Nombre | **FeedBack2Action** |
| Claim | *De la voz del cliente a acción* |
| Cliente / piloto | **Grupo MasOrange** (Orange + Jazztel + Yoigo + MasMovil + red Neksus), piloto territorial Granada |
| Escalabilidad | Se explica en slides, no en producto: replicable a otros grupos telco y a otros sectores |
| Fuentes | Google Reviews tiendas Granada (3.542 scrape Dani) + Google Play app Orange (18.850) + Trustpilot (800) ≈ **22.390 reseñas reales** |
| Ventana | Últimos 12 meses (abr 2025 – abr 2026) |
| Stack | Next.js (front) + FastAPI (back) + BigQuery + Vertex AI (Gemini 2.5 Flash Lite) |
| Modo demo | BigQuery y Vertex AI en vivo, pero con datos pre-clasificados + 1 review en directo |
| Pantallas | **3 condensadas**: Overview · Insights+Actions · Review Explorer (+ chat dock lateral) |
| Diseño | Claude-design limpio, acento naranja sutil, español, mapa interactivo de Granada |
| Insights | Top-3 cards con evidencia verbatim + `impact_score` transparente |
| Acciones IA | FAQ · copy comercial · hook ad · test A/B · respuesta pública · recomendación CX/retail con owner |
| Asistente | Chat con memoria (Vertex online, Offline fallback) + 4 chips enlatados |
| Ejemplo estrella | **Confusión en primera factura / cargos inesperados** |
| Equipo | **Alberto ejecuta + valida · Claude (agente) construye 100% del código** |
| Tiempo | ~16 h efectivas de Alberto (tarde-noche 21 + día 22) |
| Presentación | 5 slides + demo web en vivo + Q&A |

---

## 1. Propuesta de valor y posicionamiento

**Problema.** MasOrange acumula feedback real de clientes en tiendas, en Google Play y en Trustpilot. Esa voz del cliente queda dispersa, aislada por canal, sin normalización común y sin traducción a decisiones. Marketing, CX y retail acaban operando "desde dentro" de la marca, no desde lo que el cliente de verdad dice.

**Producto.** FeedBack2Action unifica esa voz, la clasifica por servicio / problema / etapa / severidad, detecta patrones repetidos y devuelve acciones priorizadas listas para usar:

- FAQ sugerida
- mejora de copy comercial
- hook de anuncio
- hipótesis de test A/B
- respuesta pública a reseña crítica
- recomendación operativa para CX / retail / soporte con owner asignado

**Diferencial.** No es un monitor de reseñas ni un dashboard de sentimiento. Es una **plataforma de activación**: cada insight viene con la acción al lado y el área responsable. Arquitectura lista para escalar del piloto Granada a todo MasOrange y, en segunda fase, a cualquier grupo telco o sector con feedback distribuido.

**Posicionamiento en una frase:**
> *FeedBack2Action convierte feedback disperso en activación priorizada.*

---

## 2. Alcance del MVP

### 2.1 Qué sí entra

- 22k reseñas reales de MasOrange ingestadas en BigQuery (raw JSON + tabla normalizada).
- Clasificación semántica completa con Vertex AI (Gemini 2.5 Flash Lite) sobre los 22k registros.
- Clustering de patrones repetidos + priorización por impacto.
- Generación automática de 4 tipos de acciones de negocio por cluster.
- Frontend Next.js de 3 pantallas con mapa de Granada interactivo.
- Asistente conversacional con memoria persistida en `chat_sessions` / `chat_messages`.
- Demo con clasificación Vertex AI EN VIVO sobre 1 reseña nueva pegada a mano.

### 2.2 Qué NO entra (y se menciona en slides como escalable)

- Cobertura geográfica fuera de Granada (el resto de España se menciona en slide de escalabilidad).
- Fuentes adicionales: X/Twitter, tickets internos de CRM, encuestas NPS.
- Modo multi-tenant / self-service para marcas que no sean MasOrange.
- Plan de permisos, roles, auditoría.
- Integraciones outbound (Salesforce, HubSpot, Zendesk).
- Métricas de ROI real (usamos `impact_score` transparente, no euros ficticios).

### 2.3 Decisión de alcance por criterio

| Criterio | Decisión |
|---|---|
| Marca piloto | Grupo MasOrange completo, selector de marca en UI |
| Territorio piloto | Granada (15 tiendas escaneadas por Dani) |
| Fuentes activas | Google Reviews + Google Play + Trustpilot |
| Fuentes desactivadas | App Store, Google Business Profile via API (pendientes de credenciales) |
| Idioma | UI y datos en español |

---

## 3. Arquitectura final

```text
┌────────────────────── Fuentes ──────────────────────┐
│  Google Reviews (Granada)  Google Play  Trustpilot  │
│         scraper Playwright + CSV + JSON             │
└──────────────────────┬──────────────────────────────┘
                       │ ingesta Python
                       ▼
┌────────────── Raw layer (BigQuery) ─────────────────┐
│   raw_feedback  (JSON original, sin tocar contexto) │
│   import_runs   (trazabilidad de cada sync)         │
└──────────────────────┬──────────────────────────────┘
                       │ normalización + enriquecimiento IA
                       ▼
┌────────────── Warehouse (BigQuery) ─────────────────┐
│   core_feedback_master   (tabla maestra)            │
│   insight_clusters       (patrones repetidos)       │
│   recommended_actions    (acciones priorizadas)     │
│   chat_sessions          (memoria del asistente)    │
│   chat_messages          (turnos con tool-calling)  │
└──────────────────────┬──────────────────────────────┘
                       │ FastAPI REST + SSE
                       ▼
┌────────────────── Frontend Next.js ─────────────────┐
│  Overview · Insights+Actions · Review Explorer      │
│  + Assistant dock lateral (Vertex tool-calling)     │
└─────────────────────────────────────────────────────┘
```

### 3.1 Stack y servicios Google

- **GCP project:** `sidn-genaiarena-sandbox` (ya configurado y probado)
- **BigQuery:** dataset `feedback2action_granada` (región `europe-west4`)
- **Vertex AI:** modelo `gemini-2.5-flash-lite` (PayGo para la clasificación batch, mismo modelo en vivo)
- **Compute:** Cloud Run para el backend FastAPI (Dockerfile ya en repo)
- **Hosting front:** `npm run dev` local durante la demo, o Vercel si da tiempo

### 3.2 Estimación de coste del MVP (referencia billing PDF)

| Servicio | Uso | Coste esperado |
|---|---|---|
| BigQuery storage | <1 GiB | **$0** (free tier) |
| BigQuery consultas | <10 GiB procesados | **$0** |
| Vertex AI clasificación batch | ~22k reseñas · ~300 tokens in + 150 out por request | **$1 – $3** |
| Vertex AI generación acciones | ~30 clusters · ~800 tokens in + 400 out | **< $0.50** |
| Vertex AI asistente en demo | <10 interacciones | **< $0.10** |
| Places / GBP API | **no** (usamos scraper) | $0 |
| **Total MVP** | | **< $4** |

---

## 4. Schema de datos (BigQuery)

### 4.1 `import_runs`
Trazabilidad de cada ejecución del pipeline.

| Columna | Tipo | Notas |
|---|---|---|
| `import_run_id` | STRING | UUID |
| `source` | STRING | `google_reviews` / `google_play` / `trustpilot` |
| `brand` | STRING | Orange / Jazztel / Yoigo / MasMovil / Neksus |
| `status` | STRING | `running` / `ok` / `failed` |
| `started_at` | TIMESTAMP | |
| `finished_at` | TIMESTAMP | |
| `records_raw` | INT64 | |
| `records_normalized` | INT64 | |
| `error_message` | STRING | NULLABLE |

### 4.2 `raw_feedback`
Payload original. Nunca se toca.

| Columna | Tipo |
|---|---|
| `raw_id` | STRING (UUID) |
| `import_run_id` | STRING |
| `source` | STRING |
| `brand` | STRING |
| `source_record_id` | STRING |
| `location_name` | STRING |
| `source_url` | STRING |
| `raw_payload_json` | JSON |
| `ingested_at` | TIMESTAMP |

### 4.3 `core_feedback_master`
Tabla maestra ya normalizada y enriquecida.

**Campos base:**
`feedback_id` (PK) · `import_run_id` · `source` · `source_record_id` · `brand` · `company_group` (MasOrange) · `location_name` · `province` · `city` · `latitude` · `longitude` · `touchpoint` · `review_date` · `review_timestamp` · `rating` · `review_title` · `review_text` · `clean_text` · `language` · `text_length` · `source_url` · `imported_at` · `author_has_multiple_reviews` · `has_owner_response` · `owner_response_text`

**Clasificación (Vertex AI):**
`service_type` · `issue_area` · `main_topic` · `customer_stage` · `sentiment` · `severity` · `action_recommended` · `confidence_score`

**Insight:**
`objection_detected` · `motivator_detected` · `frustration_detected` · `customer_language_phrase` · `repeated_theme` · `cluster_id` · `impact_score` · `priority_rank`

### 4.4 `insight_clusters`

| Columna | Tipo |
|---|---|
| `cluster_id` | STRING (PK) |
| `brand` | STRING |
| `service_type` / `issue_area` / `main_topic` | STRING |
| `customer_stage` | STRING |
| `cluster_label` | STRING (frase humana tipo *"confusión en primera factura de Orange fibra"*) |
| `review_count` | INT64 |
| `avg_rating` | FLOAT64 |
| `avg_severity_score` | FLOAT64 |
| `impact_score` | FLOAT64 |
| `priority_rank` | INT64 |
| `evidence_example_ids` | ARRAY\<STRING\> (3 feedback_id verbatim) |
| `created_at` | TIMESTAMP |

**Fórmula `impact_score`:**
```
impact_score = log(review_count + 1)
             × avg_severity_score                       (1–4)
             × max(0, (global_avg_rating − avg_rating)) (delta negativo)
```
Expuesta en tooltip de la UI.

### 4.5 `recommended_actions`

| Columna | Tipo |
|---|---|
| `action_id` | STRING (PK) |
| `cluster_id` | STRING (FK) |
| `brand` | STRING |
| `action_type` | STRING (`faq` / `copy_improvement` / `ad_hook` / `ab_test` / `public_reply` / `cx_recommendation`) |
| `business_area_owner` | STRING (marketing / CX / retail / soporte / producto) |
| `title` | STRING |
| `description` | STRING |
| `generated_content` | STRING (el texto generado por Vertex: FAQ, copy, hook, etc) |
| `why_now` | STRING |
| `expected_impact` | STRING |
| `priority_rank` | INT64 |
| `status` | STRING (`new` / `in_review` / `approved` / `dismissed`) |
| `created_at` | TIMESTAMP |

### 4.6 `chat_sessions` y `chat_messages`
Ya definidos en el backend actual, no se tocan. `chat_messages` guarda `role`, `content`, `tool_name`, `tool_input`, `tool_output`, `tokens_in`, `tokens_out`, `latency_ms`.

---

## 5. Pipeline de IA (Vertex AI)

### 5.1 Taxonomía (versión congelada del MVP)

Manteniendo las 9 capas de Dani pero con enum cerrado para evitar dispersión:

- **touchpoint:** `physical_store` · `app` · `web` · `customer_support` · `technician_visit` · `call_center`
- **service_type:** `fiber` · `mobile` · `convergent_pack` · `tv` · `billing` · `customer_support` · `store` · `app_management` · `general`
- **issue_area:** `billing` · `support` · `network` · `sales` · `installation` · `portability` · `app` · `store_experience`
- **main_topic:** `unexpected_charge` · `billing_error` · `misleading_offer` · `outage` · `poor_coverage` · `slow_speed` · `long_wait` · `not_resolved` · `bad_attention` · `installation_delay` · `installation_issue` · `portability_issue` · `login_issue` · `app_issue` · `good_attention` · `good_price`
- **customer_stage:** `acquisition` · `onboarding` · `daily_use` · `support` · `renewal` · `cancellation` · `post_resolution`
- **sentiment:** `positive` · `neutral` · `negative` · `mixed`
- **severity:** `low` · `medium` · `high` · `critical`
- **action_recommended:** `no_action` · `reply_publicly` · `review_sales_process` · `escalate_support` · `escalate_billing` · `escalate_network` · `fix_copy` · `create_faq` · `churn_risk` · `reputation_case` · `opportunity`

### 5.2 Prompt de clasificación (structured output)

Vertex AI se llama con `response_mime_type=application/json` y `response_schema` para forzar JSON válido.

**System prompt:**
```
Eres un analista de experiencia de cliente especializado en telecomunicaciones en España.
Recibes una reseña real de un cliente de MasOrange (Orange, Jazztel, Yoigo, MasMovil o red Neksus).
Tu trabajo es clasificarla en un JSON que se va a cargar en BigQuery.
Responde SOLO con el JSON, sin explicaciones.
Usa EXACTAMENTE los valores del enum. Si no aplica, usa "general".
Si la reseña es ambigua, baja confidence_score.
```

**User prompt template:**
```
Reseña:
---
Fuente: {source}
Marca: {brand}
Localización: {location_name}, {city}, {province}
Rating: {rating}
Fecha: {review_date}
Texto: {review_text}
Respuesta del propietario: {owner_response_text}
---

Devuelve un JSON con los campos:
service_type, issue_area, main_topic, customer_stage, touchpoint,
sentiment, severity, action_recommended, confidence_score (0-1),
objection_detected (string | null), motivator_detected (string | null),
frustration_detected (string | null), customer_language_phrase (string | null)
```

### 5.3 Clustering (híbrido)

No llamamos a Vertex AI para el clustering (coste y tiempo). Se hace directamente en SQL sobre `core_feedback_master`:

```sql
SELECT
  brand,
  service_type,
  issue_area,
  main_topic,
  customer_stage,
  COUNT(*) AS review_count,
  AVG(rating) AS avg_rating,
  AVG(CASE severity WHEN 'low' THEN 1 WHEN 'medium' THEN 2
                    WHEN 'high' THEN 3 WHEN 'critical' THEN 4 END) AS avg_severity_score
FROM core_feedback_master
WHERE review_date >= '2025-04-21'
GROUP BY brand, service_type, issue_area, main_topic, customer_stage
HAVING COUNT(*) >= 5
```

Cada fila ≥ 5 reseñas se convierte en cluster. Luego Vertex AI genera el `cluster_label` y elige las 3 reseñas más representativas como `evidence_example_ids`.

### 5.4 Prompt de generación de acciones (por cluster)

**System prompt:**
```
Eres un estratega de marketing y CX en telco español.
Recibes un cluster de reseñas agrupadas por problema recurrente de clientes de MasOrange.
Tu trabajo es devolver un JSON con acciones concretas listas para marketing, CX o retail.
Cada acción debe ir con su owner, evidencia y "why_now".
Nunca inventes datos que no estén en la evidencia. Usa el lenguaje real del cliente.
```

**User prompt template:**
```
Cluster:
- Marca: {brand}
- Tema: {cluster_label}
- Volumen: {review_count} reseñas en {window} meses
- Rating medio del cluster: {avg_rating}
- Severidad media: {avg_severity_score}
- Touchpoint: {touchpoint}
- Momento del cliente: {customer_stage}

Evidencia (reseñas verbatim):
1. "{evidence_1}"
2. "{evidence_2}"
3. "{evidence_3}"

Devuelve un JSON con 4 acciones, una por cada action_type:
- faq: {title, generated_content (pregunta + respuesta), owner}
- copy_improvement: {title, generated_content (nuevo texto sugerido), owner}
- ad_hook: {title, generated_content (frase corta < 80 chars), owner}
- cx_recommendation: {title, description, owner, why_now, expected_impact}

Si la severidad es critical o alta y no hay respuesta del propietario,
añade también:
- public_reply: {title, generated_content (respuesta pública empática)}

Si hay clara hipótesis comercial testeable, añade:
- ab_test: {title, generated_content (hipótesis + variante A vs B)}

Owners posibles: marketing, CX, retail, soporte, producto.
```

### 5.5 Asistente (tool-calling)

Herramientas disponibles al LLM (ya existen en el backend):

- `get_overview(brand, days)` → volumen, rating, % negativas, top fricción
- `get_top_clusters(brand, limit)` → top clusters priorizados
- `get_cluster_detail(cluster_id)` → evidencia + acciones
- `get_store_worst(province, city)` → reseñas más críticas de una tienda
- `generate_public_reply(feedback_id)` → respuesta IA a una reseña concreta

**Preguntas enlatadas** (chips al abrir el chat):
1. "¿Cuál es la mayor fricción en tiendas Orange Granada?"
2. "¿Qué debe corregir marketing esta semana?"
3. "Genérame un hook contra la confusión en primera factura"
4. "Dame respuestas públicas para las 3 peores reseñas de Almuñécar"

---

## 6. Frontend — 3 pantallas (Claude-design)

### 6.1 Principios de diseño

- Paleta sobria estilo Anthropic/Claude: `bg #FAFAF7` · texto `#1F1F1C` · tarjetas `#FFFFFF` con borde `#E8E6DD` · acentos naranjas sutiles (`#D97757` para highlights, NO el naranja corporativo de Orange).
- Tipografía: `Inter` o `Geist Sans`, pesos 400 / 500 / 600.
- Mucho whitespace, radios suaves (12 px), sombras muy sutiles, sin gradientes estridentes.
- Gráficas: `recharts`, paleta monocromática + un acento naranja.
- Mapa: `react-leaflet` + tiles CartoDB Positron (neutros), pins redondos con color por severidad.
- Idioma: español.

### 6.2 Shell común

- **Top bar:** logo FeedBack2Action · selector de marca (All MasOrange / Orange / Jazztel / Yoigo / MasMovil) · selector de ventana temporal (12m por defecto) · indicador "último sync: hace X min" · avatar usuario.
- **Sidebar izquierda:** 3 items (Overview, Insights, Explorer). Collapsable.
- **Dock derecho:** botón flotante "Asistente" que abre un drawer de ~400 px con el chat. Persistente entre pantallas.

### 6.3 Pantalla 1 — Overview (la de entrada)

Estructura vertical:

1. **Context bar** (una línea fina arriba)
   `Analizando 22.390 reseñas · MasOrange · abr 2025 – abr 2026 · piloto Granada · 3 fuentes activas`

2. **Decision header** (hero)
   Frase grande: *"Hoy la mayor fricción de tus clientes es la **confusión en la primera factura**."*
   Debajo: chip "47 reseñas · severidad alta · impacto 8.7/10" + botón "Ver acción recomendada →"

3. **Metric ribbon** — 4 KPIs en fila:
   - `22.390` reseñas analizadas
   - `3,6 ★` rating medio
   - `38 %` reseñas negativas
   - `Primera factura` → top fricción del periodo

4. **Mapa de Granada** (altura 400 px)
   - 15 tiendas como pins. Tamaño del pin = volumen de reseñas, color = severidad media (verde → ámbar → rojo).
   - Click en pin abre un popover con mini-stats de la tienda + botón "Ver reseñas de esta tienda" que lleva al Explorer filtrado.

5. **Trend chart** — barras apiladas por semana mostrando ratio positivas / neutras / negativas de los últimos 12 meses. Altura 200 px.

### 6.4 Pantalla 2 — Insights + Actions (la pantalla estrella)

Estructura en dos bloques verticales:

1. **Top-3 Insights priorizados** — 3 tarjetas grandes una encima de otra:

   Cada tarjeta:
   - Título (`cluster_label` generado por IA)
   - Chips: marca · touchpoint · `customer_stage` · severidad · `impact_score` (con tooltip que explica la fórmula)
   - Pill de frecuencia: `47 reseñas`
   - **Evidencia:** 3 quotes verbatim con fuente + localización + fecha
   - **Acciones IA** al lado (layout 2 columnas):
     - FAQ card (pregunta + respuesta)
     - Copy comercial card (nuevo texto sugerido)
     - Hook card (frase corta destacada, visual tipo ad)
     - Public reply card (si aplica)
     - CX recommendation card (con owner asignado)
     - A/B test card (si aplica)
   - Botones: "Aprobar" / "Marcar en revisión" / "Descartar" (cambian `status` en `recommended_actions`)

2. **Resto de insights** — tabla compacta al final con clusters 4-N ordenados por `priority_rank`, con columnas `insight` · `volumen` · `severidad` · `impacto` · `→ ver detalle`.

### 6.5 Pantalla 3 — Review Explorer

- Tabla densa con filtros arriba: marca · fuente · provincia · ciudad · tienda · servicio · tema · sentimiento · severidad · fecha · rating.
- Columnas: fecha · marca · fuente · tienda · rating · texto (truncado) · tema · severidad · acción sugerida.
- Click en fila = drawer lateral con texto completo + respuesta del propietario + todos los labels de clasificación + "Generar respuesta pública con IA" (llama a Vertex live).
- Buscador de texto libre arriba.
- Exportar CSV de la selección actual.

### 6.6 Assistant dock (en todas las pantallas)

- Drawer derecho 400 px.
- Header: "Asistente FeedBack2Action · modo: Vertex online" (con indicador si cae a offline).
- 4 chips enlatados iniciales (los de §5.5).
- Chat con streaming SSE.
- Cada turno muestra si hubo tool-call: chip discreto *"🔧 get_top_clusters(brand=Orange, limit=3)"*.
- Persistencia: `session_id` en `sessionStorage`, sobrevive a refresh.

---

## 7. Endpoints backend (FastAPI)

Ya existen casi todos en la rama `docs-subida-archivos-iniciales`. Lista congelada para el MVP:

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/health` | ping + modo (vertex/offline) |
| GET | `/api/brands` | lista de marcas con conteo |
| GET | `/api/overview?brand=&days=` | KPIs hero (1-5 del §6.3) |
| GET | `/api/trend?brand=&days=` | serie temporal pos/neu/neg |
| GET | `/api/stores/granada` | pins del mapa con lat/lng/stats |
| GET | `/api/stores/{id}` | detalle tienda + últimas reseñas |
| GET | `/api/clusters?brand=&limit=` | lista clusters priorizados |
| GET | `/api/clusters/{id}` | detalle cluster + evidencia + acciones |
| GET | `/api/clusters/{id}/feedback?limit=` | reseñas del cluster |
| GET | `/api/actions?brand=&status=&limit=` | tabla de acciones |
| PATCH | `/api/actions/{id}` | cambiar `status` (aprobar / descartar) |
| POST | `/api/pipeline/classify-one` | clasifica 1 reseña EN VIVO con Vertex (para la demo) |
| POST | `/api/pipeline/full` | orquesta ingest + classify + cluster + actions (para replay si hace falta) |
| POST | `/api/ask` (SSE) | asistente streaming con tool-calling |
| GET | `/api/sessions/{id}/messages` | transcripción del chat |

---

## 8. Plan de trabajo — 16 h · 1 persona (Alberto solo)

Claude (agente) construye el 100 % del código. Alberto ejecuta comandos, valida outputs y presenta. No hay reparto con Dani: el scrapeo que hizo se da por hecho como input; el resto lo hace el agente.

### 8.1 Lo que produce Claude (agente)

| Bloque | Entregable |
|---|---|
| B1 — Backend | Carpeta `backend/` completa: FastAPI con 15 endpoints, capa storage dual (Local/BigQuery), pipeline (ingestor, classifier Vertex, cluster, actions), colectores, asistente con memoria, Dockerfile, Makefile con targets listos. |
| B2 — Pipeline scripts | DDL `schema.sql` · `load_raw.py` · `classify_batch.py` · `cluster_and_label.py` · `generate_actions.py` · `geocode_stores.py` · `smoke_test.py`. Todos idempotentes, reejecutables y con logging claro. |
| B3 — Frontend | Carpeta `frontend/` refactor completo: paleta Claude-design, 3 pantallas (Overview con mapa Leaflet, Insights+Actions con top-3 cards, Review Explorer), assistant dock con SSE, context bar, decision header, metric ribbon, trend chart. |
| B4 — Slides + guión | `.pptx` con 5 slides del §9.1 pensados para **intercalar con la demo web en vivo** (notas del presentador indican cuándo saltar al frontend) · `GUION_DEMO.md` con timings exactos y frases verbatim. |
| B5 — README de operación | Un `RUN.md` con todos los comandos en orden que Alberto ejecuta uno a uno. |

### 8.2 Lo que ejecuta Alberto (en su máquina, con su GCP)

| Slot | Acción de Alberto | Tiempo |
|---|---|---|
| A1 | `gcloud auth application-default login` + verificar `$GCP_PROJECT_ID` y APIs habilitadas (BigQuery + Vertex AI) | 15 min |
| A2 | `cd backend && pip install -r requirements.txt --break-system-packages` | 10 min |
| A3 | `make bq-schema` → aplica DDL, crea dataset `feedback2action_granada` y las 5 tablas | 10 min |
| A4 | `make bq-load` → carga las ~22k reseñas a `raw_feedback` y dispara `import_runs` | 20 min |
| A5 | `make classify` → lanza `classify_batch.py` (Vertex AI Gemini 2.5 Flash Lite sobre 22k, en paralelo con rate-limit) | 60–90 min (en background, mientras se hace A6-A8) |
| A6 | `make cluster` → SQL de clustering + Vertex para `cluster_label` y `evidence_example_ids` | 15 min |
| A7 | `make actions` → genera las acciones por los top-20 clusters con Vertex | 20 min |
| A8 | `make geocode` → geocodifica las 15 tiendas de Granada (Nominatim o Places, sin coste) | 10 min |
| A9 | `cd frontend && npm install && npm run dev` → levantar el front localmente | 10 min |
| A10 | QA end-to-end navegando las 3 pantallas + probar `classify-one` en vivo + chat con 4 chips | 60 min |
| A11 | Ensayar pitch 2 veces con cronómetro (pptx + saltos a demo web en los momentos marcados) | 60 min |
| A12 | Buffer / ajustes / cambios de texto a último momento | 2 h |
| A13 | Presentación en vivo | n/a |

Tiempo total efectivo de Alberto: **~6-7 h de ejecución real** + buffer. El resto del tiempo del presupuesto de 16 h queda para que Claude construya en paralelo y para imprevistos.

### 8.3 Checkpoints de validación

- **CP1** (tras A3-A4): Alberto abre BigQuery console y verifica que hay >20k filas en `raw_feedback`.
- **CP2** (tras A5): muestreo aleatorio de 10 filas de `core_feedback_master` para verificar que la clasificación tiene sentido.
- **CP3** (tras A6-A7): verificar que hay ≥15 clusters con `impact_score` y ≥60 acciones generadas.
- **CP4** (tras A9-A10): pantalla por pantalla del frontend contra datos reales; cualquier fallo se reporta al agente para fix inmediato.
- **CP5** (tras A11): ensayo del pitch completo, cronómetro en mano, con los saltos de pptx → demo → pptx marcados.

---

## 9. Guión de demo — pptx + demo web intercalados

La presentación no es "slides primero y luego demo al final". Es **pptx como guía narrativa y saltos a la web en los momentos clave** para enseñar el producto funcionando de verdad. Cada slide tiene marcado en las notas del presentador cuándo hacer el salto y cuándo volver.

### 9.1 Estructura pptx + demo (5 slides, saltos intercalados)

| # | Slide | Salto a demo web | Tiempo |
|---|---|---|---|
| 1 | **Problema** — 22k reseñas al año entre Granada, la app y Trustpilot; esa voz no aterriza en decisiones. | — (solo slide) | 30 s |
| 2 | **Solución + diferencial** — FeedBack2Action: feedback disperso → insight priorizado → acción lista. | **SALTO 1:** abrir Overview, mostrar context bar + decision header + mapa Granada. Volver a slides. | 45 s + 60 s web = 1:45 |
| 3 | **Arquitectura** — diagrama §3, logos GCP/BigQuery/Vertex AI visibles. | **SALTO 2:** ir a Insights+Actions, mostrar top-3 cards + evidencia + 4 acciones IA de la primera tarjeta. **Dentro**, hacer el "live Vertex": pegar la reseña nueva y que clasifique. Volver a slides. | 30 s + 2:00 web = 2:30 |
| 4 | **Pilot Granada + escalabilidad** — 3.542 tiendas + 18.850 Play + 800 Trustpilot. Hoy Granada, mañana todo MasOrange, pasado cualquier grupo telco o sector. | **SALTO 3:** abrir Review Explorer, filtrar por "Almuñécar + negative + billing", abrir una fila, "generar respuesta pública con IA". Después abrir el asistente y lanzar el chip *"Genérame un hook contra la confusión en primera factura"* con streaming SSE visible. | 30 s + 1:30 web = 2:00 |
| 5 | **Cierre + Q&A** — frase final, coste (<4 $/mes), equipo. | — (solo slide) | 30 s |

**Total:** ~7 minutos (5 min si apretamos los tiempos web). Deja margen para Q&A.

### 9.2 Detalle verbatim de los saltos a la demo web

1. **Entrada al Overview** (30 s)
   > *"Esto es lo que MasOrange está escuchando hoy de sus clientes de Granada. 22.390 reseñas reales, 12 meses, tres fuentes. En un golpe de vista ves el rating medio, el porcentaje de negativas, y la mayor fricción del periodo: confusión en primera factura."*
   Clic en el mapa → zoom sobre Almuñécar → tooltip de tienda.

2. **Insights + Actions** (90 s)
   > *"Aquí está el corazón: las 3 fricciones priorizadas por la IA, cada una con su evidencia verbatim de los clientes reales y las acciones listas. Mira este primero: 47 reseñas hablan de sorpresas en la primera factura. La IA ya ha generado la FAQ, la reescritura del copy comercial, un hook de anuncio corto y una recomendación para retail con el owner asignado."*

3. **Live Vertex** (45 s)
   > *"Y para que veáis que esto no es un mock, voy a pegar una reseña nueva."*
   Pega en un input: *"Me cambié a Orange fibra, me prometieron 30€ y la primera factura vino de 52€. Nadie me lo explicó en la tienda."*
   Botón "Clasificar con Vertex AI" → spinner 2-3s → JSON resultado con `main_topic: unexpected_charge`, severidad high, y acción `review_sales_process`.
   > *"Vertex AI clasifica en vivo, y si pulsamos esta otra acción, genera la respuesta pública empática en español al momento."*

4. **Review Explorer + Asistente** (45 s)
   Abre Explorer, filtra por "Almuñécar" + "negative" + "billing", clic en una fila, drawer con el texto completo.
   Abre el asistente, chip *"Dame respuestas públicas para las 3 peores reseñas de Almuñécar"* → stream SSE con 3 respuestas generadas con memoria del hilo.

5. **Cierre** (15 s)
   > *"Esto es lo que proponemos: no un visor de reseñas, sino una plataforma de activación. Granada es el piloto. Mañana es todo MasOrange. Pasado es cualquier marca con clientes que hablan."*

### 9.3 Frase final (recomendada para cierre del pitch)

> *FeedBack2Action convierte feedback disperso en activación priorizada.*

---

## 10. Ejemplo estrella — "confusión en primera factura"

### 10.1 Narrativa a la que vamos a tirar toda la demo

- **Insight:** 47 reseñas de las 3 fuentes mencionan desajuste entre tarifa prometida y primera factura cobrada.
- **Severidad:** high (muchas severity=high, algunas critical).
- **Touchpoint dominante:** `physical_store` (cliente va a la tienda a quejarse tras recibir la factura).
- **Evidencia verbatim** (3 reseñas que Dani marca como `evidence_example_ids`):
  1. *"Me prometieron 29,90€ y la primera factura me vino de 48€, sin avisar de que lleva alta y proporcional."*
  2. *"Firmé una oferta en la tienda de Dilar y ahora me cobran 15€ más. No hay forma de hablar con nadie."*
  3. *"La portabilidad bien, pero la primera factura duplicada. Explícalo antes de contratar, no después."*
- **Acciones que genera la IA:**
  - **FAQ** — *"¿Por qué mi primera factura puede ser mayor que la cuota mensual anunciada?"* + respuesta clara sobre cuota proporcional, alta y periodo partido.
  - **Copy comercial** — reescritura del cartel/web de venta: *"Tu cuota es X€/mes. La primera factura puede ser mayor por el periodo proporcional desde el alta. Te lo explicamos aquí antes de firmar."*
  - **Hook de anuncio** — *"Empieza con Orange sin sorpresas en tu primera factura."*
  - **Respuesta pública** — texto empático que reconoce el desajuste y ofrece canal directo.
  - **Recomendación CX/retail** — *"Formación obligatoria a equipos de tienda sobre explicación del proratéo en primera factura. Owner: Retail + CX. Why now: 47 reseñas en 12 m, tendencia al alza, rating −0,8 vs media."*
  - **A/B test** — landing actual vs nueva con caja explícita de "primera factura" arriba del formulario de alta.

Este cluster es el hilo conductor del Overview (decision header) → Insights+Actions (tarjeta 1) → Live Vertex (reseña nueva que clasifica aquí mismo) → Asistente (pregunta "genérame un hook contra la confusión en primera factura").

---

## 11. Fallbacks y riesgos

| Riesgo | Mitigación |
|---|---|
| Vertex AI cae durante la demo | `OfflineAssistant` determinista + `RuleClassifier` ya implementados. Cambio de modo en `.env` con 1 variable. |
| BigQuery no responde | `LocalStore` (JSONL) ya implementado. Mismo API, cambio con `USE_BIGQUERY=false`. |
| Mapa / Leaflet falla | Fallback tabla estática de tiendas con las mismas stats. |
| Las 5 tiendas incompletas no se completan | No bloquea la demo, son 10 tiendas completas suficientes para el mapa. |
| Se nos va el tiempo en estilo | Partir del Claude-design base y NO pelear tipografías custom. Tailwind default + paleta fija. |
| Se cae la red durante la demo | Los datos viven en BigQuery, pero el Overview y los Insights se hidratan al entrar; mientras el front no navegue, sigue enseñando lo último servido. Para el `classify-one` en vivo llevamos además 1 respuesta pre-grabada como screenshot por si falla la llamada. |
| Coste Vertex explota | Pre-clasificamos con `Flex/Batch` ($0.05/$0.20 por 1M) en vez de PayGo. |
| Se detecta información personal en reseñas | Las reseñas son públicas (Google Reviews / Play / Trustpilot). No se publica nada, se visualiza y genera. |

---

## 12. Definition of done

El MVP está cerrado cuando:

- [ ] BigQuery tiene las 5 tablas creadas con datos reales (>20k reseñas en `core_feedback_master`).
- [ ] Clasificación Vertex AI ejecutada sobre el 100% del dataset.
- [ ] ≥ 20 clusters generados en `insight_clusters`, top-3 con `impact_score` calculado.
- [ ] ≥ 80 acciones generadas en `recommended_actions` (≥ 4 por cluster top-10).
- [ ] Frontend con 3 pantallas navegables apuntando al backend real.
- [ ] Mapa de Granada interactivo con al menos 10 tiendas georeferenciadas.
- [ ] Botón "Clasificar con Vertex AI en vivo" funcionando end-to-end en <3 s.
- [ ] Asistente responde a las 4 preguntas enlatadas con datos reales y tool-calling visible.
- [ ] 5 slides `.pptx` finalizados, con notas de cuándo saltar a la web y cuándo volver.
- [ ] Guión demo ensayado 2 veces mínimo con cronómetro.

---

## 13. Checklist operativo final (mañana antes de la demo)

- [ ] Cargar `.env` con credenciales GCP correctas
- [ ] Verificar `USE_BIGQUERY=true` y `USE_VERTEX=true`
- [ ] `uvicorn app.main:app --port 8765` → probar `/api/health`
- [ ] `npm run dev` en frontend → abrir `http://localhost:3000`
- [ ] Navegar las 3 pantallas end-to-end
- [ ] Probar el botón "Clasificar con Vertex AI" con la reseña estrella
- [ ] Probar el asistente con el chip "Genérame un hook contra la confusión en primera factura"
- [ ] Cargar las slides `.pptx` en pantalla 2 / proyector con vista presentador activa
- [ ] Tener el frontend ya corriendo en `localhost:3000` y el backend en `localhost:8765`, en pestañas abiertas, ANTES de empezar
- [ ] Silencio en el móvil, ventanas innecesarias cerradas
- [ ] Abrir los datos originales de una tienda en Google Maps en otra pestaña para "prueba de honestidad" si el jurado lo pide

---

## 14. Qué decir si el jurado pregunta

- **¿Cómo escalaríais a todo MasOrange?** — *"Lo único que cambia es el input del scraper y el filtro de marca. La arquitectura ya es multi-marca (ya veis Orange / Jazztel / Yoigo / MasMovil en el selector). Mañana podemos meter el resto de España."*
- **¿Cómo escalaríais a otros grupos telco?** — *"La taxonomía es genérica de telco. Cambiando 3 enums (touchpoint / service_type / issue_area) cubrimos cualquier sector: retail físico, banca, salud."*
- **¿Por qué Gemini Flash Lite y no un modelo más grande?** — *"Para un MVP de texto corto y clasificación estructurada, Flash Lite nos da relación coste/rendimiento óptima: 22k reseñas clasificadas por ~3 dólares. Un modelo más grande multiplicaría por 20 el coste sin mejorar la clasificación."*
- **¿Cómo medís el `impact_score`?** — *"Fórmula transparente en el tooltip: `log(review_count) × avg_severity × delta_rating`. Defendible y reproducible. No usamos impacto en euros inventado."*
- **¿Qué pasa con la privacidad?** — *"Las reseñas son públicas. No cruzamos datos personales. En producción usaríamos el endpoint oficial de Google Business Profile / Trustpilot API y una DLP de Google Cloud para redactar cualquier PII."*
- **¿Cuánto cuesta operarlo mensualmente?** — *"<4 $/mes al ritmo del piloto Granada. Escalado a todo MasOrange (≈200 tiendas España) estimamos < 60 $/mes."*

---

*Documento congelado 2026-04-21. Cualquier cambio de alcance de aquí a la demo se añade como anexo, no se reescribe.*
