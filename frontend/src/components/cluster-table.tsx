"use client";

import Link from "next/link";
import { formatNumber, severityLabelEs, topicLabelEs } from "@/lib/format";
import { Badge, severityTone } from "@/components/ui/badge";
import type { InsightCluster } from "@/lib/types";

/**
 * Tabla compacta con el resto de insights (clusters 4-N) del §6.4.
 */
export function ClusterTable({ clusters }: { clusters: InsightCluster[] }) {
  if (clusters.length === 0) {
    return (
      <div className="card-muted px-4 py-5 text-sm text-[var(--muted-foreground)]">
        No hay más clusters para el filtro actual.
      </div>
    );
  }
  return (
    <div className="card-surface overflow-hidden">
      <div className="overflow-x-auto">
        <table className="table-dense w-full text-sm">
          <thead className="bg-[var(--muted)] text-left text-[0.72rem] uppercase tracking-wider text-[var(--muted-foreground)]">
            <tr>
              <th className="w-16">#</th>
              <th>Insight</th>
              <th>Volumen</th>
              <th>Severidad</th>
              <th>Impacto</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {clusters.map((c, i) => (
              <tr
                key={c.cluster_id}
                className="border-t border-[var(--border)] hover:bg-[var(--muted)]"
              >
                <td className="text-[var(--muted-foreground)]">
                  {c.priority_rank ?? i + 1}
                </td>
                <td className="max-w-[520px]">
                  <span className="block font-medium text-[var(--foreground)]">
                    {c.cluster_label}
                  </span>
                  <span className="block text-xs text-[var(--muted-foreground)]">
                    {c.brand} · {topicLabelEs(c.main_topic)}
                  </span>
                </td>
                <td>{formatNumber(c.review_count)}</td>
                <td>
                  <Badge tone={severityTone(c.severity)}>
                    {severityLabelEs(c.severity)}
                  </Badge>
                </td>
                <td className="font-medium">
                  {c.impact_score?.toFixed(1) ?? "—"}
                </td>
                <td className="text-right">
                  <Link
                    href={`/insights#cluster-${c.cluster_id}`}
                    className="text-xs font-medium text-[var(--accent-strong)] hover:underline"
                  >
                    Ver detalle →
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
