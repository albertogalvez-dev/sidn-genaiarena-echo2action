import { cn } from "@/lib/utils";

type BadgeTone =
  | "critical"
  | "warning"
  | "success"
  | "info"
  | "neutral"
  | "accent";

const toneMap: Record<BadgeTone, string> = {
  critical:
    "border-[rgba(217,83,79,0.28)] bg-[rgba(217,83,79,0.1)] text-[#9f2a28]",
  warning:
    "border-[rgba(232,181,71,0.32)] bg-[rgba(232,181,71,0.14)] text-[#8c6714]",
  success:
    "border-[rgba(76,181,129,0.28)] bg-[rgba(76,181,129,0.1)] text-[#2a6d4f]",
  info: "border-[rgba(59,130,246,0.24)] bg-[rgba(59,130,246,0.1)] text-[#274c9b]",
  neutral:
    "border-[var(--border)] bg-[var(--muted)] text-[var(--muted-foreground)]",
  accent:
    "border-[rgba(217,119,87,0.28)] bg-[var(--accent-soft)] text-[var(--accent-strong)]",
};

type BadgeProps = {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
};

export function Badge({ children, tone = "neutral", className }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-[0.72rem] font-medium",
        toneMap[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function severityTone(severity?: string | null): BadgeTone {
  switch (severity) {
    case "critical":
      return "critical";
    case "high":
      return "warning";
    case "medium":
      return "info";
    case "low":
      return "success";
    default:
      return "neutral";
  }
}

export function sentimentTone(sentiment?: string | null): BadgeTone {
  switch (sentiment) {
    case "positive":
      return "success";
    case "negative":
      return "critical";
    case "mixed":
      return "warning";
    case "neutral":
    default:
      return "neutral";
  }
}
