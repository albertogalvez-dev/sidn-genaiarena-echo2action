"use client";

import { ArrowLeft, ArrowRight, MapPin, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { getStore, searchFeedback } from "@/lib/api";
import {
  formatDateEs,
  formatNumber,
  formatPercent,
  formatRating,
  sentimentLabelEs,
  severityLabelEs,
  topicLabelEs,
} from "@/lib/format";
import { Badge, sentimentTone, severityTone } from "@/components/ui/badge";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import { ReviewDrawer } from "@/components/review-drawer";
import type {
  FeedbackRow,
  StoreDetailResponse,
  StoreTopicSummary,
} from "@/lib/types";

export function StoreWorkspace({ storeId }: { storeId: string }) {
  const searchParams = useSearchParams();
  const activeTab = searchParams.get("tab") === "insights" ? "insights" : "reviews";
  const [detail, setDetail] = useState<StoreDetailResponse | null>(null);
  const [rows, setRows] = useState<FeedbackRow[]>([]);
  const [selected, setSelected] = useState<FeedbackRow | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    Promise.all([
      getStore(storeId),
      searchFeedback({ store_id: storeId, channel: "physical_store", limit: 200 }),
    ])
      .then(([storeDetail, feedback]) => {
        setDetail(storeDetail);
        setRows(feedback);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [storeId]);

  if (loading) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-36 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (error || !detail) {
    return <ErrorCard message={error ?? "No se pudo cargar la tienda."} onRetry={load} />;
  }

  const store = detail.store;
  const location = [store.address, store.city, store.province]
    .filter(Boolean)
    .join(", ");
  const insights = detail.insights_summary;
  const severity = insights?.severity ?? store.severity;

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-5">
      <Link
        href="/"
        className="inline-flex items-center gap-2 self-start text-sm font-medium text-[var(--muted-foreground)] transition hover:text-[var(--foreground)]"
      >
        <ArrowLeft className="h-4 w-4" />
        Volver al overview
      </Link>

      <section className="card-surface px-5 py-5">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="eyebrow">Tienda física</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-semibold tracking-tight text-[var(--foreground)]">
                {store.store_name_display ?? store.name}
              </h1>
              <Badge tone="neutral">{store.store_family ?? store.brand}</Badge>
              {severity ? (
                <Badge tone={severityTone(severity)}>
                  Severidad {severityLabelEs(severity).toLowerCase()}
                </Badge>
              ) : null}
            </div>
            <p className="mt-3 flex items-start gap-2 text-sm text-[var(--muted-foreground)]">
              <MapPin className="mt-0.5 h-4 w-4 shrink-0" />
              {location || "Dirección no disponible"}
            </p>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-4 lg:min-w-[420px]">
            <StoreMetric label="Reseñas" value={formatNumber(store.review_count)} />
            <StoreMetric label="Rating" value={formatRating(store.avg_rating)} />
            <StoreMetric
              label="Negativas"
              value={formatPercent(insights?.pct_negative ?? store.pct_negative, 0, true)}
            />
            <StoreMetric
              label="Top tema"
              value={insights?.top_issue_label ?? topicLabelEs(store.top_issue)}
            />
          </div>
        </div>
      </section>

      <nav className="flex flex-wrap items-center gap-2">
        <TabLink storeId={storeId} tab="insights" active={activeTab === "insights"}>
          Insights de tienda
        </TabLink>
        <TabLink storeId={storeId} tab="reviews" active={activeTab === "reviews"}>
          Reseñas
        </TabLink>
      </nav>

      {activeTab === "insights" ? (
        <StoreInsights detail={detail} rows={rows} />
      ) : (
        <StoreReviews rows={rows} onSelect={setSelected} />
      )}

      <ReviewDrawer review={selected} onClose={() => setSelected(null)} />
    </div>
  );
}

function TabLink({
  storeId,
  tab,
  active,
  children,
}: {
  storeId: string;
  tab: "reviews" | "insights";
  active: boolean;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={`/stores/${encodeURIComponent(storeId)}?tab=${tab}`}
      className={
        active
          ? "rounded-full bg-[var(--accent)] px-4 py-2 text-sm font-medium text-white"
          : "rounded-full border border-[var(--border)] bg-[var(--card)] px-4 py-2 text-sm font-medium text-[var(--muted-foreground)] transition hover:border-[var(--accent)] hover:text-[var(--foreground)]"
      }
    >
      {children}
    </Link>
  );
}

function StoreInsights({
  detail,
  rows,
}: {
  detail: StoreDetailResponse;
  rows: FeedbackRow[];
}) {
  const insights = detail.insights_summary;
  const topTopics = detail.top_topics ?? [];
  const severitySplit = detail.severity_split ?? {
    critical: 0,
    high: 0,
    medium: 0,
    low: 0,
  };
  const riskRows = rows
    .filter((row) => row.severity === "critical" || row.severity === "high")
    .slice(0, 5);
  const storeId = detail.store.store_id;
  const criticalHigh =
    (severitySplit.critical ?? 0) + (severitySplit.high ?? 0);
  const totalSeverity =
    (severitySplit.critical ?? 0) +
    (severitySplit.high ?? 0) +
    (severitySplit.medium ?? 0) +
    (severitySplit.low ?? 0);

  const nextSteps = buildNextSteps(insights?.top_issue, insights?.top_issue_label);

  return (
    <div className="grid gap-4 lg:grid-cols-[1.05fr_0.95fr]">
      <section className="card-surface flex flex-col gap-5 px-5 py-5">
        <div>
          <p className="eyebrow">Insight principal</p>
          <h2 className="mt-2 text-xl font-semibold tracking-tight text-[var(--foreground)]">
            {insights?.top_issue_label
              ? `${insights.top_issue_label} concentra la fricción accionable.`
              : "Sin fricción prioritaria detectada en esta tienda."}
          </h2>
          <p className="mt-3 text-sm leading-6 text-[var(--muted-foreground)]">
            {insights?.suggested_action ??
              "Revisa las reseñas recientes y prioriza los casos con severidad alta o crítica."}
          </p>
        </div>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <StoreMetric
            label="Reseñas"
            value={formatNumber(insights?.review_count ?? 0)}
          />
          <StoreMetric
            label="Negativas"
            value={formatNumber(insights?.negative_count ?? 0)}
          />
          <StoreMetric
            label="Ratio negativo"
            value={formatPercent(insights?.pct_negative, 0, true)}
          />
          <StoreMetric
            label="Severidad"
            value={severityLabelEs(insights?.severity)}
          />
        </div>

        <div className="flex flex-col gap-2 rounded-xl border border-[var(--border)] bg-[var(--muted)] px-4 py-3">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
              Distribución de severidad
            </p>
            <span className="text-xs text-[var(--muted-foreground)]">
              {formatNumber(totalSeverity)} clasificadas
            </span>
          </div>
          <SeverityBar split={severitySplit} />
          <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[0.72rem] text-[var(--muted-foreground)]">
            <SeverityLegend
              color="#D9534F"
              label="Crítica"
              value={severitySplit.critical ?? 0}
            />
            <SeverityLegend
              color="#E08046"
              label="Alta"
              value={severitySplit.high ?? 0}
            />
            <SeverityLegend
              color="#E8B547"
              label="Media"
              value={severitySplit.medium ?? 0}
            />
            <SeverityLegend
              color="#4CB581"
              label="Baja"
              value={severitySplit.low ?? 0}
            />
          </div>
        </div>

        <div className="flex flex-col gap-3 rounded-xl border border-[var(--border)] bg-[var(--card)] px-4 py-4">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-strong)]" />
            <div>
              <p className="text-sm font-semibold text-[var(--foreground)]">
                Siguiente paso en tienda
              </p>
              <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                Plan sugerido para las próximas 2 semanas.
              </p>
            </div>
          </div>
          <ul className="grid gap-2">
            {nextSteps.map((step, i) => (
              <li
                key={i}
                className="flex items-start gap-2 text-sm leading-6 text-[var(--foreground)]"
              >
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--accent)]" />
                <span>{step}</span>
              </li>
            ))}
          </ul>
          <Link
            href={`/review-explorer?store_id=${encodeURIComponent(storeId)}`}
            className="mt-1 inline-flex items-center gap-1.5 self-start rounded-lg bg-[var(--accent)] px-3 py-2 text-xs font-medium text-white transition hover:bg-[var(--accent-strong)]"
          >
            Ver {formatNumber(criticalHigh)} reseñas prioritarias
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </section>

      <section className="card-surface px-5 py-5">
        <p className="eyebrow">Temas principales</p>
        <div className="mt-3 flex flex-col gap-2">
          {topTopics.length === 0 ? (
            <p className="text-sm text-[var(--muted-foreground)]">
              No hay temas suficientes para priorizar.
            </p>
          ) : (
            topTopics.map((topic) => <TopicRow key={topic.main_topic} topic={topic} />)
          )}
        </div>
      </section>

      <section className="card-surface px-5 py-5 lg:col-span-2">
        <p className="eyebrow">Evidencia crítica y alta</p>
        <div className="mt-3 grid gap-2">
          {riskRows.length === 0 ? (
            <p className="text-sm text-[var(--muted-foreground)]">
              No hay reseñas críticas o altas en esta tienda.
            </p>
          ) : (
            riskRows.map((row) => (
              <article
                key={row.feedback_id}
                className="rounded-lg border border-[var(--border)] bg-[var(--muted)] px-3 py-3"
              >
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  {row.severity ? (
                    <Badge tone={severityTone(row.severity)}>
                      {severityLabelEs(row.severity)}
                    </Badge>
                  ) : null}
                  <Badge tone="neutral">{topicLabelEs(row.main_topic)}</Badge>
                  <span className="text-xs text-[var(--muted-foreground)]">
                    {formatDateEs(row.review_date)}
                  </span>
                </div>
                <p className="text-sm leading-6 text-[var(--foreground)]">
                  {row.review_text}
                </p>
              </article>
            ))
          )}
        </div>
      </section>
    </div>
  );
}

