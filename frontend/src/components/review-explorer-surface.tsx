"use client";

import { Download, MapPin, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { getStore, searchFeedback } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import {
  formatDateEs,
  formatNumber,
  formatRating,
  sentimentLabelEs,
  severityLabelEs,
  sourceLabelEs,
  topicLabelEs,
} from "@/lib/format";
import { Badge, sentimentTone, severityTone } from "@/components/ui/badge";
import { ReviewDrawer } from "@/components/review-drawer";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import type { FeedbackRow, StoreDetailResponse } from "@/lib/types";

const SOURCE_OPTIONS = [
  { value: "all", label: "Todas las fuentes" },
  { value: "google_reviews", label: "Google Reviews" },
  { value: "google_play", label: "Google Play" },
  { value: "trustpilot", label: "Trustpilot" },
];

const SENTIMENT_OPTIONS = [
  { value: "all", label: "Todos los sentimientos" },
  { value: "positive", label: "Positivo" },
  { value: "neutral", label: "Neutro" },
  { value: "negative", label: "Negativo" },
  { value: "mixed", label: "Mixto" },
];

const SEVERITY_OPTIONS = [
  { value: "all", label: "Toda severidad" },
  { value: "critical", label: "Crítica" },
  { value: "high", label: "Alta" },
  { value: "medium", label: "Media" },
  { value: "low", label: "Baja" },
];

function toCSV(rows: FeedbackRow[]): string {
  const headers = [
    "feedback_id",
    "review_date",
    "brand",
    "source",
    "location_name",
    "city",
    "province",
    "rating",
    "sentiment",
    "severity",
    "main_topic",
    "action_recommended",
    "review_text",
  ];
  const escape = (value: unknown) => {
    const text = value === null || value === undefined ? "" : String(value);
    if (text.includes('"') || text.includes(",") || text.includes("\n")) {
      return `"${text.replace(/"/g, '""')}"`;
    }
    return text;
  };
  const body = rows
    .map((row) =>
      headers
        .map((header) => escape((row as unknown as Record<string, unknown>)[header]))
        .join(","),
    )
    .join("\n");
  return `${headers.join(",")}\n${body}`;
}

export function ReviewExplorerSurface() {
  const { brand, channel, retailFamily } = useAppStore();
  const searchParams = useSearchParams();
  const storeIdParam = searchParams.get("store_id") ?? undefined;

  const [rows, setRows] = useState<FeedbackRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState("all");
  const [sentiment, setSentiment] = useState("all");
  const [severity, setSeverity] = useState("all");
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<FeedbackRow | null>(null);
  const [storeDetail, setStoreDetail] = useState<StoreDetailResponse | null>(null);
  const [storeLoading, setStoreLoading] = useState(false);
  const [storeError, setStoreError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    searchFeedback({
      brand: storeIdParam || channel === "physical_store" ? undefined : brand,
      channel: storeIdParam ? "physical_store" : channel,
      retail_family: storeIdParam ? undefined : retailFamily,
      source: source === "all" ? undefined : source,
      sentiment: sentiment === "all" ? undefined : sentiment,
      severity: severity === "all" ? undefined : severity,
      store_id: storeIdParam,
      q: q.trim() || undefined,
      limit: 200,
    })
      .then((items) => setRows(items))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [
    brand,
    channel,
    retailFamily,
    source,
    sentiment,
    severity,
    storeIdParam,
  ]);

  useEffect(() => {
    if (!storeIdParam) {
      setStoreDetail(null);
      setStoreError(null);
      setStoreLoading(false);
      return;
    }

    setStoreLoading(true);
    setStoreError(null);
    getStore(storeIdParam)
      .then((detail) => setStoreDetail(detail))
      .catch((err) => setStoreError(err.message))
      .finally(() => setStoreLoading(false));
  }, [storeIdParam]);

  const exportCsv = () => {
    const csv = toCSV(rows);
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `feedback2action_reviews_${Date.now()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const store = storeDetail?.store;
  const storeLocation = [store?.address, store?.city, store?.province]
    .filter(Boolean)
    .join(", ");

  return (
    <div className="flex flex-col gap-4">
      {storeIdParam ? (
        storeLoading ? (
          <Skeleton className="h-28 w-full" />
        ) : store ? (
          <div className="card-surface flex flex-col gap-3 px-4 py-4">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div className="min-w-0">
                <p className="eyebrow">Tienda seleccionada</p>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <p className="text-lg font-semibold text-[var(--foreground)]">
                    {store.store_name_display ?? store.name}
                  </p>
                  <Badge tone="neutral">
                    {store.store_family ?? store.brand}
                  </Badge>
                </div>
                <p className="mt-2 flex items-center gap-2 text-sm text-[var(--muted-foreground)]">
                  <MapPin className="h-4 w-4" />
                  {storeLocation || "Dirección no disponible"}
                </p>
              </div>
              <div className="grid grid-cols-3 gap-3 text-sm md:min-w-[280px]">
                <StoreMetric
                  label="Reseñas"
                  value={formatNumber(store.review_count)}
                />
                <StoreMetric
                  label="Rating"
                  value={formatRating(store.avg_rating)}
                />
                <StoreMetric
                  label="Severidad"
                  value={severityLabelEs(
                    !store.avg_severity_score || store.avg_severity_score <= 1.5
                      ? "low"
                      : store.avg_severity_score <= 2.5
                        ? "medium"
                        : store.avg_severity_score <= 3.5
                          ? "high"
                          : "critical",
                  )}
                />
              </div>
            </div>
            <p className="text-sm text-[var(--muted-foreground)]">
              Explorer filtrado a las reseñas de esta tienda.
            </p>
          </div>
        ) : storeError ? (
          <ErrorCard message={storeError} />
        ) : null
      ) : null}

      <div className="card-surface flex flex-col gap-3 px-4 py-3">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--muted-foreground)]" />
            <input
              value={q}
              onChange={(event) => setQ(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") load();
              }}
              placeholder="Buscar por texto libre..."
              className="h-9 w-full rounded-lg border border-[var(--border)] bg-[var(--card)] pl-9 pr-3 text-sm outline-none focus:border-[var(--accent)] focus:ring-2 focus:ring-[var(--ring)]"
            />
          </div>
          <button
            type="button"
            onClick={exportCsv}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 text-sm font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)]"
          >
            <Download className="h-4 w-4" />
            Exportar CSV
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select value={source} onValueChange={setSource}>
            <SelectTrigger ariaLabel="Fuente">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SOURCE_OPTIONS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={sentiment} onValueChange={setSentiment}>
            <SelectTrigger ariaLabel="Sentimiento">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SENTIMENT_OPTIONS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={severity} onValueChange={setSeverity}>
            <SelectTrigger ariaLabel="Severidad">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SEVERITY_OPTIONS.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {store ? (
            <Badge tone="accent">
              {store.store_family ?? store.brand} · {store.store_name_display ?? store.name}
            </Badge>
          ) : null}
          <span className="ml-auto text-xs text-[var(--muted-foreground)]">
            {loading ? "Cargando..." : `${rows.length} resultados`}
          </span>
        </div>
      </div>

      {loading ? (
        <div className="flex flex-col gap-2">
          {Array.from({ length: 8 }).map((_, index) => (
            <Skeleton key={index} className="h-10 w-full" />
          ))}
        </div>
      ) : error ? (
        <ErrorCard message={error} onRetry={load} />
      ) : rows.length === 0 ? (
        <div className="card-muted px-5 py-6 text-sm text-[var(--muted-foreground)]">
          No hay reseñas para este filtro.
        </div>
      ) : (
        <div className="card-surface overflow-hidden">
          <div className="overflow-x-auto">
            <table className="table-dense w-full text-sm">
              <thead className="bg-[var(--muted)] text-left text-[0.72rem] uppercase tracking-wider text-[var(--muted-foreground)]">
                <tr>
                  <th>Fecha</th>
                  <th>Marca</th>
                  <th>Fuente</th>
                  <th>Tienda</th>
                  <th>Rating</th>
                  <th>Texto</th>
                  <th>Tema</th>
                  <th>Severidad</th>
                  <th>Sentimiento</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr
                    key={row.feedback_id}
                    onClick={() => setSelected(row)}
                    className="cursor-pointer border-t border-[var(--border)] hover:bg-[var(--muted)]"
                  >
                    <td className="whitespace-nowrap text-[var(--muted-foreground)]">
                      {formatDateEs(row.review_date)}
                    </td>
                    <td className="font-medium">{row.brand}</td>
                    <td className="text-[var(--muted-foreground)]">
                      {sourceLabelEs(row.source)}
                    </td>
                    <td className="max-w-[220px] truncate">
                      {row.location_name ?? row.city ?? "—"}
                    </td>
                    <td>{row.rating != null ? formatRating(row.rating) : "—"}</td>
                    <td className="max-w-[420px] truncate">{row.review_text}</td>
                    <td className="text-[var(--muted-foreground)]">
                      {topicLabelEs(row.main_topic)}
                    </td>
                    <td>
                      {row.severity ? (
                        <Badge tone={severityTone(row.severity)}>
                          {severityLabelEs(row.severity)}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>
                      {row.sentiment ? (
                        <Badge tone={sentimentTone(row.sentiment)}>
                          {sentimentLabelEs(row.sentiment)}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ReviewDrawer review={selected} onClose={() => setSelected(null)} />
    </div>
  );
}

function StoreMetric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[0.65rem] uppercase tracking-wider text-[var(--muted-foreground)]">
        {label}
      </p>
      <p className="mt-0.5 font-medium text-[var(--foreground)]">{value}</p>
    </div>
  );
}
