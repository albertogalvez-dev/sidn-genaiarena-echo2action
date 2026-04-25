# GUION_DEMO — FeedBack2Action · SIDN / GenAI Arena 2026

**Presentador:** Alberto (solo) · **Fecha:** 2026-04-22 · **Formato:** pptx (5 slides) + demo web en vivo intercalada · **Duración total objetivo:** ~7 minutos + Q&A.

> Lenguaje del guión: segunda persona del singular, en español. Los cronómetros `[m:ss → m:ss]` son acumulados desde que empiezas a hablar.

---

## Antes de empezar (3 min antes) — checklist operativo

Ejecuta este checklist **antes** de subir al escenario. Orden estricto:

- [ ] `.env` cargado con credenciales GCP correctas.
- [ ] Verifica `USE_BIGQUERY=true` y `USE_VERTEX=true` (si alguno está a `false`, corrige).
- [ ] Levanta backend: `uvicorn app.main:app --port 8765` y prueba `curl http://localhost:8765/api/health` → debe devolver `{"status":"ok","mode":"vertex"}`.
- [ ] Levanta frontend: `cd frontend && npm run dev` → abre `http://localhost:3000`.
- [ ] Navega las 3 pantallas (Overview → Insights+Actions → Review Explorer) para hidratar cachés.
- [ ] Prueba el botón **"Clasificar con Vertex AI"** pegando la reseña estrella (ver sección específica más abajo).
- [ ] Prueba el asistente con el chip *"Genérame un hook contra la confusión en primera factura"*.
- [ ] Abre las slides `.pptx` en el proyector con **vista presentador** activa (verás las notas).
- [ ] Ten ya abiertas en pestañas del navegador, en este orden izquierda→derecha:
  - Pestaña 1: `http://localhost:3000` (Overview)
  - Pestaña 2: `http://localhost:3000/insights`
  - Pestaña 3: `http://localhost:3000/explorer`
  - Pestaña 4 (opcional, prueba de honestidad): una tienda real en Google Maps.
- [ ] Silencia el móvil. Cierra Slack, mail, todo lo que pueda notificar.
- [ ] Ten un vaso de agua al lado.
- [ ] Respira hondo dos veces antes de empezar.

---

## Estructura y timings

| Bloque | Slide / Pantalla | Duración | Cronómetro acumulado |
|---|---|---|---|
| 1 | **Slide 1 — Problema** | 0:30 | 0:00 → 0:30 |
| 2a | **Slide 2 — Solución** | 0:45 | 0:30 → 1:15 |
| 2b | 🔄 **SALTO 1** — Overview (mapa + decision header) | 1:00 | 1:15 → 2:15 |
| 3a | **Slide 3 — Arquitectura** | 0:30 | 2:15 → 2:45 |
| 3b | 🔄 **SALTO 2** — Insights+Actions + Live Vertex | 2:00 | 2:45 → 4:45 |
| 4a | **Slide 4 — Piloto + Escalabilidad** | 0:30 | 4:45 → 5:15 |
| 4b | 🔄 **SALTO 3** — Review Explorer + Asistente | 1:30 | 5:15 → 6:45 |
| 5 | **Slide 5 — Cierre** | 0:15 | 6:45 → 7:00 |
| Q&A | Preguntas del jurado | ~3 min | 7:00 → 10:00 |

**Total pitch (sin Q&A): 7 minutos exactos.** Si algún bloque se alarga, corta por la parte del asistente (slide 4b) antes que por el live Vertex (3b).

---

## Guión verbatim de cada slide

### Slide 1 — Problema  `[0:00 → 0:30]`

Respiras. Miras al jurado. No miras las slides.

> *"MasOrange escucha a sus clientes. En Granada, en Google Play y en Trustpilot se publican cada año 22.390 reseñas reales. Pero esa voz queda dispersa, aislada por canal, sin una taxonomía común y, sobre todo, sin traducirse a decisiones. Marketing, CX y retail acaban operando desde dentro de la marca, no desde lo que el cliente dice. Eso es exactamente lo que FeedBack2Action resuelve."*

Avanza a slide 2.

---

### Slide 2 — Solución + diferencial (parte slide)  `[0:30 → 1:15]`

> *"FeedBack2Action hace tres cosas. Primero, **unifica las tres fuentes de feedback** en un único warehouse normalizado. Segundo, **clasifica cada reseña con Vertex AI** en 9 capas: servicio, problema, momento del cliente, severidad, etapa... Y tercero, **genera automáticamente acciones listas**: FAQ, copy comercial, hook de anuncio, respuesta pública y recomendación CX con owner asignado."*
>
> *"El diferencial: no es un monitor de reseñas. Es una plataforma de activación. Cada insight lleva su acción y su owner. Os lo enseño."*