function SeverityBar({
  split,
}: {
  split: { critical?: number; high?: number; medium?: number; low?: number };
}) {
  const critical = split.critical ?? 0;
  const high = split.high ?? 0;
  const medium = split.medium ?? 0;
  const low = split.low ?? 0;
  const total = critical + high + medium + low || 1;
  const seg = (value: number) => `${(value / total) * 100}%`;
  return (
    <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-[var(--border)]">
      {critical > 0 ? (
        <span style={{ width: seg(critical), background: "#D9534F" }} />
      ) : null}
      {high > 0 ? (
        <span style={{ width: seg(high), background: "#E08046" }} />
      ) : null}
      {medium > 0 ? (
        <span style={{ width: seg(medium), background: "#E8B547" }} />
      ) : null}
      {low > 0 ? (
        <span style={{ width: seg(low), background: "#4CB581" }} />
      ) : null}
    </div>
  );
}

function SeverityLegend({
  color,
  label,
  value,
}: {
  color: string;
  label: string;
  value: number;
}) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="h-2 w-2 rounded-full"
        style={{ background: color }}
        aria-hidden
      />
      {label} · {formatNumber(value)}
    </span>
  );
}

function buildNextSteps(topic?: string | null, topicLabel?: string | null) {
  const label = (topicLabel ?? topicLabelEs(topic) ?? "la fricción detectada").toLowerCase();
  switch (topic) {
    case "bad_attention":
      return [
        `Sesión de 45' con el equipo de tienda para revisar los verbatim de "${label}".`,
        "Activar script de apertura y cierre amable en caja durante 2 semanas.",
        "Seguimiento semanal del ratio negativo en el stand-up de retail.",
      ];
    case "long_wait":
      return [
        "Refuerzo de personal en franja 17:00–20:00 los jueves y sábados.",
        "Piloto de cita previa para altas y portabilidades.",
        "Cartel en tienda con tiempo estimado de espera visible.",
      ];
    case "coverage_issue":
      return [
        "Mapa de cobertura real por código postal visible en tienda.",
        "Entrenamiento al personal para escalar incidencias a red en 24 h.",
        "Follow-up proactivo al cliente a los 7 días de la queja.",
      ];
    case "billing_error":
      return [
        "Revisión quincenal de facturación con el equipo de back-office.",
        "Checklist de verificación en alta para evitar cargos duplicados.",
        "FAQ pública + respuesta guiada para las 5 dudas más frecuentes.",
      ];
    case "not_resolved":
      return [
        "Asignar un owner por caso no resuelto > 72 h.",
        "Revisión diaria de tickets abiertos con CX central.",
        "Encuesta post-resolución para medir cierre efectivo.",
      ];
    case "pricing_complaint":
      return [
        "Email proactivo al cliente 15 días antes de cualquier subida.",
        "Argumentario de valor en tienda para renovaciones sensibles.",
        "Cupón de fidelización personalizado para casos con riesgo de baja.",
      ];
    default:
      return [
        `Priorizar ${label} en la reunión semanal de tienda.`,
        "Revisar las 5 reseñas críticas más recientes y preparar respuesta pública.",
        "Medir el impacto a 2 semanas sobre rating medio y ratio negativo.",
      ];
  }
}

