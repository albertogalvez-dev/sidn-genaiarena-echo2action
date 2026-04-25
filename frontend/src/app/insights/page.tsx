"use client";

import { useEffect, useState } from "react";
import { getClusters } from "@/lib/api";
import { ClusterTable } from "@/components/cluster-table";
import { InsightCard } from "@/components/insight-card";
import { SectionHeading } from "@/components/section-heading";
import { TopContextBar } from "@/components/top-context-bar";
import { Skeleton, ErrorCard, EmptyState } from "@/components/ui/states";
import { useAppStore } from "@/lib/store";
import type { InsightCluster } from "@/lib/types";

/**
 * Pantalla 2 — Insights + Actions (§6.4).
 * Top-3 insights priorizados como tarjetas grandes y tabla compacta
 * con el resto. Las acciones generadas por la IA van al lado de cada
 * insight, en layout de 2 columnas.
 */
export default function InsightsPage() {
  const { brand, channel } = useAppStore();
  const [clusters, setClusters] = useState<InsightCluster[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    getClusters(brand, 40)
      .then((cs) => setClusters(cs))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [brand]);

  // En modo "Tiendas físicas" el pitch se centra en la red retail:
  // mostramos solo los clusters cuyo touchpoint sea physical_store.
  const scoped =
    channel === "physical_store"
      ? clusters.filter((c) => c.touchpoint === "physical_store")
      : clusters;

  const top = scoped.slice(0, 3);
  const rest = scoped.slice(3);

  const isRetail = channel === "physical_store";

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-6">
      <TopContextBar />
      <SectionHeading
        eyebrow={isRetail ? "Fricciones en tienda" : "Insights priorizados"}
        title={
          isRetail
            ? "Las 3 fricciones de la red retail que hay que resolver primero"
            : "Las 3 fricciones que hay que resolver primero"
        }
        copy={
          isRetail
            ? "Patrones detectados en reseñas de tiendas físicas, con evidencia verbatim y acciones generadas por IA listas para retail y CX."
            : "Cada tarjeta lleva la evidencia verbatim y las acciones generadas por IA, listas para marketing, CX o retail."
        }
      />

      {loading ? (
        <div className="flex flex-col gap-5">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-96 w-full" />
          ))}
        </div>
      ) : error ? (
        <ErrorCard message={error} onRetry={load} />
      ) : top.length === 0 ? (
        <EmptyState
          title="Aún no hay insights"
          message="Ejecuta el pipeline de clustering para generar los primeros patrones."
        />
      ) : (
        <div className="flex flex-col gap-5">
          {top.map((c, i) => (
            <InsightCard key={c.cluster_id} cluster={c} rank={i + 1} />
          ))}
        </div>
      )}

      {rest.length > 0 ? (
        <section className="flex flex-col gap-3 pt-2">
          <SectionHeading
            eyebrow="Resto de insights"
            title="Siguiente cola por impacto"
            copy="Clusters priorizados por impact_score. Haz clic en cualquiera para ir a su detalle."
          />
          <ClusterTable clusters={rest} />
        </section>
      ) : null}
    </div>
  );
}
