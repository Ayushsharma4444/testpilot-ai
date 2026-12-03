interface MetricCardProps {
  title: string;
  value: string | number;
  description: string;
  accent?: "default" | "success" | "warning" | "danger";
}

const accents = {
  default: "border-slate-200",
  success: "border-emerald-200",
  warning: "border-amber-200",
  danger: "border-rose-200",
};

export function MetricCard({
  title,
  value,
  description,
  accent = "default",
}: MetricCardProps) {

  return (
    <div
      className={`rounded-xl border bg-white p-5 shadow-sm ${accents[accent]}`}
    >
      <p className="text-sm font-medium text-slate-500">
        {title}
      </p>

      <p className="mt-3 text-3xl font-bold tracking-tight text-slate-900">
        {value}
      </p>

      <p className="mt-2 text-xs text-slate-400">
        {description}
      </p>
    </div>
  );
}