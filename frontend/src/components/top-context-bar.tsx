"use client";

import { useEffect, useMemo, useState } from "react";
import { getOverview } from "@/lib/api";
import { BRAND_OPTIONS } from "@/lib/fallback-data";
import { useAppStore } from "@/lib/store";
import { formatNumber } from "@/lib/format";
import { Skeleton } from "@/components/ui/states";
import type { OverviewResponse } from "@/lib/types";

/**
 * Línea fina arriba del Overview: "Analizando 22.390 reseñas ·
 * abr 2025 – abr 2026 · piloto Granada · 3 fuentes activas".
 */
export function TopContextBar() {
  const { brand, channel, retailFamily, days } = useAppStore();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getOverview(brand, days, {
      channel,
      retail_family: retailFamily,
    })
      .then((d) => {
        if (!cancelled) setOverview(d);
      })
      .catch(() => {
        if (!cancelled) setOverview(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [brand, channel, retailFamily, days]);

  const brandLabel = useMemo(
    () => BRAND_OPTIONS.find((b) => b.value === brand)?.label ?? "Todas las marcas",
    [brand],
  );

  const scopeLabel = useMemo(() => {
    if (channel === "physical_store") {
      return retailFamily === "all" ? "Tiendas físicas" : retailFamily;
    }
    if (channel === "online") return `Online · ${brandLabel}`;
    return brandLabel;
  }, [brandLabel, channel, retailFamily]);

  const windowLabel = useMemo(() => {
    if (overview?.window_label) return overview.window_label;
    if (days >= 365) return "últimos 12 meses";
    if (days >= 90) return "últimos 90 días";
    if (days >= 30) return "últimos 30 días";
    return `últimos ${days} días`;
  }, [days, overview?.window_label]);

  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[var(--muted-foreground)]">
      {loading ? (
        <Skeleton className="h-3.5 w-80" />
      ) : (
        <>
          <span>
            Analizando{" "}
            <strong className="text-[var(--foreground)]">
              {formatNumber(overview?.n_feedback ?? 0)}
            </strong>{" "}
            reseñas
          </span>
          <Separator />
          <span>{scopeLabel}</span>
          <Separator />
          <span>{windowLabel}</span>
          <Separator />
          <span>piloto {overview?.territory ?? "Granada"}</span>
          <Separator />
          <span>{overview?.sources_active ?? 3} fuentes activas</span>
        </>
      )}
    </div>
  );
}

function Separator() {
  return <span aria-hidden>·</span>;
}
