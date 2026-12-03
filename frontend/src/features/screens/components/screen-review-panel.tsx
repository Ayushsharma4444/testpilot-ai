"use client";

import { useCallback, useEffect, useState } from "react";
import ExecutionPlanReview from "@/features/screens/components/execution-plan-review";
import {
  understandDrDocument,
  getDocumentPreview,
  getScreenDocuments,
  getScreenRequirements,
  uploadDrPdf,
  type ScreenDocument,
  type Requirement,
  type DocumentPreview,
} from "@/lib/api/screen-requirements";

import {
  uploadTestCasesExcel,
  downloadTestCaseTemplate,
  getTestCaseSuites,
  getTestCaseSuite,
  getScreenTestCases,
  confirmTestCaseSuite,
  generateTestSuggestions,
  getTestSuggestions,
  reviewTestSuggestion,
  type TestSuitePreview,
  type ParsedTestCase,
  type TestSuggestion,
} from "@/lib/api/screen-test-cases";


type Tab = "requirements" | "test-cases" | "coverage" | "execution-plans";

interface Props {
  screenId: string;
}

const tabs: { id: Tab; label: string }[] = [
  { id: "requirements", label: "Requirements" },
  { id: "test-cases", label: "Test Cases" },
  { id: "coverage", label: "Coverage" },
  { id: "execution-plans", label: "Execution Plans" },
];

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();

  const styles: Record<string, string> = {
    active: "bg-green-100 text-green-700",
    processed: "bg-green-100 text-green-700",
    requirements_extracted: "bg-green-100 text-green-700",
    pending_review: "bg-amber-100 text-amber-700",
    needs_ocr: "bg-orange-100 text-orange-700",
    needs_review: "bg-orange-100 text-orange-700",
    rejected: "bg-red-100 text-red-700",
    superseded: "bg-gray-100 text-gray-600",
  };

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-medium ${
        styles[normalized] ?? "bg-blue-100 text-blue-700"
      }`}
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}

function Panel({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-gray-200 bg-white p-5">
      <div className="mb-4">
        <h3 className="text-base font-semibold text-gray-900">
          {title}
        </h3>

        {description && (
          <p className="mt-1 text-sm text-gray-500">
            {description}
          </p>
        )}
      </div>

      {children}
    </section>
  );
}

export default function ScreenReviewPanel({
  screenId,
}: Props) {
  const [activeTab, setActiveTab] = useState<Tab>("requirements");

  const [documents, setDocuments] = useState<ScreenDocument[]>([]);
  const [requirements, setRequirements] = useState<Requirement[]>([]);

  const [suites, setSuites] = useState<TestSuitePreview[]>([]);
  const [suiteDetail, setSuiteDetail] =
    useState<TestSuitePreview | null>(null);

  const [testCases, setTestCases] = useState<ParsedTestCase[]>([]);
  const [suggestions, setSuggestions] = useState<TestSuggestion[]>([]);

  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);

  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [preview, setPreview] = useState<DocumentPreview | null>(null);
  const [previewPage, setPreviewPage] = useState(1);

  const [showAllRequirements, setShowAllRequirements] = useState(false);
  const [showAllCases, setShowAllCases] = useState(false);

  const drDocument = documents.find(
    (document) => document.document_type === "dr_pdf",
  );

  const activeSuite = suites.find(
    (suite) => suite.status === "active",
  );

  const pendingSuite = suites.find(
    (suite) => suite.status === "pending_review",
  );

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const results = await Promise.allSettled([
        getScreenDocuments(screenId),
        getScreenRequirements(screenId),
        getTestCaseSuites(screenId),
        getScreenTestCases(screenId),
        getTestSuggestions(screenId),
      ]);

      const [documentsResult, requirementsResult, suitesResult,
        casesResult, suggestionsResult] = results;

      if (documentsResult.status === "fulfilled") {
        setDocuments(documentsResult.value.documents);
      }

      if (requirementsResult.status === "fulfilled") {
        setRequirements(requirementsResult.value.requirements);
      }

      if (suitesResult.status === "fulfilled") {
        const fetchedSuites = suitesResult.value.suites;
        setSuites(fetchedSuites);

        const selectedSuite = fetchedSuites.find(
          (suite) => suite.status === "pending_review",
        ) ?? fetchedSuites.find(
          (suite) => suite.status === "active",
        );

        if (selectedSuite) {
          try {
            const detail = await getTestCaseSuite(
              screenId,
              selectedSuite.suite_id,
            );

            setSuiteDetail(detail);
          } catch {
            setSuiteDetail(selectedSuite);
          }
        } else {
          setSuiteDetail(null);
        }
      }

      if (casesResult.status === "fulfilled") {
        setTestCases(casesResult.value.test_cases);
      }

      if (suggestionsResult.status === "fulfilled") {
        setSuggestions(suggestionsResult.value.suggestions);
      }

      const failedRequests = results.filter(
        (result) => result.status === "rejected",
      );

      if (failedRequests.length === results.length) {
        throw new Error("Unable to load screen review data.");
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load screen data.",
      );
    } finally {
      setLoading(false);
    }
  }, [screenId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleDrUpload(file?: File) {
    if (!file) return;

    setActionLoading(true);
    setError(null);
    setMessage(null);

    try {
      const result = await uploadDrPdf(screenId, file);

      setMessage(result.message);

      await loadData();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "DR upload failed.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handleUnderstandDr() {
    if (!drDocument) return;

    setActionLoading(true);
    setError(null);
    setMessage(null);

    try {
      const result = await understandDrDocument(drDocument.id);

      setMessage(
        `AI extracted ${result.total_requirements} requirements. ` +
        `${result.unreferenced_requirements} are unreferenced.`,
      );

      await loadData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "DR understanding failed.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handlePreview(page = 1) {
    if (!drDocument) return;

    try {
      const result = await getDocumentPreview(
        drDocument.id,
        page,
      );

      setPreview(result);
      setPreviewPage(page);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Preview failed.",
      );
    }
  }

  async function handleTestCasesUpload(file?: File) {
    if (!file) return;

    setActionLoading(true);
    setError(null);
    setMessage(null);

    try {
      const result = await uploadTestCasesExcel(screenId, file);

      setMessage(result.message);

      await loadData();

      setActiveTab("test-cases");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Test case upload failed.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handleConfirmSuite() {
    if (!pendingSuite) return;

    setActionLoading(true);
    setError(null);
    setMessage(null);

    try {
      const result = await confirmTestCaseSuite(
        screenId,
        pendingSuite.suite_id,
      );

      setMessage(result.message);

      await loadData();

      setActiveTab("coverage");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to confirm test cases.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handleGenerateSuggestions() {
    setActionLoading(true);
    setError(null);
    setMessage(null);

    try {
      const result = await generateTestSuggestions(screenId);

      setMessage(
        result.message ??
        `Generated ${result.generated} AI test suggestions.`,
      );

      await loadData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "AI suggestion generation failed.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  async function handleSuggestionReview(
    suggestionId: string,
    decision: "approved" | "rejected",
  ) {
    setActionLoading(true);
    setError(null);

    try {
      await reviewTestSuggestion(suggestionId, decision);

      setMessage(
        decision === "approved"
          ? "AI test case approved and added to the active suite."
          : "AI suggestion rejected.",
      );

      await loadData();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to review suggestion.",
      );
    } finally {
      setActionLoading(false);
    }
  }

  const coverage = (
    suiteDetail?.coverage ?? {}
  ) as Record<string, unknown>;

  const coverageRows = Array.isArray(coverage.requirements)
    ? coverage.requirements as Array<Record<string, unknown>>
    : [];

  const coverageMetrics = Object.entries(coverage).filter(
    ([, value]) => typeof value === "number",
  );

  const displayedRequirements = showAllRequirements
    ? requirements
    : requirements.slice(0, 5);

  const displayedCases = showAllCases
    ? (suiteDetail?.cases ?? [])
    : (suiteDetail?.cases ?? []).slice(0, 5);

  if (loading) {
    return (
      <div className="rounded-xl border bg-white p-8 text-center text-sm text-gray-500">
        Loading screen review data...
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-semibold text-gray-900">
          Screen Review
        </h2>

        <p className="mt-1 text-sm text-gray-500">
          Review requirements, validate test cases and inspect coverage.
        </p>
      </div>

      {(error || message) && (
        <div
          className={`rounded-lg border p-3 text-sm ${
            error
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-green-200 bg-green-50 text-green-700"
          }`}
          role="status"
        >
          {error ?? message}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-gray-200">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`border-b-2 px-4 py-3 text-sm font-medium transition ${
              activeTab === tab.id
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-gray-500 hover:text-gray-900"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* REQUIREMENTS TAB */}
      {activeTab === "requirements" && (
        <div className="space-y-5">
          <Panel
            title="DR Document"
            description="Upload the Design Requirement PDF for this screen."
          >
            <div className="flex flex-wrap items-center gap-3">
              <label className="cursor-pointer rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
                Upload DR PDF

                <input
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  disabled={actionLoading}
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    void handleDrUpload(file);
                    event.target.value = "";
                  }}
                />
              </label>

              {drDocument && (
                <button
                  type="button"
                  onClick={() => void handlePreview(1)}
                  className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Preview PDF text
                </button>
              )}

              {drDocument && drDocument.status !== "needs_ocr" && (
                <button
                  type="button"
                  disabled={actionLoading}
                  onClick={() => void handleUnderstandDr()}
                  className="rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-50"
                >
                  {actionLoading ? "Processing..." : "Understand DR with AI"}
                </button>
              )}
            </div>

            {drDocument && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-gray-50 p-4">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    {drDocument.filename}
                  </p>

                  <p className="mt-1 text-xs text-gray-500">
                    {drDocument.page_count} pages ·{" "}
                    {drDocument.dr_reference_count} DR references ·{" "}
                    Version {drDocument.version}
                  </p>
                </div>

                <StatusBadge status={drDocument.status} />
              </div>
            )}

            {drDocument?.status === "needs_ocr" && (
              <p className="mt-3 text-sm text-orange-700">
                This is a scanned PDF. OCR is required before AI analysis.
              </p>
            )}

            {!drDocument && (
              <p className="mt-4 text-sm text-gray-500">
                No DR PDF uploaded for this screen yet.
              </p>
            )}
          </Panel>

          {preview && (
            <Panel title={`Document Preview — Page ${preview.page_number}`}>
              <div className="mb-3 flex items-center justify-between">
                <p className="text-xs text-gray-500">
                  {preview.filename} · {preview.total_pages} pages
                </p>

                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={previewPage <= 1}
                    onClick={() => void handlePreview(previewPage - 1)}
                    className="rounded border px-3 py-1 text-sm disabled:opacity-40"
                  >
                    Previous
                  </button>

                  <button
                    type="button"
                    disabled={previewPage >= preview.total_pages}
                    onClick={() => void handlePreview(previewPage + 1)}
                    className="rounded border px-3 py-1 text-sm disabled:opacity-40"
                  >
                    Next
                  </button>
                </div>
              </div>

              <pre className="max-h-80 overflow-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-4 text-sm leading-6 text-gray-700">
                {preview.page_text || "No extracted text on this page."}
              </pre>
            </Panel>
          )}

          <Panel
            title={`Extracted Requirements (${requirements.length})`}
            description="Requirements extracted from the DR document by AI."
          >
            {requirements.length === 0 ? (
              <p className="text-sm text-gray-500">
                No requirements extracted yet. Upload a DR PDF and run AI understanding.
              </p>
            ) : (
              <div className="space-y-3">
                {displayedRequirements.map((requirement) => (
                  <div
                    key={requirement.id}
                    className="rounded-lg border border-gray-200 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-700">
                          {requirement.dr_no ?? "Unreferenced"}
                        </span>

                        <span className="text-xs text-gray-500">
                          {requirement.requirement_type}
                        </span>
                      </div>

                      <span className="text-xs text-gray-500">
                        Confidence:{" "}
                        {requirement.confidence == null
                          ? "—"
                          : `${Math.round(requirement.confidence * 100)}%`}
                      </span>
                    </div>

                    <h4 className="mt-3 text-sm font-semibold text-gray-900">
                      {requirement.title ?? "Untitled requirement"}
                    </h4>

                    <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-gray-600">
                      {requirement.requirement_text}
                    </p>

                    {requirement.acceptance_criteria && (
                      <div className="mt-3 rounded-lg bg-gray-50 p-3">
                        <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">
                          Acceptance Criteria
                        </p>

                        <p className="whitespace-pre-wrap text-sm text-gray-700">
                          {requirement.acceptance_criteria}
                        </p>
                      </div>
                    )}

                    {requirement.ambiguities.length > 0 && (
                      <div className="mt-3">
                        <p className="text-xs font-semibold text-orange-700">
                          Ambiguities
                        </p>

                        {requirement.ambiguities.map((item, index) => (
                          <p key={index} className="mt-1 text-sm text-orange-700">
                            • {item}
                          </p>
                        ))}
                      </div>
                    )}

                    <p className="mt-3 text-xs text-gray-400">
                      Source pages: {requirement.source_pages.join(", ") || "—"}
                    </p>
                  </div>
                ))}

                {requirements.length > 5 && (
                  <button
                    type="button"
                    onClick={() => setShowAllRequirements(!showAllRequirements)}
                    className="text-sm font-medium text-blue-600"
                  >
                    {showAllRequirements ? "Show less" : `View all ${requirements.length} requirements`}
                  </button>
                )}
              </div>
            )}
          </Panel>
        </div>
      )}

      {/* TEST CASES TAB */}
      {activeTab === "test-cases" && (
        <div className="space-y-5">
          <Panel
            title="Test Case Excel"
            description="Upload the screen-specific test cases workbook."
          >
            <div className="flex flex-wrap gap-3">
              <label className="cursor-pointer rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
                Upload Test Cases Excel

                <input
                  type="file"
                  accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  className="hidden"
                  disabled={actionLoading}
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    void handleTestCasesUpload(file);
                    event.target.value = "";
                  }}
                />
              </label>

              <button
                type="button"
                onClick={() => void downloadTestCaseTemplate()}
                className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Download Excel Template
              </button>
            </div>

            {suiteDetail && (
              <div className="mt-4 rounded-lg bg-gray-50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold text-gray-900">
                      {suiteDetail.filename}
                    </p>

                    <p className="mt-1 text-xs text-gray-500">
                      {suiteDetail.total_test_cases} test cases ·{" "}
                      {suiteDetail.total_steps} steps
                    </p>
                  </div>

                  <StatusBadge status={suiteDetail.status ?? "unknown"} />
                </div>
              </div>
            )}

            {pendingSuite && (
              <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
                <p className="text-sm font-medium text-amber-900">
                  This test case suite is awaiting your review.
                </p>

                <p className="mt-1 text-sm text-amber-800">
                  Review the parsed test cases and DR coverage before confirming.
                </p>

                <button
                  type="button"
                  disabled={actionLoading || requirements.length === 0}
                  onClick={() => void handleConfirmSuite()}
                  className="mt-3 rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {actionLoading ? "Confirming..." : "Confirm Test Cases"}
                </button>

                {requirements.length === 0 && (
                  <p className="mt-2 text-xs text-amber-800">
                    Run DR Understanding before confirming test cases.
                  </p>
                )}
              </div>
            )}
          </Panel>

          <Panel
            title={`Parsed Test Cases (${suiteDetail?.total_test_cases ?? testCases.length})`}
            description="Review scenarios, DR references and individual test steps."
          >
            {(suiteDetail?.cases ?? []).length === 0 ? (
              <p className="text-sm text-gray-500">
                Upload a test cases Excel workbook to see the parsed preview.
              </p>
            ) : (
              <div className="space-y-3">
                {displayedCases.map((testCase, index) => (
                  <div
                    key={testCase.traceability_id || index}
                    className="rounded-lg border border-gray-200 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-gray-900">
                        {testCase.traceability_id}
                      </span>

                      <div className="flex flex-wrap gap-2">
                        <span className="rounded bg-blue-50 px-2 py-1 text-xs text-blue-700">
                          {testCase.dr_no}
                        </span>

                        <span className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-600">
                          {testCase.priority}
                        </span>

                        <span className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-600">
                          {testCase.severity}
                        </span>
                      </div>
                    </div>

                    <p className="mt-3 text-sm font-medium text-gray-800">
                      {testCase.scenario}
                    </p>

                    <div className="mt-3 space-y-2">
                      {testCase.steps.map((step) => (
                        <div
                          key={step.step_no}
                          className="rounded-lg bg-gray-50 p-3"
                        >
                          <p className="text-xs font-semibold text-gray-500">
                            STEP {step.step_no}
                          </p>

                          <p className="mt-1 text-sm text-gray-800">
                            {step.test_step}
                          </p>

                          <p className="mt-2 text-xs text-gray-500">
                            Expected: {step.expected_result}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}

                {(suiteDetail?.cases?.length ?? 0) > 5 && (
                  <button
                    type="button"
                    onClick={() => setShowAllCases(!showAllCases)}
                    className="text-sm font-medium text-blue-600"
                  >
                    {showAllCases
                      ? "Show less"
                      : `View all ${suiteDetail?.cases?.length} test cases`}
                  </button>
                )}
              </div>
            )}
          </Panel>

          {activeSuite && testCases.length > 0 && (
            <Panel title="Active Test Case Suite">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-gray-900">
                    {activeSuite.filename}
                  </p>

                  <p className="mt-1 text-xs text-gray-500">
                    {testCases.length} confirmed test cases
                  </p>
                </div>

                <StatusBadge status="active" />
              </div>
            </Panel>
          )}
        </div>
      )}

      {/* COVERAGE TAB */}
      {activeTab === "coverage" && (
        <div className="space-y-5">
          <Panel
            title="Requirement Coverage"
            description="Coverage information calculated by the backend using DR references."
          >
            {coverageMetrics.length > 0 ? (
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                {coverageMetrics.map(([key, value]) => (
                  <div
                    key={key}
                    className="rounded-lg bg-gray-50 p-4"
                  >
                    <p className="text-xs capitalize text-gray-500">
                      {key.replaceAll("_", " ")}
                    </p>

                    <p className="mt-2 text-2xl font-semibold text-gray-900">
                      {String(value)}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-gray-500">
                No coverage summary available. Upload and confirm a test case suite
                after extracting DR requirements.
              </p>
            )}

            {coverageRows.length > 0 && (
              <div className="mt-5 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b bg-gray-50 text-xs uppercase text-gray-500">
                    <tr>
                      <th className="px-3 py-3">Requirement</th>
                      <th className="px-3 py-3">Coverage Status</th>
                    </tr>
                  </thead>

                  <tbody>
                    {coverageRows.map((row, index) => (
                      <tr
                        key={String(row.dr_no ?? index)}
                        className="border-b last:border-0"
                      >
                        <td className="px-3 py-3 font-medium text-gray-800">
                          {String(row.dr_no ?? "Unreferenced")}
                        </td>

                        <td className="px-3 py-3">
                          <StatusBadge
                            status={String(row.status ?? "unknown")}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <Panel
            title="AI Test Suggestions"
            description="Generate additional test cases for uncovered DR requirements. Every suggestion requires your approval."
          >
            <button
              type="button"
              disabled={!activeSuite || actionLoading}
              onClick={() => void handleGenerateSuggestions()}
              className="rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {actionLoading ? "Generating..." : "Generate Missing Test Cases"}
            </button>

            {!activeSuite && (
              <p className="mt-2 text-xs text-gray-500">
                Confirm a test case suite before generating AI suggestions.
              </p>
            )}

            <div className="mt-4 space-y-3">
              {suggestions.length === 0 ? (
                <p className="text-sm text-gray-500">
                  No AI suggestions available yet.
                </p>
              ) : (
                suggestions.map((suggestion) => (
                  <div
                    key={suggestion.id}
                    className="rounded-lg border border-gray-200 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-700">
                        {suggestion.dr_no}
                      </span>

                      <StatusBadge status={suggestion.status} />
                    </div>

                    <h4 className="mt-3 text-sm font-semibold text-gray-900">
                      {suggestion.scenario}
                    </h4>

                    <p className="mt-2 text-sm text-gray-600">
                      {suggestion.rationale}
                    </p>

                    <div className="mt-3 space-y-2">
                      {suggestion.steps.map((step) => (
                        <div
                          key={step.step_no}
                          className="rounded bg-gray-50 p-3"
                        >
                          <p className="text-sm text-gray-800">
                            {step.step_no}. {step.test_step}
                          </p>

                          <p className="mt-1 text-xs text-gray-500">
                            Expected: {step.expected_result}
                          </p>
                        </div>
                      ))}
                    </div>

                    {suggestion.defaults_applied.length > 0 && (
                      <p className="mt-3 text-xs text-orange-700">
                        AI defaults: {suggestion.defaults_applied.join(" ")}
                      </p>
                    )}

                    {suggestion.status === "pending_review" && (
                      <div className="mt-4 flex gap-2">
                        <button
                          type="button"
                          disabled={actionLoading}
                          onClick={() =>
                            void handleSuggestionReview(
                              suggestion.id,
                              "approved",
                            )
                          }
                          className="rounded-lg bg-green-600 px-3 py-2 text-xs font-medium text-white hover:bg-green-700 disabled:opacity-50"
                        >
                          Approve
                        </button>

                        <button
                          type="button"
                          disabled={actionLoading}
                          onClick={() =>
                            void handleSuggestionReview(
                              suggestion.id,
                              "rejected",
                            )
                          }
                          className="rounded-lg border border-red-200 px-3 py-2 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </Panel>
        </div>
      )}
        {/* EXECUTION PLANS TAB */}
        {activeTab === "execution-plans" && (
        <ExecutionPlanReview screenId={screenId} />
        )}
      <div className="flex justify-end">
        
        <button
          type="button"
          onClick={() => void loadData()}
          disabled={loading || actionLoading}
          className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          Refresh Screen Data
        </button>
      </div>

      {preview && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          onClick={() => setPreview(null)}
        >
          <div
            className="w-full max-w-4xl rounded-xl bg-white p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="font-semibold text-gray-900">
                {preview.filename} — Page {preview.page_number}
              </h3>

              <button
                type="button"
                onClick={() => setPreview(null)}
                className="rounded-lg px-3 py-1 text-sm text-gray-500 hover:bg-gray-100"
              >
                Close
              </button>
            </div>

            <pre className="max-h-[65vh] overflow-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-4 text-sm leading-6 text-gray-700">
              {preview.page_text || "No extracted text available."}
            </pre>

            <div className="mt-4 flex justify-between">
              <button
                type="button"
                disabled={previewPage <= 1}
                onClick={() => void handlePreview(previewPage - 1)}
                className="rounded-lg border px-3 py-2 text-sm disabled:opacity-40"
              >
                Previous Page
              </button>

              <span className="self-center text-xs text-gray-500">
                Page {previewPage} of {preview.total_pages}
              </span>

              <button
                type="button"
                disabled={previewPage >= preview.total_pages}
                onClick={() => void handlePreview(previewPage + 1)}
                className="rounded-lg border px-3 py-2 text-sm disabled:opacity-40"
              >
                Next Page
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}