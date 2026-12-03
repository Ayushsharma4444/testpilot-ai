import type { Finding } from "../types";

import { Badge } from "@/components/ui/badge";

interface FindingsTableProps {
  findings: Finding[];
  loading?: boolean;
}

export function FindingsTable({
  findings,
  loading = false,
}: FindingsTableProps) {

  if (loading) {
    return (
      <div className="rounded-xl border bg-white p-8 text-center text-sm text-slate-500">
        Loading findings...
      </div>
    );
  }

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">

      <div className="border-b border-slate-200 p-5">

        <h3 className="font-bold">
          AI Findings
        </h3>

        <p className="mt-1 text-xs text-slate-500">
          Visual and content differences detected by AI.
        </p>

      </div>

      {findings.length === 0 ? (

        <div className="p-8 text-center text-sm text-slate-500">
          No findings available for this execution.
        </div>

      ) : (

        <div className="overflow-x-auto">

          <table className="w-full min-w-[850px] text-left text-sm">

            <thead className="bg-slate-50 text-xs uppercase text-slate-500">

              <tr>
                <th className="px-5 py-4">Finding</th>
                <th className="px-5 py-4">Category</th>
                <th className="px-5 py-4">Severity</th>
                <th className="px-5 py-4">Confidence</th>
                <th className="px-5 py-4">Classification</th>
              </tr>

            </thead>

            <tbody>

              {findings.map((finding) => (

                <tr
                  key={finding.id}
                  className="border-t border-slate-100"
                >

                  <td className="px-5 py-4">

                    <p className="font-semibold text-slate-900">
                      {finding.title}
                    </p>

                    <p className="mt-1 max-w-sm text-xs text-slate-500">
                      {finding.description || "-"}
                    </p>

                  </td>

                  <td className="px-5 py-4 capitalize">
                    {finding.category}
                  </td>

                  <td className="px-5 py-4">
                    <Badge value={finding.severity} />
                  </td>

                  <td className="px-5 py-4">
                    {(finding.confidence * 100).toFixed(0)}%
                  </td>

                  <td className="px-5 py-4">
                    <Badge value={finding.classification_status} />
                  </td>

                </tr>

              ))}

            </tbody>

          </table>

        </div>

      )}

    </section>
  );
}