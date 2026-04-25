"use client";

import { Check, Clock, X } from "lucide-react";
import { useState } from "react";
import { patchActionStatus } from "@/lib/api";
import { actionTypeLabelEs } from "@/lib/format";
import type { RecommendedAction } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

/**
 * Una acción recomendada generada por la IA (§6.4).
 */
export function ActionCard({ action }: { action: RecommendedAction }) {
  const [status, setStatus] = useState(action.status);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const change = async (newStatus: string) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await patchActionStatus(action.action_id, newStatus);
      setStatus(updated.status);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const approved = status === "approved" || status === "accepted";
  const dismissed = status === "dismissed" || status === "rejected";
  const inReview = status === "in_review" || status === "in_progress";

  return (
    <article className="card-surface flex flex-col gap-3 px-4 py-4">
      <header className="flex flex-wrap items-center gap-2">
        <Badge tone="accent">{actionTypeLabelEs(action.action_type)}</Badge>
        {action.business_area_owner || action.owner_team ? (
          <Badge>
            {action.business_area_owner || action.owner_team}
          </Badge>
        ) : null}
        {approved ? <Badge tone="success">Aprobada</Badge> : null}
        {inReview ? <Badge tone="info">En revisión</Badge> : null}
        {dismissed ? <Badge tone="critical">Descartada</Badge> : null}
      </header>
      <h3 className="text-sm font-semibold text-[var(--foreground)]">
        {action.title}
      </h3>
      {action.generated_content ? (
        <p className="whitespace-pre-wrap text-sm text-[var(--foreground)]">
          {action.generated_content}
        </p>
      ) : action.description ? (
        <p className="text-sm text-[var(--muted-foreground)]">
          {action.description}
        </p>
      ) : null}
      {action.why_now ? (
        <p className="text-xs text-[var(--muted-foreground)]">
          <span className="font-medium">Why now:</span> {action.why_now}
        </p>
      ) : null}
      {action.expected_impact ? (
        <p className="text-xs text-[var(--muted-foreground)]">
          <span className="font-medium">Impacto esperado:</span>{" "}
          {action.expected_impact}
        </p>
      ) : null}

      {error ? (
        <p className="text-xs text-[var(--severity-critical)]">{error}</p>
      ) : null}

      <footer className="flex flex-wrap gap-2 pt-1">
        <StatusButton
          active={approved}
          disabled={busy}
          onClick={() => change("approved")}
          icon={<Check className="h-3.5 w-3.5" />}
          label="Aprobar"
          tone="success"
        />
        <StatusButton
          active={inReview}
          disabled={busy}
          onClick={() => change("in_review")}
          icon={<Clock className="h-3.5 w-3.5" />}
          label="En revisión"
          tone="info"
        />
        <StatusButton
          active={dismissed}
          disabled={busy}
          onClick={() => change("dismissed")}
          icon={<X className="h-3.5 w-3.5" />}
          label="Descartar"
          tone="critical"
        />
      </footer>
    </article>
  );
}

function StatusButton({
  active,
  disabled,
  onClick,
  icon,
  label,
  tone,
}: {
  active: boolean;
  disabled: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
  tone: "success" | "info" | "critical";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-medium transition disabled:opacity-50",
        active
          ? tone === "success"
            ? "border-[rgba(76,181,129,0.4)] bg-[rgba(76,181,129,0.12)] text-[#2a6d4f]"
            : tone === "info"
              ? "border-[rgba(59,130,246,0.3)] bg-[rgba(59,130,246,0.1)] text-[#274c9b]"
              : "border-[rgba(217,83,79,0.3)] bg-[rgba(217,83,79,0.1)] text-[#9f2a28]"
          : "border-[var(--border)] bg-[var(--card)] text-[var(--muted-foreground)] hover:bg-[var(--muted)] hover:text-[var(--foreground)]",
      )}
    >
      {icon}
      {label}
    </button>
  );
}
