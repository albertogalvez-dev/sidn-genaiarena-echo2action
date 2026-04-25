/**
 * Fallback data MUY pequeño (solo para dimensionar skeletons/empty states).
 *
 * Regla: el producto nunca debe mostrar estos datos al usuario final.
 * Si el backend no responde, se pinta un error card con "Reintentar".
 */

import type {
  Brand,
  BrandFilter,
  ChannelFilter,
  RetailFamilyFilter,
} from "./types";

export const BRAND_OPTIONS: { value: BrandFilter; label: string }[] = [
  { value: "all", label: "Todas las marcas" },
  { value: "Orange", label: "Orange" },
  { value: "MASLIFE", label: "MASLIFE" },
];

export const DATE_WINDOW_OPTIONS: { value: number; label: string }[] = [
  { value: 7, label: "Últimos 7 días" },
  { value: 30, label: "Últimos 30 días" },
  { value: 90, label: "Últimos 90 días" },
  { value: 365, label: "Últimos 12 meses" },
];

export const CHANNEL_OPTIONS: { value: ChannelFilter; label: string }[] = [
  { value: "all", label: "Todos los canales" },
  { value: "physical_store", label: "Tiendas físicas" },
  { value: "online", label: "Online" },
];

export const RETAIL_FAMILY_OPTIONS: {
  value: RetailFamilyFilter;
  label: string;
}[] = [
  { value: "all", label: "Todas las redes" },
  { value: "MASLIFE", label: "MASLIFE" },
  { value: "Orange", label: "Orange" },
];

export const ASSISTANT_SUGGESTIONS: string[] = [
  "¿Cuál es la mayor fricción en tiendas Orange Granada?",
  "¿Qué debe corregir marketing esta semana?",
  "Genérame un hook contra la confusión en primera factura",
  "Dame respuestas públicas para las 3 peores reseñas de Almuñécar",
];

// Granada fallback center para inicializar el mapa si todavía no hay tiendas.
export const GRANADA_CENTER: [number, number] = [37.1773, -3.5986];

// Paleta de severidad (la usamos en más de un componente, evita strings dispersos).
export const SEVERITY_COLOR: Record<string, string> = {
  low: "#4CB581",
  medium: "#E8B547",
  high: "#E08046",
  critical: "#D9534F",
};

export const SENTIMENT_COLOR: Record<string, string> = {
  positive: "#4CB581",
  neutral: "#C8C5B8",
  negative: "#D9534F",
  mixed: "#E8B547",
};

export const BRAND_ACCENT: Record<Brand | "all", string> = {
  all: "#D97757",
  Orange: "#FF7900",
  MASLIFE: "#4B6CB7",
};
