"use client";

import { ChevronDown, ChevronUp, Info, Quote } from "lucide-react";
import { useEffect, useState } from "react";
import { getCluster, getClusterFeedback } from "@/lib/api";
import {
  formatDateEs,
  formatNumber,
  severityLabelEs,
  stageLabelEs,
  touchpointLabelEs,
} from "@/lib/format";
import type {
  ClusterDetail,
  FeedbackRow,
  InsightCluster,
  RecommendedAction,
} from "@/lib/types";
import { Badge, severityTone } from "@/components/ui/badge";
import { ActionCard } from "@/components/action-card";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Skeleton } from "@/components/ui/states";

/**
 * Tarjeta grande de un insight prioritario (§6.4).
 * Se hidrata pidiendo detalle + 3 verbatim al backend.
 */
export function InsightCard({
  cluster,
  rank,
}: {
  cluster: InsightCluster;
  rank: number;
}) {
  const [detail, setDetail] = useState<ClusterDetail | null>(null);
  const [evidence, setEvidence] = useState<FeedbackRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const PREVIEW_COUNT = 2;

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    Promise.all([
      getCluster(cluster.cluster_id).catch(() => null),
      getClusterFeedback(cluster.cluster_id, 3).catch(() => [] as FeedbackRow[]),
    ]).then(([d, ev]) => {
      if (cancelled) return;
      setDetail(d);
      setEvidence(ev);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [cluster.cluster_id]);

  const severity = cluster.severity ?? detail?.cluster?.severity;
  const actions: RecommendedAction[] = detail?.actions ?? [];
  const impact = cluster.impact_score?.toFixed(1) ?? "—";

  return (
    <article
      id={`cluster-${cluster.cluster_id}`}
      className="card-surface flex scroll-mt-24 flex-col gap-5 px-5 py-6"
    >
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-2">
          <p className="eyebrow">Prioridad #{rank}</p>
          <h2 className="text-xl font-semibold leading-snug tracking-tight text-[var(--foreground)] md:text-[1.35rem]">
            {cluster.cluster_label}
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <Badge>{cluster.brand}</Badge>
            {cluster.touchpoint ? (
              <Badge>{touchpointLabelEs(cluster.touchpoint)}</Badge>
            ) : null}
            {cluster.customer_stage ? (
              <Badge>{stageLabelEs(cluster.customer_stage)}</Badge>
            ) : null}
            <Badge tone={severityTone(severity)}>
              Severidad {severityLabelEs(severity).toLowerCase()}
            </Badge>
            <TooltipProvider delayDuration={150}>
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    type="button"
                    className="inline-flex items-center gap-1 rounded-full border border-[rgba(217,119,87,0.28)] bg-[var(--accent-soft)] px-2 py-0.5 text-[0.72rem] font-medium text-[var(--accent-strong)]"
                  >
                    Impacto {impact}
                    <Info className="h-3 w-3" />
                  </button>
                </TooltipTrigger>
                <TooltipContent>
                  <p className="font-medium">Cómo se calcula</p>
                  <p className="mt-1 text-[var(--muted-foreground)]">
                    impact = log(volumen+1) × severidad media (1–4) × delta
                    negativo de rating vs media global.
                  </p>
                </TooltipContent>
              </Tooltip>
            </TooltipProvider>
          </div>
        </div>
        <Badge tone="accent" className="self-start">
          {formatNumber(cluster.review_count)} reseñas
        </Badge>
      </header>

      <section>
        <div className="mb-2 flex items-center justify-between">
          <p className="eyebrow">Lo que dicen tus clientes</p>
          {!loading && evidence.length > PREVIEW_COUNT ? (
            <button
              type="button"
              onClick={() => setEvidenceOpen((o) => !o)}
              className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-strong)] hover:underline"
              aria-expanded={evidenceOpen}
            >
              {evidenceOpen
                ? "Ocultar"
                : `Ver ${evidence.length - PREVIEW_COUNT} más`}
              {evidenceOpen ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
          ) : null}
        </div>
        {loading ? (
          <div className="grid gap-2">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        ) : evidence.length === 0 ? (
          <p className="text-sm text-[var(--muted-foreground)]">
            Sin reseñas de evidencia todavía para este cluster.
          </p>
        ) : (
          <ul className="grid gap-2">
            {(evidenceOpen ? evidence : evidence.slice(0, PREVIEW_COUNT)).map((e) => (
              <li
                key={e.feedback_id}
                className="flex items-start gap-2 rounded-lg border border-[var(--border)] bg-[var(--muted)] px-3 py-2 text-sm text-[var(--foreground)]"
              >
                <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                <div className="flex-1">
                  <p className="italic">“{e.review_text}”</p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    {e.reviewer_name ?? "Cliente verificado"} ·{" "}
                    {e.location_name ?? e.city ?? "—"} ·{" "}
                    {formatDateEs(e.review_date ?? null)}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <p className="eyebrow mb-2">Acciones generadas por IA (FAQ · Copy · Respuesta pública · CX)</p>
        {loading ? (
          <div className="grid gap-3 md:grid-cols-2">
            {[0, 1].map((i) => (
              <Skeleton key={i} className="h-40 w-full" />
            ))}
          </div>
        ) : actions.length === 0 ? (
          <p className="text-sm text-[var(--muted-foreground)]">
            Aún no hay acciones generadas para este cluster.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {actions.map((a) => (
              <ActionCard key={a.action_id} action={a} />
            ))}
          </div>
        )}
      </section>
    </article>
  );
}