🔄 **SALTO 1 AL FRONTEND — sigue en la sección "Guión verbatim de cada salto a la web".**

---

### Slide 3 — Arquitectura (parte slide)  `[2:15 → 2:45]`

Vuelves a las slides desde Overview. Miras al jurado.

> *"La arquitectura es 100% **GCP nativo**. Scrapers en Python cargan el JSON crudo en BigQuery en la capa `raw`, sin tocar el contexto. **Vertex AI con Gemini 2.5 Flash Lite** enriquece cada reseña con 9 capas de clasificación y la deposita en el warehouse. El backend es **FastAPI en Cloud Run** con 15 endpoints REST y streaming SSE. Y el frontend, **Next.js**, tres pantallas. Coste total del piloto: **menos de 4 dólares al mes**. Lo demuestro."*

🔄 **SALTO 2 AL FRONTEND.**

---

### Slide 4 — Piloto Granada + escalabilidad (parte slide)  `[4:45 → 5:15]`

Vuelves a las slides desde el live Vertex.

> *"La escalabilidad no es un discurso, es arquitectónica. **Hoy**, Granada: 15 tiendas, 3 marcas, 3.542 reseñas en tiendas. **Mañana**, todo MasOrange: aproximadamente 200 tiendas en España, multi-marca; el selector multi-marca ya está en la UI que habéis visto. Y **pasado**, cualquier telco o cualquier sector: cambiando 3 enums de la taxonomía cubrimos retail físico, banca o salud con el mismo motor."*

🔄 **SALTO 3 AL FRONTEND.**

---

### Slide 5 — Cierre  `[6:45 → 7:00]`

Vuelves a slide 5. Pausa breve. Mirada al jurado.

> *"FeedBack2Action convierte **feedback disperso en activación priorizada**. Coste operativo por debajo de 4 dólares al mes en el piloto, por debajo de 60 dólares escalado a toda España. Equipo: yo solo, con Claude como agente de desarrollo construyendo el código. Listo para pilotar con MasOrange en Granada desde mañana. Gracias."*

Esperas. Sonrisa. Preguntas.

---

## Guión verbatim de cada salto a la web

### 🔄 SALTO 1 — Overview  `[1:15 → 2:15]`  · 60 segundos

**Qué hacer:**

1. Pulsas `Alt+Tab` (o `Cmd+Tab`) al navegador. Pestaña 1: `http://localhost:3000`.
2. La pantalla Overview carga con la context bar, decision header, metric ribbon y mapa de Granada.

**Qué decir al aterrizar en la pantalla  `[1:15 → 1:45]`:**

> *"Esto es lo que MasOrange está escuchando hoy de sus clientes de Granada. 22.390 reseñas reales, 12 meses, tres fuentes. En un golpe de vista ves el rating medio, el porcentaje de negativas y la mayor fricción del periodo: **confusión en primera factura**."*

**Verificar visualmente** (mientras hablas, sin cortar el discurso):
- Context bar arriba dice: "Analizando 22.390 reseñas · MasOrange · abr 2025 – abr 2026 · piloto Granada · 3 fuentes activas".
- Decision header muestra la frase grande de "confusión en primera factura".
- Los 4 KPIs del metric ribbon están poblados (22.390 · 3,6★ · 38% · Primera factura).

**Click a realizar  `[1:45 → 2:15]`:**

3. Haces click en el pin más grande/más rojo del mapa (Almuñécar).
4. Se abre un popover con mini-stats de la tienda.

> *"Cada pin es una tienda real; el tamaño es el volumen de reseñas y el color la severidad media. Este es Almuñécar, la tienda con peor rating del cluster. Si quisiera tirar del hilo entraría al Explorer filtrado aquí mismo — pero ahora os enseño lo más potente."*

5. `Alt+Tab` de vuelta a las slides (Slide 3).

🔙 **VUELVO A SLIDES.**

---

### 🔄 SALTO 2 — Insights+Actions + Live Vertex  `[2:45 → 4:45]`  · 120 segundos

**Qué hacer:**

1. `Alt+Tab` al navegador. Pestaña 2: `http://localhost:3000/insights` (o navegas desde el sidebar).

**Parte A — Insights+Actions (75 segundos)  `[2:45 → 4:00]`**

