import type { Finding } from "@/features/dashboard/types";

import { Badge } from "@/components/ui/badge";

interface FindingsTableProps {
  findings: Finding[];
}

export function FindingsTable({
  findings,
}: FindingsTableProps) {

  if (!findings.length) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-slate-500">
        No AI findings found.
      </div>
    );
  }

  return (
    <div className="space-y-3">

      {findings.map((finding) => (

        <article
          key={finding.id}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >

          <div className="flex flex-wrap items-start justify-between gap-3">

            <div>

              <h3 className="font-semibold text-slate-900">
                {finding.title}
              </h3>

              <p className="mt-2 text-sm leading-6 text-slate-600">
                {finding.description}
              </p>

              <p className="mt-2 text-xs text-slate-400">
                Frame: {finding.frame_name || finding.frame_id || "-"}
              </p>

            </div>

            <div className="flex flex-wrap gap-2">

              <Badge value={finding.severity} />

              <Badge value={finding.classification_status} />

            </div>

          </div>

          <div className="mt-5 grid gap-4 border-t border-slate-100 pt-4 md:grid-cols-3">

            <div>
              <p className="text-xs text-slate-400">Expected</p>
              <p className="mt-1 text-sm">
                {finding.expected || "-"}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-400">Actual</p>
              <p className="mt-1 text-sm">
                {finding.actual || "-"}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-400">Confidence</p>
              <p className="mt-1 text-sm font-semibold">
                {(finding.confidence * 100).toFixed(0)}%
              </p>
            </div>

          </div>

          {finding.recommendation && (
            <div className="mt-4 rounded-lg bg-indigo-50 p-4">
              <p className="text-xs font-semibold text-indigo-700">
                Recommended Action
              </p>

              <p className="mt-1 text-sm text-indigo-900">
                {finding.recommendation}
              </p>
            </div>
          )}

        </article>

      ))}

    </div>
  );
}