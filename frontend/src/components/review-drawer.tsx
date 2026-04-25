"use client";

import { Sparkles, X } from "lucide-react";
import { useState } from "react";
import { classifyOneLive } from "@/lib/api";
import {
  formatDateEs,
  formatRating,
  severityLabelEs,
  sentimentLabelEs,
  sourceLabelEs,
  stageLabelEs,
  touchpointLabelEs,
} from "@/lib/format";
import type { ClassifyOneResponse, FeedbackRow } from "@/lib/types";
import { Badge, severityTone, sentimentTone } from "@/components/ui/badge";

/**
 * Drawer lateral con el detalle completo de una reseña + "Generar
 * respuesta pública con IA" (§6.5).
 */
export function ReviewDrawer({
  review,
  onClose,
}: {
  review: FeedbackRow | null;
  onClose: () => void;
}) {
  const [reply, setReply] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [classification, setClassification] =
    useState<ClassifyOneResponse | null>(null);

  if (!review) return null;

  const generate = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await classifyOneLive({
        text: review.review_text,
        brand: review.brand,
        source: review.source,
        location_name: review.location_name ?? undefined,
        city: review.city ?? undefined,
        province: review.province ?? undefined,
        rating: review.rating ?? undefined,
        review_date: review.review_date ?? undefined,
      });
      setClassification(res);
      setReply(res.public_reply ?? null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <div
        className="fixed inset-0 z-40 bg-black/5"
        onClick={onClose}
        aria-hidden
      />
      <aside
        className="scroll-clean fixed inset-y-0 right-0 z-50 flex w-[min(560px,94vw)] flex-col overflow-y-auto border-l border-[var(--border)] bg-[var(--card)] shadow-[0_0_24px_rgba(0,0,0,0.08)]"
        role="dialog"
        aria-label="Detalle de reseña"
      >
        <header className="flex items-start justify-between gap-3 border-b border-[var(--border)] px-5 py-4">
          <div className="flex flex-col gap-1">
            <p className="eyebrow">Reseña</p>
            <p className="text-sm text-[var(--foreground)]">
              {sourceLabelEs(review.source)} · {review.location_name ?? review.city ?? "—"}{" "}
              · {formatDateEs(review.review_date)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full p-1 text-[var(--muted-foreground)] hover:bg-[var(--muted)]"
            aria-label="Cerrar"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        <div className="flex flex-col gap-5 px-5 py-5">
          <section className="flex flex-wrap items-center gap-2">
            <Badge>{review.brand}</Badge>
            {review.rating != null ? (
              <Badge>{formatRating(review.rating)}</Badge>
            ) : null}
            {review.severity ? (
              <Badge tone={severityTone(review.severity)}>
                Severidad {severityLabelEs(review.severity).toLowerCase()}
              </Badge>
            ) : null}
            {review.sentiment ? (
              <Badge tone={sentimentTone(review.sentiment)}>
                {sentimentLabelEs(review.sentiment)}
              </Badge>
            ) : null}
          </section>

          <section>
            <p className="eyebrow mb-1">Texto</p>
            <p className="whitespace-pre-wrap rounded-lg bg-[var(--muted)] px-3 py-2 text-sm text-[var(--foreground)]">
              {review.review_text}
            </p>
          </section>

          {review.owner_response_text ? (
            <section>
              <p className="eyebrow mb-1">Respuesta del propietario</p>
              <p className="whitespace-pre-wrap rounded-lg border border-[var(--border)] px-3 py-2 text-sm text-[var(--muted-foreground)]">
                {review.owner_response_text}
              </p>
            </section>
          ) : null}

          <section className="grid grid-cols-2 gap-3 text-xs">
            <Detail label="Servicio" value={review.service_type ?? "—"} />
            <Detail label="Área" value={review.issue_area ?? "—"} />
            <Detail label="Tema" value={review.main_topic ?? "—"} />
            <Detail
              label="Momento"
              value={stageLabelEs(review.customer_stage)}
            />
            <Detail
              label="Touchpoint"
              value={touchpointLabelEs(review.touchpoint)}
            />
            <Detail
              label="Acción sugerida"
              value={review.action_recommended ?? "—"}
            />
          </section>

          <section className="flex flex-col gap-2">
            <button
              type="button"
              onClick={generate}
              disabled={busy}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white transition hover:bg-[var(--accent-strong)] disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {busy ? "Generando…" : "Generar respuesta pública con IA"}
            </button>
            {error ? (
              <p className="text-xs text-[var(--severity-critical)]">{error}</p>
            ) : null}
            {reply ? (
              <div className="rounded-lg border border-[var(--border)] bg-[var(--muted)] px-3 py-2 text-sm">
                <p className="eyebrow mb-1">Respuesta generada</p>
                <p className="whitespace-pre-wrap text-[var(--foreground)]">
                  {reply}
                </p>
              </div>
            ) : null}
            {classification ? (
              <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2 text-xs text-[var(--muted-foreground)]">
                <p className="font-medium text-[var(--foreground)]">
                  Clasificación en vivo
                </p>
                <p className="mt-1">
                  {classification.main_topic} · severidad{" "}
                  {severityLabelEs(classification.severity).toLowerCase()} ·
                  confianza {classification.confidence_score?.toFixed(2) ?? "—"}
                </p>
                {classification.model ? (
                  <p className="mt-0.5 font-mono opacity-70">
                    {classification.model}
                    {classification.latency_ms
                      ? ` · ${classification.latency_ms} ms`
                      : ""}
                  </p>
                ) : null}
              </div>
            ) : null}
          </section>
        </div>
      </aside>
    </>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[0.65rem] uppercase tracking-wider text-[var(--muted-foreground)]">
        {label}
      </p>
      <p className="mt-0.5 font-medium text-[var(--foreground)]">{value}</p>
    </div>
  );
}