**Qué decir al aterrizar:**

> *"Aquí está el corazón. Las 3 fricciones priorizadas por la IA, cada una con su evidencia verbatim de los clientes reales y las acciones listas."*

**Click 1:** scroll suave hacia la primera tarjeta (si no está ya a la vista).

> *"Mira esta primera: **47 reseñas** hablan de sorpresas en la primera factura. Severidad alta, impacto 8,7 sobre 10 — la fórmula está en el tooltip, es transparente."*

**Click 2:** pasas el cursor sobre el chip de `impact_score` para que se vea el tooltip.

**Qué verificar visualmente:**
- La tarjeta 1 del cluster está visible con título del cluster.
- Las 3 evidencias verbatim aparecen con fuente, localización y fecha.
- Al lado se ven las cards de FAQ / Copy / Hook / CX recommendation.

**Click 3:** señalas (con el cursor, sin clicar) las 4 acciones IA del lado derecho.

> *"Y al lado, lo que el cliente necesita: **FAQ** generada, **copy comercial** reescrito, **hook de anuncio** corto y una **recomendación para retail** con el owner asignado — en este caso, el equipo de Retail + CX. Formación a tiendas sobre cómo explicar el proratéo de la primera factura."*

**Parte B — Live Vertex (45 segundos)  `[4:00 → 4:45]`**

> *"Y para que veáis que esto no es un mock, voy a pegar una reseña nueva ahora mismo."*

**Click 4:** haces click en el input del live classifier (o en el botón "Clasificar con Vertex AI" si abre un modal).

**Click 5:** pegas el texto. Texto exacto a pegar:

```
Me cambié a Orange fibra, me prometieron 30€ y la primera factura vino de 52€. Nadie me lo explicó en la tienda.
```

**Click 6:** pulsas **"Clasificar con Vertex AI"**.

Esperas 2-3 segundos (el spinner). Miras al jurado, no a la pantalla.

> *"Vertex AI está clasificando en vivo. No hay trampa, no hay cache."*

Cuando aparece el JSON:

**Qué verificar visualmente** (la respuesta esperada — ver sección "La reseña estrella"):
- `main_topic` = `unexpected_charge`
- `severity` = `high`
- `action_recommended` = `review_sales_process`
- `sentiment` = `negative`

> *"Aquí lo tenéis. `unexpected_charge`, severidad `high`, acción recomendada `review_sales_process`. Y si pulso esta otra acción, genera la respuesta pública empática en español al momento."*

**(Opcional si te queda tiempo y la conexión va bien)** Click 7: pulsas "Generar respuesta pública" y dejas que stream 1-2 líneas visibles.

2. `Alt+Tab` de vuelta a las slides (Slide 4).

🔙 **VUELVO A SLIDES.**

---

### 🔄 SALTO 3 — Review Explorer + Asistente  `[5:15 → 6:45]`  · 90 segundos

**Qué hacer:**

1. `Alt+Tab` al navegador. Pestaña 3: `http://localhost:3000/explorer`.

**Parte A — Review Explorer (45 segundos)  `[5:15 → 6:00]`**

**Click 1:** en el filtro **Ciudad**, eliges `Almuñécar`.
**Click 2:** en el filtro **Sentimiento**, eliges `negative`.
**Click 3:** en el filtro **Issue area**, eliges `billing`.

La tabla se filtra a las peores reseñas de Almuñécar sobre facturación.

> *"Cada reseña es trazable hasta el dato original. Esto no es un embedding anónimo, es **evidencia**. Puedo filtrar por ciudad, por tema, por severidad, y bajar al texto literal."*

**Click 4:** haces click en la primera fila.

Se abre un drawer lateral con el texto completo, la clasificación y un botón "Generar respuesta pública con IA".

**Qué verificar visualmente:**
- Drawer abierto a la derecha.
- Texto completo de la reseña visible.
- Labels de clasificación visibles (main_topic, severity, etc).
- Botón "Generar respuesta pública con IA" visible.

> *"Desde aquí, soporte puede generar la respuesta pública y aprobarla. Cierre de bucle."*

**Click 5:** cierras el drawer (X o Esc).

**Parte B — Asistente (45 segundos)  `[6:00 → 6:45]`**

**Click 6:** haces click en el botón flotante del asistente (esquina inferior derecha).

Se abre el dock lateral de ~400 px con el chat.

> *"Y por último, el asistente. Tiene acceso a BigQuery vía tool-calling, memoria persistida y streaming."*

