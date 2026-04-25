/**
 * Helpers de formateo en español para el dashboard.
 */
import { formatDistanceToNow, format, parseISO } from "date-fns";
import { es } from "date-fns/locale";

export function formatNumber(value: number | null | undefined, digits = 0) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("es-ES", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(value);
}

export function formatPercent(
  value: number | null | undefined,
  digits = 0,
  isRatio = true,
) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const pct = isRatio ? value * 100 : value;
  return `${new Intl.NumberFormat("es-ES", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(pct)}\u00a0%`;
}

export function formatRating(value: number | null | undefined) {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${value.toFixed(1).replace(".", ",")} ★`;
}

export function formatDateEs(iso?: string | null, fmt = "d MMM yyyy") {
  if (!iso) return "—";
  try {
    const d = typeof iso === "string" ? parseISO(iso) : iso;
    return format(d, fmt, { locale: es });
  } catch {
    return iso;
  }
}

export function timeAgoEs(iso?: string | null) {
  if (!iso) return "—";
  try {
    return formatDistanceToNow(parseISO(iso), { addSuffix: true, locale: es });
  } catch {
    return "—";
  }
}

export function severityToScore(s?: string | null): number {
  switch (s) {
    case "critical":
      return 4;
    case "high":
      return 3;
    case "medium":
      return 2;
    case "low":
      return 1;
    default:
      return 0;
  }
}

export function severityLabelEs(s?: string | null) {
  switch (s) {
    case "critical":
      return "Crítica";
    case "high":
      return "Alta";
    case "medium":
      return "Media";
    case "low":
      return "Baja";
    default:
      return "—";
  }
}

export function sentimentLabelEs(s?: string | null) {
  switch (s) {
    case "positive":
      return "Positivo";
    case "neutral":
      return "Neutro";
    case "negative":
      return "Negativo";
    case "mixed":
      return "Mixto";
    default:
      return "—";
  }
}

export function touchpointLabelEs(t?: string | null) {
  switch (t) {
    case "physical_store":
      return "Tienda física";
    case "app":
      return "App";
    case "web":
      return "Web";
    case "customer_support":
      return "Atención al cliente";
    case "technician_visit":
      return "Visita técnica";
    case "call_center":
      return "Call center";
    default:
      return t || "—";
  }
}

export function topicLabelEs(topic?: string | null) {
  switch (topic) {
    case "unexpected_charge":
      return "Cobros inesperados";
    case "billing_error":
      return "Errores de facturación";
    case "misleading_offer":
      return "Oferta poco clara";
    case "outage":
      return "Caídas de servicio";
    case "poor_coverage":
      return "Mala cobertura";
    case "coverage_issue":
      return "Problemas de cobertura";
    case "slow_speed":
      return "Velocidad lenta";
    case "long_wait":
      return "Esperas largas en tienda";
    case "not_resolved":
      return "Problema sin resolver";
    case "bad_attention":
      return "Mala atención";
    case "installation_delay":
      return "Retraso de instalación";
    case "installation_issue":
      return "Problema de instalación";
    case "portability_issue":
      return "Incidencia de portabilidad";
    case "login_issue":
      return "Problema de acceso";
    case "app_issue":
      return "Problema con la app";
    case "pricing_complaint":
      return "Cambios de tarifa sin aviso";
    case "good_attention":
      return "Buena atención";
    case "good_price":
      return "Buen precio";
    default:
      return topic || "—";
  }
}

export function stageLabelEs(s?: string | null) {
  switch (s) {
    case "acquisition":
      return "Adquisición";
    case "onboarding":
      return "Alta";
    case "daily_use":
      return "Uso diario";
    case "support":
      return "Soporte";
    case "renewal":
      return "Renovación";
    case "cancellation":
      return "Baja";
    case "post_resolution":
      return "Post resolución";
    default:
      return s || "—";
  }
}

export function sourceLabelEs(source?: string | null) {
  switch (source) {
    case "google_reviews":
      return "Google Reviews";
    case "google_play":
      return "Google Play";
    case "trustpilot":
      return "Trustpilot";
    case "app_store":
      return "App Store";
    case "twitter":
    case "x":
      return "X (Twitter)";
    case "facebook":
      return "Facebook";
    // En la demo se normaliza a Google Reviews, pero por si queda alguna
    // fila sin migrar mostramos algo legible en vez del id técnico.
    case "synthetic_demo":
      return "Google Reviews";
    default:
      return source || "—";
  }
}

export function actionTypeLabelEs(type?: string | null) {
  switch (type) {
    case "faq":
      return "FAQ";
    case "copy_improvement":
      return "Copy comercial";
    case "ad_hook":
      return "Hook publicitario";
    case "ab_test":
      return "Test A/B";
    case "public_reply":
      return "Respuesta pública";
    case "cx_recommendation":
      return "Recomendación CX";
    default:
      return type || "—";
  }
}
