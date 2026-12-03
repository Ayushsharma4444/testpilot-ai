import { cn } from "@/lib/utils";

interface BadgeProps {
  value?: string | null;
  className?: string;
}

const badgeStyles: Record<string, string> = {
  completed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  passed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  match: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  confirmed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",

  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  critical: "bg-rose-50 text-rose-700 ring-rose-600/20",
  high: "bg-rose-50 text-rose-700 ring-rose-600/20",
  confirmed_bug: "bg-rose-50 text-rose-700 ring-rose-600/20",

  medium: "bg-amber-50 text-amber-700 ring-amber-600/20",
  warning: "bg-amber-50 text-amber-700 ring-amber-600/20",
  running: "bg-blue-50 text-blue-700 ring-blue-600/20",
  queued: "bg-blue-50 text-blue-700 ring-blue-600/20",
  pending: "bg-blue-50 text-blue-700 ring-blue-600/20",

  low: "bg-blue-50 text-blue-700 ring-blue-600/20",
  info: "bg-slate-100 text-slate-600 ring-slate-500/20",

  page_mismatch: "bg-rose-50 text-rose-700 ring-rose-600/20",
  observation: "bg-blue-50 text-blue-700 ring-blue-600/20",
  needs_review: "bg-amber-50 text-amber-700 ring-amber-600/20",
  completed_with_errors: "bg-amber-50 text-amber-700 ring-amber-600/20",
  blocked: "bg-slate-100 text-slate-600 ring-slate-500/20",
  rejected: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

export function Badge({
  value,
  className,
}: BadgeProps) {

  const normalized = value?.toLowerCase() || "unknown";

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset",
        badgeStyles[normalized] ||
          "bg-slate-100 text-slate-600 ring-slate-500/20",
        className
      )}
    >
      {value || "Unknown"}
    </span>
  );
}