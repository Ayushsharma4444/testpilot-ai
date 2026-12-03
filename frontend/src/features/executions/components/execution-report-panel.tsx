"use client";

import { useCallback, useEffect, useState } from "react";

import {
  getScreenReportPreview,
  generateScreenReport,
  getScreenReportDownloadUrl,
  type ReportPreview,
  type GenerateReportResponse,
} from "@/lib/api/screen-reports";

import { getExecutionEvidenceUrl } from "@/lib/api/execution-details";

interface Props {
  executionId: string;
}

function StatusBadge({ status }: { status: string }) {
  const normalized = status?.toLowerCase() ?? "unknown";

  const styles: Record<string, string> = {
    passed: "bg-green-100 text-green-700",
    success: "bg-green-100 text-green-700",
    completed: "bg-green-100 text-green-700",
    confirmed: "bg-green-100 text-green-700",

    failed: "bg-red-100 text-red-700",
    mismatch: "bg-red-100 text-red-700",
    rejected: "bg-red-100 text-red-700",

    needs_review: "bg-amber-100 text-amber-700",
    running: "bg-blue-100 text-blue-700",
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
  value: number | string;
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

function EmptyMessage({ text }: { text: string }) {
  return (
    <p className="rounded-lg bg-gray-50 p-4 text-sm text-gray-500">
      {text}
    </p>
  );
}

function EvidenceAvailability({
  evidence,
}: {
  evidence: ReportPreview["evidence"];
}) {
  const items = [
    { key: "figma_available", label: "Figma Reference" },
    { key: "actual_available", label: "Actual Screenshot" },
    { key: "diff_available", label: "Difference Image" },
    { key: "comparison_available", label: "Comparison Image" },
  ] as const;

  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
      {items.map((item) => {
        const available = evidence[item.key];

        return (
          <div
            key={item.key}
            className="rounded-lg border border-gray-200 p-3"
          >
            <p className="text-sm font-medium text-gray-800">
              {item.label}
            </p>

            <div className="mt-2">
              <StatusBadge
                status={available ? "Available" : "Not Available"}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function ReportTable({
  title,
  headers,
  children,
}: {
  title: string;
  headers: string[];
  children: React.ReactNode;
}) {
  return (
    <section className="overflow-hidden rounded-xl border border-gray-200 bg-white">

      <div className="border-b border-gray-100 p-4">
        <h3 className="font-semibold text-gray-900">
          {title}
        </h3>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">

          <thead className="bg-gray-50 text-xs uppercase text-gray-500">
            <tr>
              {headers.map((header) => (
                <th key={header} className="whitespace-nowrap px-4 py-3">
                  {header}
                </th>
              ))}
            </tr>
          </thead>

          <tbody className="divide-y divide-gray-100">
            {children}
          </tbody>

        </table>
      </div>
    </section>
  );
}

function EvidencePreview({
  executionId,
  kind,
  title,
}: {
  executionId: string;
  kind: "figma" | "actual" | "diff" | "comparison";
  title: string;
}) {
  const [failed, setFailed] = useState(false);

  const src = getExecutionEvidenceUrl(executionId, kind);

  return (
    <div className="overflow-hidden rounded-xl border border-gray-200 bg-white">
      <div className="border-b border-gray-100 p-3">
        <h4 className="text-sm font-semibold text-gray-800">
          {title}
        </h4>
      </div>

      {failed ? (
        <div className="flex min-h-40 items-center justify-center bg-gray-50 p-4 text-sm text-gray-500">
          Evidence image unavailable.
        </div>
      ) : (
        <div className="bg-gray-50 p-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={src}
            alt={title}
            onError={() => setFailed(true)}
            className="max-h-80 w-full rounded-lg object-contain"
          />
        </div>
      )}
    </div>
  );
}

export function ExecutionReportPanel({
  executionId,
}: Props) {
  const [preview, setPreview] = useState<ReportPreview | null>(null);

  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [generatedReport, setGeneratedReport] =
    useState<GenerateReportResponse | null>(null);

  const loadPreview = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await getScreenReportPreview(executionId);
      setPreview(result);

      if (result.report_download_url) {
        setGeneratedReport({
          execution_id: result.execution_id,
          screen_id: result.screen_id,
          screen_name: result.screen_name,
          report_filename: "",
          file_size_bytes: 0,
          status: "generated",
        });
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load report preview.",
      );
    } finally {
      setLoading(false);
    }
  }, [executionId]);

  useEffect(() => {
    void loadPreview();
  }, [loadPreview]);

  async function handleGenerateReport() {
    setGenerating(true);
    setError("");
    setMessage("");

    try {
      const result = await generateScreenReport(executionId);

      setGeneratedReport(result);

      setMessage(
        `Excel report generated successfully: ${result.report_filename}`,
      );

      await loadPreview();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Report generation failed.",
      );
    } finally {
      setGenerating(false);
    }
  }

  const downloadUrl = getScreenReportDownloadUrl(executionId);

  if (loading) {
    return (
      <div className="rounded-xl border bg-white p-10 text-center text-sm text-gray-500">
        Loading report preview...
      </div>
    );
  }

  if (!preview) {
    return (
      <div className="rounded-xl border border-red-200 bg-white p-6">
        <p className="text-sm text-red-700">
          {error || "Report preview could not be loaded."}
        </p>

        <button
          type="button"
          onClick={() => void loadPreview()}
          className="mt-3 rounded-lg border px-4 py-2 text-sm"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">

      {/* REPORT HEADER */}
      <section className="rounded-xl border border-indigo-200 bg-white p-6">

        <div className="flex flex-wrap items-start justify-between gap-4">

          <div>
            <h2 className="text-xl font-bold text-gray-900">
              Excel QA Report
            </h2>

            <p className="mt-2 text-sm text-gray-500">
              {preview.project_name} / {preview.screen_name}
            </p>

            <p className="mt-1 break-all text-xs text-gray-400">
              Execution ID: {preview.execution_id}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <StatusBadge status={preview.execution_status} />
            <StatusBadge status={preview.functional_status} />
            <StatusBadge status={preview.visual_verdict ?? "unknown"} />
          </div>

        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {message && (
          <div className="mt-4 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-700">
            {message}
          </div>
        )}

        <div className="mt-5 flex flex-wrap gap-3">

          <button
            type="button"
            onClick={() => void handleGenerateReport()}
            disabled={generating}
            className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {generating
              ? "Generating Excel..."
              : "Generate Excel Report"}
          </button>

          {generatedReport && (
            <a
              href={downloadUrl}
              className="inline-flex items-center rounded-lg border border-green-300 bg-green-50 px-5 py-3 text-sm font-semibold text-green-700 hover:bg-green-100"
            >
              Download Excel Report ↓
            </a>
          )}

          <button
            type="button"
            onClick={() => void loadPreview()}
            disabled={loading}
            className="rounded-lg border border-gray-300 px-5 py-3 text-sm font-semibold text-gray-700 hover:bg-gray-50"
          >
            Refresh Preview
          </button>

        </div>

        {generatedReport?.report_filename && (
          <p className="mt-3 text-xs text-gray-500">
            File: {generatedReport.report_filename}
            {generatedReport.file_size_bytes > 0 &&
              ` · ${(generatedReport.file_size_bytes / 1024).toFixed(1)} KB`}
          </p>
        )}

      </section>

      {/* REPORT SUMMARY */}
      <section>
        <h3 className="mb-3 text-lg font-semibold text-gray-900">
          Report Summary
        </h3>

        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <MetricCard
            label="Requirements"
            value={preview.counts.requirements}
          />

          <MetricCard
            label="Test Case Steps"
            value={preview.counts.test_case_steps}
          />

          <MetricCard
            label="Visual Findings"
            value={preview.counts.visual_findings}
          />

          <MetricCard
            label="Functional Findings"
            value={preview.counts.functional_findings}
          />

          <MetricCard
            label="Total Findings"
            value={preview.counts.total_findings}
          />
        </div>
      </section>

      {/* REQUIREMENTS */}
      <ReportTable
        title={`Requirements (${preview.requirements.length})`}
        headers={[
          "DR No.",
          "Title",
          "Requirement",
          "Acceptance Criteria",
        ]}
      >
        {preview.requirements.map((item, index) => (
          <tr key={`${item.dr_no ?? "DR"}-${index}`}>
            <td className="px-4 py-3 font-medium text-gray-800">
              {item.dr_no ?? "—"}
            </td>

            <td className="px-4 py-3">
              {item.title ?? "—"}
            </td>

            <td className="min-w-64 px-4 py-3 text-gray-600">
              {item.requirement}
            </td>

            <td className="min-w-56 px-4 py-3 text-gray-600">
              {item.acceptance_criteria ?? "—"}
            </td>
          </tr>
        ))}

        {preview.requirements.length === 0 && (
          <tr>
            <td colSpan={4} className="px-4 py-5">
              <EmptyMessage text="No requirements available." />
            </td>
          </tr>
        )}
      </ReportTable>

      {/* TEST CASES */}
      <ReportTable
        title={`Functional Test Cases (${preview.test_cases.length})`}
        headers={[
          "Test Case",
          "DR No.",
          "Scenario",
          "Step",
          "Expected",
          "Actual",
          "Status",
        ]}
      >
        {preview.test_cases.map((item, index) => (
          <tr key={`${item.traceability_id}-${item.step_no}-${index}`}>
            <td className="whitespace-nowrap px-4 py-3 font-semibold text-gray-800">
              {item.traceability_id}
            </td>

            <td className="px-4 py-3">
              {item.dr_no}
            </td>

            <td className="min-w-52 px-4 py-3">
              {item.scenario}
            </td>

            <td className="px-4 py-3">
              {item.step_no}
            </td>

            <td className="min-w-48 px-4 py-3 text-gray-600">
              {item.expected_result}
            </td>

            <td className="min-w-48 px-4 py-3 text-gray-600">
              {item.actual_result ?? "—"}
            </td>

            <td className="px-4 py-3">
              <StatusBadge status={item.status} />
            </td>
          </tr>
        ))}

        {preview.test_cases.length === 0 && (
          <tr>
            <td colSpan={7} className="px-4 py-5">
              <EmptyMessage text="No functional test results available." />
            </td>
          </tr>
        )}
      </ReportTable>

      {/* VISUAL FINDINGS */}
      <ReportTable
        title={`Visual Findings (${preview.visual_findings.length})`}
        headers={[
          "Title",
          "Description",
          "Severity",
          "Review Status",
        ]}
      >
        {preview.visual_findings.map((item, index) => (
          <tr key={`${item.title}-${index}`}>
            <td className="px-4 py-3 font-medium text-gray-800">
              {item.title}
            </td>

            <td className="min-w-64 px-4 py-3 text-gray-600">
              {item.description}
            </td>

            <td className="px-4 py-3">
              {item.severity}
            </td>

            <td className="px-4 py-3">
              <StatusBadge status={item.review_status} />
            </td>
          </tr>
        ))}

        {preview.visual_findings.length === 0 && (
          <tr>
            <td colSpan={4} className="px-4 py-5">
              <EmptyMessage text="No visual findings available." />
            </td>
          </tr>
        )}
      </ReportTable>

      {/* FUNCTIONAL FINDINGS */}
      <ReportTable
        title={`Functional Findings (${preview.functional_findings.length})`}
        headers={[
          "Title",
          "Description",
          "Severity",
          "Review Status",
        ]}
      >
        {preview.functional_findings.map((item, index) => (
          <tr key={`${item.title}-${index}`}>
            <td className="px-4 py-3 font-medium text-gray-800">
              {item.title}
            </td>

            <td className="min-w-64 px-4 py-3 text-gray-600">
              {item.description}
            </td>

            <td className="px-4 py-3">
              {item.severity}
            </td>

            <td className="px-4 py-3">
              <StatusBadge status={item.review_status} />
            </td>
          </tr>
        ))}

        {preview.functional_findings.length === 0 && (
          <tr>
            <td colSpan={4} className="px-4 py-5">
              <EmptyMessage text="No functional findings available." />
            </td>
          </tr>
        )}
      </ReportTable>

      {/* SCREENSHOT EVIDENCE */}
      <section className="rounded-xl border border-gray-200 bg-white p-5">

        <h3 className="text-lg font-semibold text-gray-900">
          Screenshot Evidence
        </h3>

        <p className="mt-1 text-sm text-gray-500">
          Evidence availability for this execution.
        </p>

        <div className="mt-4">
          <EvidenceAvailability evidence={preview.evidence} />
        </div>

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {preview.evidence.figma_available && (
            <EvidencePreview
              executionId={executionId}
              kind="figma"
              title="Figma Reference"
            />
          )}

          {preview.evidence.actual_available && (
            <EvidencePreview
              executionId={executionId}
              kind="actual"
              title="Actual Application"
            />
          )}

          {preview.evidence.diff_available && (
            <EvidencePreview
              executionId={executionId}
              kind="diff"
              title="Difference / Heatmap"
            />
          )}

          {preview.evidence.comparison_available && (
            <EvidencePreview
              executionId={executionId}
              kind="comparison"
              title="Comparison Image"
            />
          )}
        </div>

      </section>

      {/* FINAL DOWNLOAD */}
      {generatedReport && (
        <section className="rounded-xl border border-green-200 bg-green-50 p-5">

          <h3 className="font-semibold text-green-900">
            Excel Report Ready
          </h3>

          <p className="mt-1 text-sm text-green-800">
            Your screen-specific QA report has been generated.
          </p>

          <a
            href={downloadUrl}
            className="mt-4 inline-flex rounded-lg bg-green-700 px-5 py-3 text-sm font-semibold text-white hover:bg-green-800"
          >
            Download {generatedReport.report_filename || "Excel Report"}
          </a>

        </section>
      )}

    </div>
  );
}