**Click 7:** haces click en el chip enlatado **"Genérame un hook contra la confusión en primera factura"**.

**Qué verificar visualmente:**
- Chip de tool-call aparece discretamente: `🔧 get_top_clusters(brand=Orange, limit=3)` o similar.
- El stream SSE genera texto en tiempo real.
- El hook generado aparece en 3-5 segundos.

> *"Fíjate en el chip: ha llamado la herramienta `get_top_clusters` en BigQuery, ha leído la evidencia del cluster, y está generando un hook — en streaming. Memoria persistida, conversación continua. **Esto es la plataforma de activación**."*

2. Cuando el hook termina de generarse, `Alt+Tab` de vuelta a las slides (Slide 5).

🔙 **VUELVO A SLIDES.**

---

## La reseña estrella para Live Vertex

**Texto exacto a pegar** (cópialo tal cual, sin modificar):

```
Me cambié a Orange fibra, me prometieron 30€ y la primera factura vino de 52€. Nadie me lo explicó en la tienda.
```

**Respuesta JSON esperada del clasificador Vertex AI** (este es el *happy path*; si cambia algún valor secundario no es problema — lo crítico es `main_topic`, `severity` y `action_recommended`):

```json
{
  "service_type": "fiber",
  "issue_area": "billing",
  "main_topic": "unexpected_charge",
  "customer_stage": "onboarding",
  "touchpoint": "physical_store",
  "sentiment": "negative",
  "severity": "high",
  "action_recommended": "review_sales_process",
  "confidence_score": 0.92,
  "objection_detected": "primera factura más alta de lo anunciado",
  "motivator_detected": null,
  "frustration_detected": "falta de explicación en tienda",
  "customer_language_phrase": "nadie me lo explicó en la tienda"
}
```

**Lo que NO puede fallar:**
- `main_topic` = `unexpected_charge` (si dice `billing_error` también vale).
- `severity` = `high` (si dice `medium` vale, pero no `low`).
- `sentiment` = `negative`.

Si el JSON difiere mucho del esperado, **no te cortes** y di:
> *"El modelo ha inferido `billing_error` en vez de `unexpected_charge`, los dos están en la taxonomía, es defendible. La riqueza está en las 9 capas, no en un único label."*

---

## Plan B si algo falla

No hay vídeo backup. Todo se hace en vivo. Si algo se rompe, **no entras en pánico** — tiras del plan B y sigues hablando.

| Qué falla | Plan B | Cómo lo anuncias |
|---|---|---|
| **Vertex AI cae** durante el Live Vertex (SALTO 2) | En el `.env`, la variable `USE_VERTEX=false` activa el `OfflineAssistant` + `RuleClassifier` determinista. El resultado será parecido (quizá menos rico). | *"Hemos cambiado a modo offline determinista para que veáis que el sistema nunca se queda sin responder."* |
| **BigQuery no responde** (cualquier pantalla) | `USE_BIGQUERY=false` → `LocalStore` (JSONL). Mismo API, el front no nota nada. | *"Ahora mismo el front está leyendo del LocalStore porque BigQuery tarda; en producción es transparente."* |
| **Leaflet / mapa falla** en Overview | En el Overview hay fallback a tabla estática de tiendas con las mismas stats (volumen + severidad). | *"En la versión móvil y en este fallback vemos las 15 tiendas en tabla con los mismos datos."* |
| **Se cae la red** | El front sigue mostrando lo último hidratado. Para el Live Vertex (SALTO 2), tienes una captura de pantalla del JSON en `/docs/assets/` como backup visual. | *"Os enseño la última ejecución que hicimos; la llamada real estaba así."* |
| **El asistente (SALTO 3b) no arranca** en streaming | Pulsas el siguiente chip enlatado. Si tampoco, saltas directamente al cierre. | *"Dejamos el asistente para Q&A si os interesa verlo."* |
| **No arranca el navegador** a tiempo | Te centras en slides. El contenido narrativo cubre los saltos. | *"Por restricciones de tiempo os lo enseño ahora en estas slides y luego en Q&A lo abrimos en vivo."* |
| **Se te va el tiempo** | Corta **primero** la parte del asistente (SALTO 3b). Luego el Review Explorer. El Live Vertex es intocable. | Pasas directamente a slide 5. |

---

## Preguntas previsibles del jurado y respuestas

### ¿Cómo escaláis a todo MasOrange?
> *"Solo cambia el input del scraper y el filtro de marca. La **arquitectura multi-marca ya está** en la UI que habéis visto: Orange, Jazztel, Yoigo y MasMovil aparecen en el selector. Mañana podemos ingestar el resto de España sin tocar código del motor."*