function TopicRow({ topic }: { topic: StoreTopicSummary }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-[var(--border)] px-3 py-2">
      <div className="min-w-0">
        <p className="text-sm font-medium text-[var(--foreground)]">
          {topic.topic_label ?? topicLabelEs(topic.main_topic)}
        </p>
        <p className="text-xs text-[var(--muted-foreground)]">
          {formatNumber(topic.review_count)} reseñas · {formatRating(topic.avg_rating)}
        </p>
      </div>
      <Badge tone={severityTone(topic.severity)}>
        {severityLabelEs(topic.severity)}
      </Badge>
    </div>
  );
}

function StoreReviews({
  rows,
  onSelect,
}: {
  rows: FeedbackRow[];
  onSelect: (row: FeedbackRow) => void;
}) {
  if (rows.length === 0) {
    return (
      <div className="card-muted px-5 py-6 text-sm text-[var(--muted-foreground)]">
        No hay reseñas para esta tienda.
      </div>
    );
  }

  return (
    <div className="card-surface overflow-hidden">
      <div className="overflow-x-auto">
        <table className="table-dense w-full text-sm">
          <thead className="bg-[var(--muted)] text-left text-[0.72rem] uppercase tracking-wider text-[var(--muted-foreground)]">
            <tr>
              <th>Fecha</th>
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
                onClick={() => onSelect(row)}
                className="cursor-pointer border-t border-[var(--border)] hover:bg-[var(--muted)]"
              >
                <td className="whitespace-nowrap text-[var(--muted-foreground)]">
                  {formatDateEs(row.review_date)}
                </td>
                <td>{row.rating != null ? formatRating(row.rating) : "—"}</td>
                <td className="max-w-[560px] truncate">{row.review_text}</td>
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
