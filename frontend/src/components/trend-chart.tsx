"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getTrend } from "@/lib/api";
import { useAppStore } from "@/lib/store";
import { SENTIMENT_COLOR } from "@/lib/fallback-data";
import { ErrorCard, Skeleton } from "@/components/ui/states";
import { formatDateEs } from "@/lib/format";
import type { TrendPoint } from "@/lib/types";

/**
 * Serie temporal del Overview (§6.3 paso 5).
 * BarChart apilado con ratio positivas/neutras/negativas por semana.
 */
export function TrendChart() {
  const { brand, channel, retailFamily, days } = useAppStore();
  const [data, setData] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getTrend(brand, days, {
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

  const points = useMemo(
    () =>
      (data || []).map((p) => ({
        ...p,
        label: p.label ?? formatDateEs(p.week, "d MMM"),
      })),
    [data],
  );

  if (loading) {
    return <Skeleton className="h-[200px] w-full" />;
  }
  if (error) {
    return (
      <ErrorCard
        onRetry={() => {
          setLoading(true);
          setError(null);
          getTrend(brand, days, {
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
  if (points.length === 0) {
    return (
      <div className="card-muted px-4 py-6 text-sm text-[var(--muted-foreground)]">
        Sin serie temporal para el filtro actual.
      </div>
    );
  }

  return (
    <div className="h-[200px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid
            strokeDasharray="3 6"
            stroke="var(--border)"
            vertical={false}
          />
          <XAxis
            dataKey="label"
            stroke="var(--muted-foreground)"
            fontSize={11}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            stroke="var(--muted-foreground)"
            fontSize={11}
            tickLine={false}
            axisLine={false}
            width={28}
          />
          <Tooltip
            cursor={{ fill: "var(--muted)" }}
            contentStyle={{
              background: "var(--card)",
              border: "1px solid var(--border)",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--foreground)", fontWeight: 500 }}
          />
          <Legend
            wrapperStyle={{ fontSize: 12, color: "var(--muted-foreground)" }}
            iconType="square"
          />
          <Bar
            dataKey="positive"
            name="Positivas"
            stackId="a"
            fill={SENTIMENT_COLOR.positive}
            radius={[0, 0, 0, 0]}
          />
          <Bar
            dataKey="neutral"
            name="Neutras"
            stackId="a"
            fill={SENTIMENT_COLOR.neutral}
          />
          <Bar
            dataKey="negative"
            name="Negativas"
            stackId="a"
            fill={SENTIMENT_COLOR.negative}
            radius={[4, 4, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