### ¿Cómo escaláis a otros sectores (banca, salud, retail)?
> *"La taxonomía de telco son tres enums: `touchpoint`, `service_type` y `issue_area`. **Cambiándolos cubrimos cualquier vertical**. El motor de clasificación + clustering + generación de acciones es genérico. Lo hemos pensado así desde el primer día."*

### ¿Por qué Gemini 2.5 Flash Lite y no un modelo más grande?
> *"Para texto corto y clasificación estructurada, Flash Lite da la **mejor relación coste/rendimiento**: 22.000 reseñas clasificadas por unos 3 dólares. Un modelo más grande multiplicaría por 20 el coste sin mejorar la clasificación. En producción se podría combinar: Flash Lite para clasificación masiva, Pro para generación de acciones con más razonamiento."*

### ¿Cómo calculáis el `impact_score`?
> *"Fórmula transparente, visible en el tooltip de la UI: **`log(review_count + 1) × avg_severity × max(0, global_avg_rating − cluster_avg_rating)`**. Es defendible y reproducible. No usamos impacto en euros inventado porque no lo podemos calcular honestamente desde reseñas públicas."*

### ¿Qué pasa con la privacidad y PII?
> *"Las reseñas son **públicas**: Google Reviews, Google Play, Trustpilot. No cruzamos datos personales. En producción usaríamos el endpoint oficial de Google Business Profile / Trustpilot API y pasaríamos todo por **Cloud DLP** para redactar cualquier PII que el usuario haya metido por error en su reseña."*

### ¿Cuánto cuesta operarlo mensualmente?
> *"**Menos de 4 dólares al mes** al ritmo del piloto Granada. Escalado a todo MasOrange (aproximadamente 200 tiendas de España) estimamos **menos de 60 dólares al mes**. Es una fracción del coste de cualquier herramienta de listening comercial."*

### ¿Cómo medís que una acción ha funcionado?
> *"En el MVP, las acciones tienen estado (`new` / `in_review` / `approved` / `dismissed`), así que medimos **adopción**. El siguiente paso, fuera del MVP, sería cerrar el bucle leyendo las reseñas posteriores a la implementación de la acción y midiendo el delta de menciones de ese `main_topic` + delta de rating en el cluster."*

### ¿Por qué no habéis usado la API oficial de Google My Business?
> *"Decisión de alcance del MVP. Google Business Profile requiere verificación como Partner y tiempo de aprobación. Con el scraper Playwright tenemos los mismos 3.542 datos reales hoy. En producción migramos a la API oficial en cuanto MasOrange nos conecte como Partner."*

### ¿Alucinaciones del LLM al generar acciones?
> *"El prompt fuerza al modelo a citar **evidencia literal** de las reseñas del cluster, no a inventar. Cada acción va con `why_now` justificado por los datos del cluster: volumen, severidad, rating delta. Y todo en `structured output` JSON con schema, no texto libre. Pero sí — las acciones son un **borrador para el humano**, no ejecución automática."*

---

## Frases finales recomendadas (al menos 3 cierres alternativos)

Elige uno en función de cómo vaya la energía del jurado:

**Cierre 1 — El corporativo (por defecto):**
> *"FeedBack2Action convierte feedback disperso en activación priorizada. Coste operativo por debajo de 4 dólares al mes en el piloto. Listo para pilotar con MasOrange en Granada desde mañana. Gracias."*

**Cierre 2 — El punzante (si quieres dejar huella):**
> *"No hemos construido otro dashboard de sentimiento. Hemos construido la capa que faltaba entre lo que el cliente dice y lo que marketing, CX y retail deciden. **De la voz del cliente, a la acción.** Gracias."*

**Cierre 3 — El humilde (si el jurado ha estado duro):**
> *"22.000 reseñas, una tarde de trabajo, menos de 4 dólares de coste y una plataforma de activación funcionando. Esto es lo que se puede hacer hoy con Vertex AI y BigQuery. **Imagínatelo en manos de un equipo de 5 personas**. Gracias."*

**Cierre 4 — El escalabilidad-first (si hay preguntas sobre mercado):**
> *"Hoy Granada, con datos reales de 22.000 clientes. Mañana toda España de MasOrange. Pasado, cualquier marca con clientes que hablan. La arquitectura ya lo soporta. Gracias."*

---

*Documento operativo. Si algo se queda corto durante el ensayo, corrige aquí y re-imprime.*
