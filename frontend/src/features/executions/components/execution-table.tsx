import type { TestRun } from "@/features/dashboard/types";

import { Badge } from "@/components/ui/badge";

interface ExecutionTableProps {
  runs: TestRun[];
}

export function ExecutionTable({
  runs,
}: ExecutionTableProps) {

  return (

    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">

      <table className="w-full min-w-[850px] text-left text-sm">

        <thead className="bg-slate-50 text-xs uppercase text-slate-500">
          <tr>
            <th className="px-5 py-4">Execution</th>
            <th className="px-5 py-4">Visual QA</th>
            <th className="px-5 py-4">Functional QA</th>
            <th className="px-5 py-4">Pixel Difference</th>
            <th className="px-5 py-4">SSIM</th>
            <th className="px-5 py-4">Created</th>
          </tr>
        </thead>

        <tbody>

          {runs.map((run) => (

            <tr
              key={run.id}
              className="border-t border-slate-100"
            >

              <td className="px-5 py-4 font-semibold">
                #{run.id.slice(0, 8)}
              </td>

              <td className="px-5 py-4">
                <Badge value={run.visual_verdict} />
              </td>

              <td className="px-5 py-4">
                <Badge value={run.functional_status} />
              </td>

              <td className="px-5 py-4">
                {run.pixel_difference != null
                  ? `${run.pixel_difference.toFixed(2)}%`
                  : "-"}
              </td>

              <td className="px-5 py-4">
                {run.ssim != null
                  ? run.ssim.toFixed(4)
                  : "-"}
              </td>

              <td className="px-5 py-4 text-slate-500">
                {new Date(run.created_at).toLocaleString()}
              </td>

            </tr>

          ))}

        </tbody>

      </table>

    </div>
  );
}