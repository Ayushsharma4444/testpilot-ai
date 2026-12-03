"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

import { AppLayout } from "@/components/layout/app-layout";

import {
  getExecutionDetail,
  getExecutionFindings,
  reviewFinding,
  getExecutionEvidenceUrl,
  getStepEvidenceUrl,
  type ExecutionDetail,
  type ScreenFinding,
  type ExecutionStepResult,
} from "@/lib/api/execution-details";
import { ExecutionReportPanel } from "./execution-report-panel";

type Tab = "overview" | "functional" | "visual" | "findings" | "reports";;

const tabs: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "functional", label: "Functional Results" },
  { id: "visual", label: "Visual Results" },
  { id: "findings", label: "Findings" },
  { id: "reports", label: "Reports" },
];

function StatusBadge({ status }: { status: string }) {
  const normalized = status?.toLowerCase() ?? "unknown";

  const styles: Record<string, string> = {
    passed: "bg-green-100 text-green-700",
    success: "bg-green-100 text-green-700",
    completed: "bg-green-100 text-green-700",
    match: "bg-green-100 text-green-700",
    confirmed: "bg-green-100 text-green-700",

    failed: "bg-red-100 text-red-700",
    mismatch: "bg-red-100 text-red-700",
    rejected: "bg-red-100 text-red-700",

    needs_review: "bg-amber-100 text-amber-700",
    running: "bg-blue-100 text-blue-700",
    pending: "bg-gray-100 text-gray-600",
  };

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
        styles[normalized] ?? "bg-gray-100 text-gray-600"
      }`}
    >
      {normalized.replaceAll("_", " ")}
    </span>
  );
}

function MetricCard({
  label,
  value,
}: {
  label: string;
  value: string | number;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-4">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="mt-2 text-2xl font-bold text-gray-900">
        {value}
      </p>
    </div>
  );
}

function EvidenceImage({
  src,
  title,
}: {
  src: string;
  title: string;
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
      <div className="border-b border-gray-100 px-4 py-3">
        <h4 className="text-sm font-semibold text-gray-800">
          {title}
        </h4>
      </div>

      {failed ? (
        <div className="flex min-h-48 items-center justify-center p-5 text-sm text-gray-500">
          Evidence image is unavailable.
        </div>
      ) : (
        <div className="bg-gray-50 p-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={src}
            alt={title}
            className="max-h-[520px] w-full rounded-lg object-contain"
            onError={() => setFailed(true)}
          />
        </div>
      )}
    </div>
  );
}

function groupTestSteps(steps: ExecutionStepResult[]) {
  const groups = new Map<string, ExecutionStepResult[]>();

  for (const step of steps) {
    const key = step.test_case_id;

    const existing = groups.get(key) ?? [];
    existing.push(step);

    groups.set(key, existing);
  }

  return Array.from(groups.values());
}

function FunctionalResults({
  execution,
}: {
  execution: ExecutionDetail;
}) {
  const groups = useMemo(
    () => groupTestSteps(execution.step_results),
    [execution.step_results],
  );

  return (
    <div className="space-y-5">
      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MetricCard
          label="Total Test Cases"
          value={execution.counts.total_test_cases}
        />

        <MetricCard
          label="Passed"
          value={execution.counts.passed_test_cases}
        />

        <MetricCard
          label="Failed"
          value={execution.counts.failed_test_cases}
        />

        <MetricCard
          label="Needs Review"
          value={execution.counts.needs_review_test_cases}
        />
      </section>

      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MetricCard
          label="Total Steps"
          value={execution.counts.total_steps}
        />

        <MetricCard
          label="Passed Steps"
          value={execution.counts.passed_steps}
        />

        <MetricCard
          label="Failed Steps"
          value={execution.counts.failed_steps}
        />

        <MetricCard
          label="Skipped Steps"
          value={execution.counts.skipped_steps}
        />
      </section>

      <div>
        <h3 className="mb-3 text-lg font-semibold text-gray-900">
          Test Case Execution Details
        </h3>

        {groups.length === 0 ? (
          <div className="rounded-xl border bg-white p-8 text-center text-sm text-gray-500">
            No functional step results were recorded.
          </div>
        ) : (
          <div className="space-y-4">
            {groups.map((caseSteps) => {
              const first = caseSteps[0];

              const failed = caseSteps.some(
                (step) => step.status === "failed",
              );

              const caseStatus = failed
                ? "failed"
                : caseSteps.every((step) => step.status === "passed")
                  ? "passed"
                  : "needs_review";

              return (
                <section
                  key={first.test_case_id}
                  className="rounded-xl border border-gray-200 bg-white p-5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-indigo-50 px-2 py-1 text-xs font-semibold text-indigo-700">
                          {first.traceability_id}
                        </span>

                        <span className="text-xs text-gray-500">
                          {first.dr_no}
                        </span>
                      </div>

                      <h4 className="mt-2 font-semibold text-gray-900">
                        {first.scenario}
                      </h4>
                    </div>

                    <StatusBadge status={caseStatus} />
                  </div>

                  <div className="mt-4 space-y-3">
                    {caseSteps.map((step) => (
                      <div
                        key={step.id}
                        className="rounded-lg border border-gray-100 bg-gray-50 p-4"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="text-sm font-semibold text-gray-800">
                            Step {step.step_no}: {step.test_step}
                          </p>

                          <StatusBadge status={step.status} />
                        </div>

                        <div className="mt-3 grid gap-3 md:grid-cols-2">
                          <div>
                            <p className="text-xs font-semibold text-gray-500">
                              Expected Result
                            </p>

                            <p className="mt-1 text-sm text-gray-700">
                              {step.expected_result}
                            </p>
                          </div>

                          <div>
                            <p className="text-xs font-semibold text-gray-500">
                              Actual Result
                            </p>

                            <p className="mt-1 text-sm text-gray-700">
                              {step.actual_result || "Not recorded"}
                            </p>
                          </div>
                        </div>

                        {step.error_message && (
                          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3">
                            <p className="text-xs font-semibold text-red-700">
                              Execution Error
                            </p>

                            <p className="mt-1 whitespace-pre-wrap text-sm text-red-700">
                              {step.error_message}
                            </p>
                          </div>
                        )}

                        {step.duration_ms > 0 && (
                          <p className="mt-3 text-xs text-gray-500">
                            Duration: {step.duration_ms} ms
                          </p>
                        )}

                        <div className="mt-4">
                          <EvidenceImage
                            src={getStepEvidenceUrl(
                              execution.execution_id,
                              step.id,
                            )}
                            title={`Step ${step.step_no} Screenshot`}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function VisualResults({
  execution,
}: {
  execution: ExecutionDetail;
}) {
  const visual = execution.visual;

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold text-gray-900">
              Visual QA Analysis
            </h3>

            <p className="mt-1 text-sm text-gray-500">
              Figma reference versus actual application.
            </p>
          </div>

          <div className="flex gap-2">
            <StatusBadge status={visual.status} />

            {visual.verdict && (
              <StatusBadge status={visual.verdict} />
            )}
          </div>
        </div>

        {visual.summary && (
          <p className="mt-4 rounded-lg bg-gray-50 p-4 text-sm leading-6 text-gray-700">
            {visual.summary}
          </p>
        )}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <EvidenceImage
          src={getExecutionEvidenceUrl(
            execution.execution_id,
            "figma",
          )}
          title="Figma Reference"
        />

        <EvidenceImage
          src={getExecutionEvidenceUrl(
            execution.execution_id,
            "actual",
          )}
          title="Actual Application Screenshot"
        />

        <EvidenceImage
          src={getExecutionEvidenceUrl(
            execution.execution_id,
            "diff",
          )}
          title="Visual Difference / Heatmap"
        />

        <EvidenceImage
          src={getExecutionEvidenceUrl(
            execution.execution_id,
            "comparison",
          )}
          title="Visual Comparison"
        />
      </div>

      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          OpenCV Metrics
        </h3>

        {Object.keys(visual.metrics ?? {}).length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">
            No visual metrics available.
          </p>
        ) : (
          <div className="mt-4 grid gap-3 md:grid-cols-3">
            {Object.entries(visual.metrics).map(([key, value]) => (
              <div
                key={key}
                className="rounded-lg bg-gray-50 p-3"
              >
                <p className="text-xs capitalize text-gray-500">
                  {key.replaceAll("_", " ")}
                </p>

                <p className="mt-2 break-all text-lg font-semibold text-gray-900">
                  {typeof value === "object"
                    ? JSON.stringify(value)
                    : String(value)}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          AI Visual Findings
        </h3>

        {visual.findings.length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">
            No visual findings returned.
          </p>
        ) : (
          <pre className="mt-3 overflow-x-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-4 text-xs leading-5 text-gray-700">
            {JSON.stringify(visual.findings, null, 2)}
          </pre>
        )}
      </section>

      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          AI Observations
        </h3>

        {visual.observations.length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">
            No additional observations.
          </p>
        ) : (
          <pre className="mt-3 overflow-x-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-4 text-xs leading-5 text-gray-700">
            {JSON.stringify(visual.observations, null, 2)}
          </pre>
        )}
      </section>
    </div>
  );
}

function FindingsPanel({
  findings,
  onReview,
  reviewingId,
}: {
  findings: ScreenFinding[];
  onReview: (
    id: string,
    decision: "confirmed" | "rejected",
  ) => void;
  reviewingId: string | null;
}) {
  if (!findings.length) {
    return (
      <div className="rounded-xl border bg-white p-8 text-center text-sm text-gray-500">
        No consolidated findings for this execution.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {findings.map((finding) => (
        <section
          key={finding.id}
          className="rounded-xl border border-gray-200 bg-white p-5"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap gap-2">
                <span className="rounded bg-indigo-50 px-2 py-1 text-xs font-semibold text-indigo-700">
                  {finding.category}
                </span>

                <span className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-600">
                  {finding.source}
                </span>

                {finding.dr_no && (
                  <span className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-600">
                    {finding.dr_no}
                  </span>
                )}
              </div>

              <h3 className="mt-3 font-semibold text-gray-900">
                {finding.title}
              </h3>
            </div>

            <StatusBadge status={finding.status} />
          </div>

          <p className="mt-3 text-sm leading-6 text-gray-600">
            {finding.description}
          </p>

          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <div className="rounded-lg bg-gray-50 p-3">
              <p className="text-xs font-semibold text-gray-500">
                Expected
              </p>

              <p className="mt-1 text-sm text-gray-700">
                {finding.expected_result || "Not available"}
              </p>
            </div>

            <div className="rounded-lg bg-gray-50 p-3">
              <p className="text-xs font-semibold text-gray-500">
                Actual
              </p>

              <p className="mt-1 text-sm text-gray-700">
                {finding.actual_result || "Not available"}
              </p>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-4 text-xs text-gray-500">
            <span>Severity: {finding.severity}</span>
            <span>Priority: {finding.priority}</span>
            <span>
              Confidence:{" "}
              {finding.confidence == null
                ? "—"
                : `${Math.round(finding.confidence * 100)}%`}
            </span>
          </div>

          <details className="mt-4">
            <summary className="cursor-pointer text-sm font-medium text-indigo-600">
              View raw evidence metadata
            </summary>

            <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-xs">
              {JSON.stringify(finding.evidence, null, 2)}
            </pre>
          </details>

          {finding.status === "needs_review" && (
            <div className="mt-4 flex gap-2">
              <button
                type="button"
                disabled={reviewingId === finding.id}
                onClick={() => onReview(finding.id, "confirmed")}
                className="rounded-lg bg-green-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                Confirm Bug
              </button>

              <button
                type="button"
                disabled={reviewingId === finding.id}
                onClick={() => onReview(finding.id, "rejected")}
                className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 disabled:opacity-50"
              >
                Reject Finding
              </button>
            </div>
          )}
        </section>
      ))}
    </div>
  );
}

export function ExecutionDetailPage({
  executionId,
}: {
  executionId: string;
}) {
  const [execution, setExecution] =
    useState<ExecutionDetail | null>(null);

  const [findings, setFindings] = useState<ScreenFinding[]>([]);

  const [activeTab, setActiveTab] = useState<Tab>("overview");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [reviewingId, setReviewingId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const detail = await getExecutionDetail(executionId);
      setExecution(detail);

      try {
        const findingData = await getExecutionFindings(executionId);
        setFindings(findingData.findings);
      } catch (findingError) {
        console.error("Unable to load findings:", findingError);
        setFindings([]);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load execution details.",
      );
    } finally {
      setLoading(false);
    }
  }, [executionId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleReview(
    findingId: string,
    decision: "confirmed" | "rejected",
  ) {
    setReviewingId(findingId);

    try {
      await reviewFinding(findingId, decision);
      await loadData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to update finding.",
      );
    } finally {
      setReviewingId(null);
    }
  }

  if (loading) {
    return (
      <AppLayout
        title="Execution Details"
        description="Loading QA evidence..."
      >
        <div className="rounded-xl border bg-white p-10 text-center text-sm text-gray-500">
          Loading execution results...
        </div>
      </AppLayout>
    );
  }

  if (!execution) {
    return (
      <AppLayout
        title="Execution Not Found"
        description="Unable to retrieve execution details."
      >
        <p className="text-sm text-red-600">
          {error || "Execution not found."}
        </p>
      </AppLayout>
    );
  }

  const { counts } = execution;

  return (
    <AppLayout
      title="Execution Details"
      description="Functional, Visual and AI QA results with evidence."
    >
      <div className="mx-auto max-w-7xl space-y-6">

        <Link
          href="/executions"
          className="text-sm font-semibold text-indigo-600 hover:text-indigo-800"
        >
          ← Back to Executions
        </Link>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <section className="rounded-xl border border-gray-200 bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs text-gray-500">
                EXECUTION ID
              </p>

              <h2 className="mt-1 break-all text-lg font-bold text-gray-900">
                {execution.execution_id}
              </h2>

              <p className="mt-2 text-xs text-gray-500">
                Screen ID: {execution.screen_id}
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <StatusBadge status={execution.status} />
              <StatusBadge status={execution.functional_status} />
              <StatusBadge status={execution.visual_status} />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-4 border-t border-gray-100 pt-4 text-xs text-gray-500">
            <span>Browser: {execution.browser}</span>
            <span>
              Viewport: {execution.viewport.width} ×{" "}
              {execution.viewport.height}
            </span>
            <span>
              Started:{" "}
              {execution.started_at
                ? new Date(execution.started_at).toLocaleString()
                : "—"}
            </span>
          </div>

          {execution.error_message && (
            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
              {execution.error_message}
            </div>
          )}
        </section>

        <div className="flex flex-wrap gap-2 border-b border-gray-200">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`border-b-2 px-4 py-3 text-sm font-medium ${
                activeTab === tab.id
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-gray-500 hover:text-gray-900"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {activeTab === "overview" && (
          <div className="space-y-5">
            <section>
              <h3 className="mb-3 font-semibold text-gray-900">
                Functional Testing Summary
              </h3>

              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <MetricCard label="Total" value={counts.total_test_cases} />
                <MetricCard label="Passed" value={counts.passed_test_cases} />
                <MetricCard label="Failed" value={counts.failed_test_cases} />
                <MetricCard label="Needs Review" value={counts.needs_review_test_cases} />
              </div>
            </section>

            <section>
              <h3 className="mb-3 font-semibold text-gray-900">
                Visual Testing Summary
              </h3>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <MetricCard label="Visual Status" value={execution.visual.status} />
                <MetricCard label="AI Verdict" value={execution.visual.verdict ?? "—"} />
                <MetricCard label="Visual Findings" value={execution.visual.findings.length} />
              </div>

              {execution.visual.summary && (
                <p className="mt-3 rounded-lg bg-white p-4 text-sm text-gray-700">
                  {execution.visual.summary}
                </p>
              )}
            </section>

            <section>
              <h3 className="mb-3 font-semibold text-gray-900">
                Findings Summary
              </h3>

              <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
                <MetricCard label="Total Findings" value={findings.length} />

                <MetricCard
                  label="Functional"
                  value={findings.filter((item) => item.category === "functional").length}
                />

                <MetricCard
                  label="Visual"
                  value={findings.filter((item) => item.category === "visual").length}
                />
              </div>
            </section>

            <button
              type="button"
              onClick={() => void loadData()}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700"
            >
              Refresh Results
            </button>
          </div>
        )}

        {activeTab === "functional" && (
          <FunctionalResults execution={execution} />
        )}

        {activeTab === "visual" && (
          <VisualResults execution={execution} />
        )}

        {activeTab === "findings" && (
          <FindingsPanel
            findings={findings}
            onReview={(id, decision) =>
              void handleReview(id, decision)
            }
            reviewingId={reviewingId}
          />
        )}
        {activeTab === "reports" && (
            <ExecutionReportPanel executionId={executionId} />
        )}
      </div>
    </AppLayout>
  );
}