"use client";

import { useEffect, useState } from "react";
import { getOverview } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import {
  formatNumber,
  formatPercent,
  formatRating,
  topicLabelEs,
  touchpointLabelEs,
} from "@/lib/format";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import type { OverviewResponse } from "@/lib/types";

/**
 * 4 KPIs del Overview (§6.3 paso 3):
 * volumen · rating medio · % negativas · top fricción.
 */
export function MetricRibbon() {
  const { brand, channel, retailFamily, days } = useAppStore();
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getOverview(brand, days, {
      channel,
      retail_family: retailFamily,
    })
      .then((d) => {
        if (!cancelled) setData(d);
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
  }, [brand, channel, retailFamily, days]);

  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="card-surface px-4 py-4">
            <Skeleton className="h-3 w-20" />
            <Skeleton className="mt-3 h-7 w-24" />
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <ErrorCard
        onRetry={() => {
          setLoading(true);
          setError(null);
          getOverview(brand, days, {
            channel,
            retail_family: retailFamily,
          })
            .then((d) => setData(d))
            .catch((e) => setError(e.message))
            .finally(() => setLoading(false));
        }}
        message={error}
      />
    );
  }

  // En modo "Tiendas físicas" el KPI de Top fricción debe alinearse con el
  // hero (retail_highlight). Si no, mostramos el top global (top_topic_label).
  const isRetail = channel === "physical_store";
  const retailTopLabel =
    data?.retail_highlight?.topic_label ??
    topicLabelEs(data?.retail_highlight?.main_topic);
  const globalTopLabel =
    data?.top_topic_label ??
    topicLabelEs(data?.top_main_topic ?? data?.top_topic) ??
    "—";
  const topLabel = isRetail && retailTopLabel ? retailTopLabel : globalTopLabel;

  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
      <Kpi label="Reseñas analizadas" value={formatNumber(data?.n_feedback ?? 0)} />
      <Kpi label="Rating medio" value={formatRating(data?.avg_rating)} />
      <Kpi
        label="Reseñas negativas"
        value={formatPercent(data?.pct_negative, 0, true)}
      />
      <Kpi
        label={isRetail ? "Top fricción en tienda" : "Top fricción"}
        value={touchpointLabelEs(topLabel)}
        small
      />
    </div>
  );
}

function Kpi({
  label,
  value,
  small,
}: {
  label: string;
  value: string;
  small?: boolean;
}) {
  return (
    <div className="card-surface px-4 py-4">
      <p className="eyebrow">{label}</p>
      <p
        className={
          small
            ? "mt-2 text-base font-semibold text-[var(--foreground)]"
            : "mt-2 text-2xl font-semibold tracking-tight text-[var(--foreground)]"
        }
      >
        {value}
      </p>
    </div>
  );
}
