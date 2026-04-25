"use client";

import { AlertCircle, Inbox, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("skeleton", className)} aria-hidden />;
}

export function ErrorCard({
  title = "No se pudieron cargar los datos",
  message,
  onRetry,
  className,
}: {
  title?: string;
  message?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "card-muted flex items-start gap-3 px-4 py-3 text-sm",
        className,
      )}
      role="alert"
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--severity-critical)]" />
      <div className="flex-1">
        <p className="font-medium text-[var(--foreground)]">{title}</p>
        {message ? (
          <p className="mt-1 text-[var(--muted-foreground)]">{message}</p>
        ) : null}
      </div>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border)] bg-[var(--card)] px-2.5 py-1 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--muted)]"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Reintentar
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  title,
  message,
  icon,
  action,
  className,
}: {
  title: string;
  message?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "card-surface flex flex-col items-center justify-center gap-3 px-6 py-10 text-center",
        className,
      )}
    >
      <div className="rounded-full bg-[var(--muted)] p-3 text-[var(--muted-foreground)]">
        {icon ?? <Inbox className="h-5 w-5" />}
      </div>
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-[var(--foreground)]">{title}</p>
        {message ? (
          <p className="text-sm text-[var(--muted-foreground)]">{message}</p>
        ) : null}
      </div>
      {action}
    </div>
  );
}
