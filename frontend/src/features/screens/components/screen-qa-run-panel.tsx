"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  startScreenQARun,
  getScreenQARuns,
  type ScreenQARunResponse,
  type ScreenQARunHistoryItem,
} from "@/lib/api/screen-qa";

interface Props {
  screenId: string;
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    completed: "bg-green-100 text-green-700",
    completed_with_errors: "bg-amber-100 text-amber-700",
    success: "bg-green-100 text-green-700",
    passed: "bg-green-100 text-green-700",
    match: "bg-green-100 text-green-700",
    failed: "bg-red-100 text-red-700",
    mismatch: "bg-red-100 text-red-700",
    needs_review: "bg-amber-100 text-amber-700",
    running: "bg-blue-100 text-blue-700",
    blocked: "bg-gray-100 text-gray-600",
    pending: "bg-gray-100 text-gray-600",
    skipped: "bg-gray-100 text-gray-600",
  };

  return (
    <span
      className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
        styles[status] ?? "bg-gray-100 text-gray-600"
      }`}
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}

function Metric({
  label,
  value,
}: {
  label: string;
  value: number | string;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-4">
      <p className="text-xs text-gray-500">{label}</p>

      <p className="mt-2 text-2xl font-semibold text-gray-900">
        {value}
      </p>
    </div>
  );
}

function ExecutionHistory({
  runs,
}: {
  runs: ScreenQARunHistoryItem[];
}) {
  if (!runs.length) {
    return (
      <p className="text-sm text-gray-500">
        No previous QA executions for this screen.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {runs.map((run) => (
        <div
          key={run.execution_id}
          className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-gray-200 p-4"
        >
          <div className="min-w-0">
            <p className="text-sm font-semibold text-gray-900">
              Execution #{run.execution_id.slice(0, 8)}
            </p>

            <p className="mt-1 text-xs text-gray-500">
              {new Date(run.started_at).toLocaleString()}
            </p>

            <div className="mt-3 flex flex-wrap gap-3">
              <span className="text-xs font-medium text-green-700">
                Passed: {run.passed_test_cases}
              </span>

              <span className="text-xs font-medium text-red-700">
                Failed: {run.failed_test_cases}
              </span>

              <span className="text-xs font-medium text-gray-600">
                Visual findings: {run.visual_findings}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex flex-wrap gap-2">
              <StatusBadge status={run.functional_status} />
              <StatusBadge status={run.visual_status} />
            </div>

            <Link
              href={`/executions/${run.execution_id}`}
              className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 px-3 py-2 text-xs font-semibold text-indigo-600 transition hover:bg-indigo-50"
            >
              View Evidence
              <span aria-hidden="true">→</span>
            </Link>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function ScreenQARunPanel({
  screenId,
}: Props) {
  const [runs, setRuns] = useState<ScreenQARunHistoryItem[]>([]);

  const [latest, setLatest] =
    useState<ScreenQARunResponse | null>(null);

  const [loadingHistory, setLoadingHistory] = useState(true);
  const [running, setRunning] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Load previous execution history.
  const loadHistory = useCallback(async () => {
    try {
      const result = await getScreenQARuns(screenId);
      setRuns(result.runs ?? []);
    } catch (err) {
      console.error("Unable to load QA history:", err);
    } finally {
      setLoadingHistory(false);
    }
  }, [screenId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  // Execute Visual + Functional QA.
  async function handleRunQA() {
    setRunning(true);
    setError("");
    setSuccess("");
    setLatest(null);

    try {
      const result = await startScreenQARun(screenId);

      setLatest(result);

      setSuccess(
        result.message || "Screen QA execution completed.",
      );

      await loadHistory();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Screen QA execution failed.",
      );
    } finally {
      setRunning(false);
    }
  }

  async function handleRefreshHistory() {
    setLoadingHistory(true);
    await loadHistory();
  }

  const counts = latest?.functional?.counts;

  return (
    <div className="space-y-5">

      {/* ================================================= */}
      {/* SCREEN QA EXECUTION */}
      {/* ================================================= */}

      <section className="rounded-xl border border-indigo-200 bg-white p-6">

        <div>
          <h2 className="text-lg font-bold text-gray-900">
            Screen QA Execution
          </h2>

          <p className="mt-1 text-sm text-gray-500">
            Execute approved functional test cases and compare
            the application screen against its Figma reference.
          </p>
        </div>

        <div className="mt-5 rounded-lg bg-indigo-50 p-4">
          <p className="text-sm font-semibold text-indigo-900">
            Before execution
          </p>

          <ul className="mt-2 space-y-1 text-sm text-indigo-800">
            <li>• Application route must be configured.</li>
            <li>• Active test case suite must exist.</li>
            <li>• Figma reference screenshot must be available.</li>
            <li>• Execution plans must be approved.</li>
          </ul>
        </div>

        {/* Error */}
        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {/* Success */}
        {success && (
          <div
            role="status"
            className="mt-4 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-700"
          >
            {success}
          </div>
        )}

        {/* Run QA Button */}
        <button
          type="button"
          onClick={handleRunQA}
          disabled={running}
          className="mt-5 inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {running ? (
            <>
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
              Functional + Visual QA Running...
            </>
          ) : (
            "Run Screen QA"
          )}
        </button>

        {running && (
          <div className="mt-4 rounded-lg bg-blue-50 p-3 text-sm text-blue-700">
            Playwright functional testing and Figma visual
            comparison are running.

            <p className="mt-1 text-xs text-blue-600">
              The current backend API is synchronous. Results
              will appear after both testing pipelines finish.
            </p>
          </div>
        )}
      </section>

      {/* ================================================= */}
      {/* LATEST EXECUTION RESULT */}
      {/* ================================================= */}

      {latest && (
        <section className="space-y-5 rounded-xl border border-gray-200 bg-white p-6">

          {/* Execution Header */}
          <div className="flex flex-wrap items-center justify-between gap-3">

            <div className="min-w-0">
              <h3 className="font-bold text-gray-900">
                Latest Execution Result
              </h3>

              <p className="mt-1 break-all text-xs text-gray-500">
                Execution ID: {latest.execution_id}
              </p>
            </div>

            <StatusBadge status={latest.status} />

          </div>

          {/* Functional Testing */}
          {counts && (
            <div>
              <h4 className="mb-3 text-sm font-semibold text-gray-800">
                Functional Testing
              </h4>

              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">

                <Metric
                  label="Total Test Cases"
                  value={counts.total_test_cases}
                />

                <Metric
                  label="Passed"
                  value={counts.passed_test_cases}
                />

                <Metric
                  label="Failed"
                  value={counts.failed_test_cases}
                />

                <Metric
                  label="Needs Review"
                  value={counts.needs_review_test_cases}
                />

              </div>

              <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">

                <Metric
                  label="Total Steps"
                  value={counts.total_steps}
                />

                <Metric
                  label="Passed Steps"
                  value={counts.passed_steps}
                />

                <Metric
                  label="Failed Steps"
                  value={counts.failed_steps}
                />

                <Metric
                  label="Skipped Steps"
                  value={counts.skipped_steps}
                />

              </div>
            </div>
          )}

          {/* Visual Testing */}
          {latest.visual && (
            <div>
              <h4 className="mb-3 text-sm font-semibold text-gray-800">
                Visual Testing
              </h4>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">

                <Metric
                  label="Visual Status"
                  value={latest.visual.status}
                />

                <Metric
                  label="AI Verdict"
                  value={latest.visual.verdict ?? "Not available"}
                />

                <Metric
                  label="Visual Findings"
                  value={latest.visual.findings?.length ?? 0}
                />

              </div>

              {latest.visual.summary && (
                <p className="mt-3 rounded-lg bg-gray-50 p-3 text-sm leading-6 text-gray-700">
                  {latest.visual.summary}
                </p>
              )}
            </div>
          )}

          {/* Consolidated Findings */}
          {latest.finding_summary && (
            <div>
              <h4 className="mb-2 text-sm font-semibold text-gray-800">
                Consolidated Findings Summary
              </h4>

              <pre className="overflow-auto rounded-lg bg-gray-50 p-3 text-xs text-gray-700">
                {JSON.stringify(
                  latest.finding_summary,
                  null,
                  2,
                )}
              </pre>
            </div>
          )}

          {/* ================================================= */}
          {/* VIEW COMPLETE RESULTS BUTTON */}
          {/* ================================================= */}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-gray-100 pt-5">

            <div>
              <p className="text-sm font-semibold text-gray-900">
                Detailed Execution Evidence
              </p>

              <p className="mt-1 text-xs text-gray-500">
                View test cases, individual steps, screenshots,
                visual comparison and AI findings.
              </p>
            </div>

            <Link
              href={`/executions/${latest.execution_id}`}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 hover:shadow-md"
            >
              View Complete Results & Evidence

              <span aria-hidden="true">
                →
              </span>
            </Link>

          </div>

        </section>
      )}

      {/* ================================================= */}
      {/* EXECUTION HISTORY */}
      {/* ================================================= */}

      <section className="rounded-xl border border-gray-200 bg-white p-6">

        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">

          <div>
            <h3 className="font-bold text-gray-900">
              Screen Execution History
            </h3>

            <p className="mt-1 text-xs text-gray-500">
              {runs.length} previous executions
            </p>
          </div>

          <button
            type="button"
            onClick={handleRefreshHistory}
            disabled={loadingHistory}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 transition hover:bg-gray-50 disabled:opacity-50"
          >
            {loadingHistory ? "Refreshing..." : "Refresh"}
          </button>

        </div>

        {loadingHistory ? (
          <div className="py-8 text-center text-sm text-gray-500">
            Loading execution history...
          </div>
        ) : (
          <ExecutionHistory runs={runs} />
        )}

      </section>

    </div>
  );
}