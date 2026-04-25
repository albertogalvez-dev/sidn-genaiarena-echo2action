/**
 * Cliente REST del backend FeedBack2Action.
 *
 * Todos los endpoints viven en `NEXT_PUBLIC_API_URL` (default http://localhost:8765).
 * Las funciones son tipadas y no usan ningún mock: si el backend no responde,
 * propagamos el error para que la UI muestre su estado de error.
 */

import type {
  AskChunk,
  Brand,
  BrandFilter,
  ChatMessage,
  ClassifyOneRequest,
  ClassifyOneResponse,
  ChannelFilter,
  ClusterDetail,
  FeedbackRow,
  GranadaStore,
  HealthResponse,
  InsightCluster,
  OverviewResponse,
  RecommendedAction,
  RetailFamilyFilter,
  RiskStoreItem,
  StoreDetailResponse,
  TrendPoint,
} from "./types";

export const API_BASE =
  (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
  "http://localhost:8765";

/**
 * Modo estático: todos los GET se redirigen a /static-api/*.json generado por
 * `python -m scripts.dump_static_api`. Útil para la demo del pitch sin
 * backend vivo. Activarlo con `NEXT_PUBLIC_USE_STATIC_API=1`.
 */
export const USE_STATIC_API =
  typeof process !== "undefined" &&
  process.env.NEXT_PUBLIC_USE_STATIC_API === "1";

// ---------------------------------------------------------------------------
// Utilidades internas
// ---------------------------------------------------------------------------

/**
 * Saneo idéntico al que hace `scripts/dump_static_api.py` (_safe_fs) al
 * nombrar los ficheros JSON: reemplaza caracteres no válidos como nombre de
 * archivo en Windows por "_". Debe mantenerse en sync con Python.
 */
function safeFsId(raw: string): string {
  return decodeURIComponent(raw).replace(/[\\/:*?"<>|]/g, "_");
}

/**
 * Mapea una ruta de la API real (`/api/...`) a su equivalente estático
 * (`/static-api/*.json`). Devuelve `null` si la ruta no tiene snapshot
 * estático (p. ej. mutaciones o SSE).
 */
function toStaticPath(path: string): string | null {
  // Rutas parametrizadas — orden importa (más específico primero).
  if (path === "/api/stores/granada") return "/static-api/stores-granada.json";
  if (path === "/api/stores/risk") return "/static-api/stores-risk.json";

  const storeMatch = path.match(/^\/api\/stores\/([^/]+)$/);
  if (storeMatch) return `/static-api/stores/${safeFsId(storeMatch[1])}.json`;

  const clusterFbMatch = path.match(/^\/api\/clusters\/([^/]+)\/feedback$/);
  if (clusterFbMatch) {
    return `/static-api/clusters/${safeFsId(clusterFbMatch[1])}-feedback.json`;
  }
  const clusterMatch = path.match(/^\/api\/clusters\/([^/]+)$/);
  if (clusterMatch) return `/static-api/clusters/${safeFsId(clusterMatch[1])}.json`;

  // Rutas simples sin parámetro.
  const SIMPLE: Record<string, string> = {
    "/api/health": "/static-api/health.json",
    "/api/brands": "/static-api/brands.json",
    "/api/overview": "/static-api/overview.json",
    "/api/trend": "/static-api/trend.json",
    "/api/clusters": "/static-api/clusters.json",
    "/api/actions": "/static-api/actions.json",
    "/api/feedback": "/static-api/feedback.json",
    "/api/heatmap/touchpoints": "/static-api/heatmap-touchpoints.json",
    "/api/leaderboard": "/static-api/leaderboard.json",
  };
  return SIMPLE[path] ?? null;
}

function buildUrl(path: string, params?: Record<string, unknown>) {
  // Modo estático: ignoramos params y resolvemos al JSON correspondiente.
  if (USE_STATIC_API && !path.startsWith("http")) {
    const staticPath = toStaticPath(path);
    if (staticPath) {
      // URL absoluta resolviendo sobre el origen actual cuando esté en browser.
      if (typeof window !== "undefined") {
        return new URL(staticPath, window.location.origin).toString();
      }
      return staticPath;
    }
    // Sin equivalente estático (mutación, SSE). Dejamos pasar: el caller
    // debería haber cortocircuitado antes.
  }
  const url = new URL(path.startsWith("http") ? path : `${API_BASE}${path}`);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v === undefined || v === null || v === "") continue;
      url.searchParams.set(k, String(v));
    }
  }
  return url.toString();
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  params?: Record<string, unknown>,
): Promise<T> {
  // En modo estático las mutaciones no tienen backend: devolvemos mocks
  // razonables para que la UI mantenga su flujo sin romper.
  if (USE_STATIC_API) {
    const method = (init.method || "GET").toUpperCase();
    if (method !== "GET") {
      return staticMutationMock<T>(path, init);
    }
  }

  const res = await fetch(buildUrl(path, params), {
    headers: {
      "Content-Type": "application/json",
      ...(init.headers || {}),
    },
    cache: "no-store",
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new ApiError(res.status, `${res.status} ${res.statusText}: ${text}`);
  }
  // algunas respuestas pueden ser vacías (204)
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/**
 * Mock de mutaciones para modo estático. Mantiene el contrato de la API pero
 * devuelve datos creíbles sin llamar al backend.
 */
function staticMutationMock<T>(path: string, init: RequestInit): T {
  // PATCH /api/actions/{id}?new_status=...
  const actionMatch = path.match(/^\/api\/actions\/([^/]+)$/);
  if (actionMatch) {
    // El new_status viaja como query param; el buildUrl original ya lo habría
    // concatenado. Aquí lo dejamos "new" si no viene en body.
    const now = new Date().toISOString();
    const mock: RecommendedAction = {
      action_id: actionMatch[1],
      cluster_id: "",
      brand: "Orange",
      action_type: "faq",
      title: "",
      status: "approved",
      created_at: now,
      updated_at: now,
    };
    return mock as unknown as T;
  }

  // POST /api/pipeline/classify-one
  if (path === "/api/pipeline/classify-one") {
    let text = "";
    try {
      const body = JSON.parse((init.body as string) || "{}");
      text = (body.text as string) || "";
    } catch {
      // ignore
    }
    const mock: ClassifyOneResponse = {
      service_type: "movil_postpago",
      issue_area: "customer_support",
      main_topic: "cobertura",
      customer_stage: "support",
      touchpoint: "physical_store",
      sentiment: "neutral",
      severity: "medium",
      action_recommended: "Revisar atención en tienda física",
      confidence_score: 0.72,
      objection_detected: null,
      motivator_detected: null,
      frustration_detected: null,
      customer_language_phrase: text.slice(0, 60),
      public_reply:
        "Gracias por tu reseña. Lamentamos la experiencia y vamos a revisarla con el equipo de tienda.",
      latency_ms: 0,
      model: "static-mock",
    };
    return mock as unknown as T;
  }

  // Por defecto, devolvemos un objeto vacío para no romper la UI.
  return {} as T;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function brandParam(brand?: BrandFilter) {
  if (!brand || brand === "all") return undefined;
  return brand;
}

// ---------------------------------------------------------------------------
// Endpoints
// ---------------------------------------------------------------------------
export function getHealth() {
  return request<HealthResponse>("/api/health");
}

export function getBrands() {
  return request<string[]>("/api/brands");
}

export function getOverview(
  brand: BrandFilter = "all",
  days = 365,
  filters?: {
    channel?: ChannelFilter;
    retail_family?: RetailFamilyFilter;
  },
) {
  return request<OverviewResponse>("/api/overview", {}, {
    brand: brandParam(brand),
    days,
    channel: filters?.channel === "all" ? undefined : filters?.channel,
    retail_family:
      filters?.retail_family === "all" ? undefined : filters?.retail_family,
  });
}

export function getTrend(
  brand: BrandFilter = "all",
  days = 365,
  filters?: {
    channel?: ChannelFilter;
    retail_family?: RetailFamilyFilter;
  },
) {
  return request<TrendPoint[]>("/api/trend", {}, {
    brand: brandParam(brand),
    days,
    channel: filters?.channel === "all" ? undefined : filters?.channel,
    retail_family:
      filters?.retail_family === "all" ? undefined : filters?.retail_family,
  });
}

export function getStoresGranada(retailFamily: RetailFamilyFilter = "all") {
  return request<GranadaStore[]>("/api/stores/granada", {}, {
    store_family: retailFamily === "all" ? undefined : retailFamily,
  });
}

export function getStore(storeId: string) {
  return request<StoreDetailResponse>(
    `/api/stores/${encodeURIComponent(storeId)}`,
  );
}

export function getRiskStores(filters: {
  retail_family?: RetailFamilyFilter;
  main_topic?: string | null;
  limit?: number;
}) {
  return request<RiskStoreItem[]>("/api/stores/risk", {}, {
    store_family:
      filters.retail_family === "all" ? undefined : filters.retail_family,
    main_topic: filters.main_topic,
    limit: filters.limit ?? 5,
  });
}

export function getClusters(brand: BrandFilter = "all", limit = 20) {
  return request<InsightCluster[]>("/api/clusters", {}, {
    brand: brandParam(brand),
    limit,
  });
}

export function getCluster(clusterId: string) {
  return request<ClusterDetail>(
    `/api/clusters/${encodeURIComponent(clusterId)}`,
  );
}

export function getClusterFeedback(clusterId: string, limit = 10) {
  return request<FeedbackRow[]>(
    `/api/clusters/${encodeURIComponent(clusterId)}/feedback`,
    {},
    { limit },
  );
}

export function getActions(
  brand: BrandFilter = "all",
  status?: string,
  limit = 100,
) {
  return request<RecommendedAction[]>("/api/actions", {}, {
    brand: brandParam(brand),
    status,
    limit,
  });
}

export function patchActionStatus(actionId: string, newStatus: string) {
  // Backend acepta `new_status` como query param (ver api/dashboard.py).
  return request<RecommendedAction>(
    `/api/actions/${encodeURIComponent(actionId)}`,
    { method: "PATCH" },
    { new_status: newStatus },
  );
}

export function classifyOneLive(payload: ClassifyOneRequest) {
  return request<ClassifyOneResponse>("/api/pipeline/classify-one", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface FeedbackPage {
  items: FeedbackRow[];
  total: number;
  limit: number;
  offset: number;
}

export async function searchFeedback(filters: {
  brand?: BrandFilter;
  channel?: ChannelFilter;
  retail_family?: RetailFamilyFilter;
  source?: string;
  province?: string;
  city?: string;
  store_id?: string;
  service_type?: string;
  main_topic?: string;
  sentiment?: string;
  severity?: string;
  rating?: number;
  q?: string;
  limit?: number;
  offset?: number;
}): Promise<FeedbackRow[]> {
  // Backend devuelve {items, total, limit, offset}; la UI consume FeedbackRow[].
  const page = await request<FeedbackPage>("/api/feedback", {}, {
    brand: brandParam(filters.brand),
    channel: filters.channel === "all" ? undefined : filters.channel,
    retail_family:
      filters.retail_family === "all" ? undefined : filters.retail_family,
    source: filters.source,
    province: filters.province,
    city: filters.city,
    store_id: filters.store_id,
    service_type: filters.service_type,
    main_topic: filters.main_topic,
    sentiment: filters.sentiment,
    severity: filters.severity,
    rating: filters.rating,
    q: filters.q,
    limit: filters.limit ?? 200,
    offset: filters.offset ?? 0,
  });
  return page.items ?? [];
}

// ---------------------------------------------------------------------------
// Asistente (SSE)
// ---------------------------------------------------------------------------
export interface AskStreamHandlers {
  onSession?: (session_id: string) => void;
  onToken?: (token: string) => void;
  onToolCall?: (tool: string, args: Record<string, unknown>) => void;
  onToolResult?: (tool: string, result: unknown) => void;
  onFinal?: (text: string) => void;
  onError?: (err: Error) => void;
}

/**
 * Llama al endpoint `/api/ask` (SSE) y emite eventos via callbacks.
 *
 * Devuelve una función `abort()` para cancelar el stream.
 */
export function askAssistantSSE(
  params: {
    session_id: string | null;
    question: string;
    brand?: BrandFilter;
  },
  handlers: AskStreamHandlers,
): () => void {
  const controller = new AbortController();

  // En modo estático no hay backend para el asistente. Emitimos un final
  // informativo y salimos.
  if (USE_STATIC_API) {
    setTimeout(() => {
      handlers.onSession?.("static");
      handlers.onFinal?.(
        "El asistente en vivo no está disponible en el modo demo estático.",
      );
    }, 0);
    return () => controller.abort();
  }

  (async () => {
    try {
      const res = await fetch(buildUrl("/api/ask"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: params.session_id,
          question: params.question,
          brand_context: brandParam(params.brand) ?? "all",
        }),
        signal: controller.signal,
      });
      if (!res.ok || !res.body) {
        throw new Error(`ask failed: ${res.status} ${res.statusText}`);
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      // Parser SSE simple: frames separados por línea en blanco.
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buffer.indexOf("\n\n")) !== -1) {
          const frame = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          dispatchSSEFrame(frame, handlers);
        }
      }
      // flush remaining
      if (buffer.trim().length > 0) {
        dispatchSSEFrame(buffer, handlers);
      }
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      handlers.onError?.(err as Error);
    }
  })();

  return () => controller.abort();
}

function dispatchSSEFrame(frame: string, h: AskStreamHandlers) {
  const lines = frame.split("\n");
  let event = "message";
  const dataLines: string[] = [];
  for (const line of lines) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return;
  let data: Record<string, unknown> = {};
  try {
    data = JSON.parse(dataLines.join("\n"));
  } catch {
    data = { text: dataLines.join("\n") };
  }
  const chunk: AskChunk = { event: event as AskChunk["event"], data };
  switch (chunk.event) {
    case "session":
      h.onSession?.((data.session_id as string) || "");
      break;
    case "token":
      h.onToken?.((data.text as string) || "");
      break;
    case "tool_call":
      h.onToolCall?.(
        (data.tool as string) || "",
        (data.args as Record<string, unknown>) || {},
      );
      break;
    case "tool_result":
      h.onToolResult?.((data.tool as string) || "", data.result);
      break;
    case "final":
      h.onFinal?.((data.text as string) || "");
      break;
    case "error":
      h.onError?.(new Error((data.message as string) || "assistant error"));
      break;
  }
}

export function getSessionMessages(sessionId: string) {
  if (USE_STATIC_API) {
    return Promise.resolve<ChatMessage[]>([]);
  }
  return request<ChatMessage[]>(
    `/api/sessions/${encodeURIComponent(sessionId)}/messages`,
  );
}

// Used for the "Generar respuesta pública con IA" button in the review drawer.
export { classifyOneLive as classifyOne };

// Re-export Brand helpers for convenience.
export type { Brand, BrandFilter };
