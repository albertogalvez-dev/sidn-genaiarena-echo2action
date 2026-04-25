"use client";

import { ArrowRight, MapPin } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { getClusters, getOverview, getRiskStores } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import {
  formatNumber,
  formatRating,
  severityLabelEs,
  topicLabelEs,
} from "@/lib/format";
import { Badge, severityTone } from "@/components/ui/badge";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import type { InsightCluster, OverviewResponse, RiskStoreItem } from "@/lib/types";

export function DecisionHeader() {
  const { channel } = useAppStore();

  if (channel === "physical_store") {
    return <RetailDecisionHeader />;
  }

  return <GlobalDecisionHeader />;
}

function GlobalDecisionHeader() {
  const { brand } = useAppStore();
  const [cluster, setCluster] = useState<InsightCluster | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    getClusters(brand, 1)
      .then((cs) => {
        setCluster(cs?.[0] ?? null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getClusters(brand, 1)
      .then((cs) => {
        if (!cancelled) setCluster(cs?.[0] ?? null);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [brand]);

  if (loading) {
    return (
      <section className="card-surface px-6 py-7">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="mt-4 h-10 w-full max-w-3xl" />
        <Skeleton className="mt-3 h-6 w-80" />
      </section>
    );
  }

  if (error) {
    return <ErrorCard onRetry={load} message={error} />;
  }

  if (!cluster) {
    return (
      <section className="card-surface px-6 py-7">
        <p className="eyebrow">Pulso ejecutivo</p>
        <h1 className="mt-2 text-2xl font-semibold leading-tight tracking-tight text-[var(--foreground)] md:text-3xl">
          Sin clusters priorizados para el filtro actual.
        </h1>
      </section>
    );
  }

  const severity = cluster.severity ?? inferSeverity(cluster.avg_severity_score);
  const impact = cluster.impact_score?.toFixed(1) ?? "—";

  return (
    <section className="card-surface flex flex-col gap-4 px-6 py-7 md:flex-row md:items-start md:justify-between">
      <div className="max-w-3xl space-y-3">
        <p className="eyebrow">Pulso ejecutivo</p>
        <h1 className="text-2xl font-semibold leading-tight tracking-tight text-[var(--foreground)] md:text-[2rem] md:leading-[1.15]">
          Hoy la mayor fricción de tus clientes:{" "}
          <span className="text-[var(--accent-strong)]">
            {cluster.cluster_label}
          </span>
          .
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="neutral">
            {formatNumber(cluster.review_count)} reseñas
          </Badge>
          <Badge tone={severityTone(severity)}>
            Severidad {severityLabelEs(severity).toLowerCase()}
          </Badge>
          <Badge tone="accent">Impacto {impact}/10</Badge>
        </div>
      </div>
      <Link
        href={`/insights#cluster-${cluster.cluster_id}`}
        className="inline-flex items-center gap-2 self-start rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-[var(--accent-strong)]"
      >
        Ver acción recomendada
        <ArrowRight className="h-4 w-4" />
      </Link>
    </section>
  );
}

function RetailDecisionHeader() {
  const { brand, channel, retailFamily, days } = useAppStore();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [riskStores, setRiskStores] = useState<RiskStoreItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    getOverview(brand, days, {
      channel,
      retail_family: retailFamily,
    })
      .then(async (data) => {
        setOverview(data);
        const items = await getRiskStores({
          retail_family: retailFamily,
          main_topic: data.retail_highlight?.main_topic,
          limit: 5,
        });
        setRiskStores(items);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getOverview(brand, days, {
      channel,
      retail_family: retailFamily,
    })
      .then(async (data) => {
        if (cancelled) return;
        setOverview(data);
        const items = await getRiskStores({
          retail_family: retailFamily,
          main_topic: data.retail_highlight?.main_topic,
          limit: 5,
        });
        if (!cancelled) setRiskStores(items);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [brand, channel, retailFamily, days]);

  if (loading) {
    return (
      <div className="flex flex-col gap-3">
        <section className="card-surface px-6 py-7">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="mt-4 h-10 w-full max-w-3xl" />
          <Skeleton className="mt-3 h-6 w-96" />
        </section>
        <Skeleton className="h-28 w-full" />
      </div>
    );
  }

  if (error) {
    return <ErrorCard onRetry={load} message={error} />;
  }

  const highlight = overview?.retail_highlight;
  const severity = highlight?.severity ?? inferSeverity(highlight?.avg_severity_score);
  const topic = highlight?.topic_label ?? topicLabelEs(highlight?.main_topic);
  const firstRisk = riskStores[0];

  return (
    <div className="flex flex-col gap-3">
      <section className="card-surface flex flex-col gap-4 px-6 py-7 md:flex-row md:items-start md:justify-between">
        <div className="max-w-3xl space-y-3">
          <p className="eyebrow">Pulso retail</p>
          <h1 className="text-2xl font-semibold leading-tight tracking-tight text-[var(--foreground)] md:text-[2rem] md:leading-[1.15]">
            Hoy la mayor fricción en tiendas físicas es{" "}
            <span className="text-[var(--accent-strong)]">
              {topic.toLowerCase()}
            </span>
            .
          </h1>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="neutral">
              {formatNumber(highlight?.review_count ?? overview?.n_feedback ?? 0)} reseñas
            </Badge>
            <Badge tone={severityTone(severity)}>
              Severidad {severityLabelEs(severity).toLowerCase()}
            </Badge>
            <Badge tone="accent">
              Impacto {(highlight?.impact_score ?? 0).toFixed(1)}/10
            </Badge>
            <Badge tone="neutral">
              {retailFamily === "all" ? "MASLIFE + Orange" : retailFamily}
            </Badge>
          </div>
        </div>
        {firstRisk ? (
          <Link
            href={`/stores/${encodeURIComponent(firstRisk.store_id)}?tab=insights`}
            className="inline-flex items-center gap-2 self-start rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-[var(--accent-strong)]"
          >
            Ir a la tienda prioritaria
            <ArrowRight className="h-4 w-4" />
          </Link>
        ) : null}
      </section>
      <RetailRiskStores stores={riskStores} topic={topic} />
    </div>
  );
}

function RetailRiskStores({
  stores,
  topic,
}: {
  stores: RiskStoreItem[];
  topic: string;
}) {
  if (stores.length === 0) {
    return (
      <section className="card-muted px-5 py-4 text-sm text-[var(--muted-foreground)]">
        No hay tiendas en severidad Alta o Crítica para {topic.toLowerCase()}.
      </section>
    );
  }

  return (
    <section className="card-surface px-5 py-4">
      <div className="mb-3 flex flex-col gap-1 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">Tiendas con mayor riesgo</p>
          <h2 className="text-lg font-semibold tracking-tight text-[var(--foreground)]">
            Dónde actuar primero sobre {topic.toLowerCase()}
          </h2>
        </div>
        <p className="text-xs text-[var(--muted-foreground)]">
          Click para revisar KPIs, insights y reseñas de la tienda.
        </p>
      </div>
      <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-5">
        {stores.map((store) => (
          <Link
            key={store.store_id}
            href={`/stores/${encodeURIComponent(store.store_id)}?tab=insights`}
            className="group flex min-h-[150px] flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--card)] px-3 py-3 transition hover:border-[var(--accent)] hover:shadow-[var(--shadow-elevated)]"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-semibold leading-snug text-[var(--foreground)]">
                  {store.store_name_display ?? store.name}
                </p>
                <p className="mt-1 flex items-start gap-1 text-xs leading-4 text-[var(--muted-foreground)]">
                  <MapPin className="mt-0.5 h-3 w-3 shrink-0" />
                  <span className="line-clamp-2">
                    {[store.address, store.city].filter(Boolean).join(", ")}
                  </span>
                </p>
              </div>
              <Badge tone="neutral" className="shrink-0">
                {store.store_family ?? store.brand}
              </Badge>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-1.5">
              <Badge tone={severityTone(store.severity)}>
                {severityLabelEs(store.severity)}
              </Badge>
              <Badge tone="accent">
                {formatNumber(store.affected_review_count)} reseñas
              </Badge>
              <span className="text-xs text-[var(--muted-foreground)]">
                {formatRating(store.topic_avg_rating ?? store.avg_rating)}
              </span>
            </div>
            <p className="mt-3 text-xs font-medium text-[var(--accent-strong)] transition group-hover:translate-x-0.5">
              Ver problema en tienda →
            </p>
          </Link>
        ))}
      </div>
    </section>
  );
}

function inferSeverity(score: number | null | undefined) {
  if (!score) return undefined;
  if (score >= 3.5) return "critical" as const;
  if (score >= 2.5) return "high" as const;
  if (score >= 1.5) return "medium" as const;
  return "low" as const;
}
