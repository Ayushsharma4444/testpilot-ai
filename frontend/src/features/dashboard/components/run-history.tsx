import type { TestRun } from "../types";

import { Badge } from "@/components/ui/badge";

interface RunHistoryProps {
  runs: TestRun[];
  selectedRunId: string;
  onSelect: (runId: string) => void;
}

export function RunHistory({
  runs,
  selectedRunId,
  onSelect,
}: RunHistoryProps) {

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

      <div className="mb-5 flex items-center justify-between">

        <div>
          <h3 className="font-bold text-slate-900">
            Test Execution History
          </h3>

          <p className="mt-1 text-xs text-slate-500">
            Select an execution to view QA results.
          </p>
        </div>

        <span className="text-sm text-slate-500">
          {runs.length} executions
        </span>

      </div>

      {runs.length === 0 ? (

        <p className="py-6 text-center text-sm text-slate-500">
          No executions available.
        </p>

      ) : (

        <div className="space-y-2">

          {runs.map((run) => (

            <button
              key={run.id}
              type="button"
              onClick={() => onSelect(run.id)}
              className={`w-full rounded-lg border p-4 text-left transition ${
                selectedRunId === run.id
                  ? "border-indigo-300 bg-indigo-50"
                  : "border-slate-200 hover:bg-slate-50"
              }`}
            >

              <div className="flex flex-wrap items-center justify-between gap-3">

                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    Run #{run.id.slice(0, 8)}
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {new Date(run.created_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">

                  <Badge value={run.status} />

                  <Badge value={run.visual_verdict} />

                  <Badge value={run.functional_status} />

                </div>

              </div>

            </button>

          ))}

        </div>

      )}

    </section>
  );
}