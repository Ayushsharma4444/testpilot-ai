const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8000";

type ApiError = {
  detail?: string | Record<string, unknown>;
  message?: string;
};

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    cache: "no-store",
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const error = data as ApiError | null;
    const detail = error?.detail ?? error?.message;

    throw new Error(
      typeof detail === "string"
        ? detail
        : detail
          ? JSON.stringify(detail)
          : `Request failed (${response.status})`,
    );
  }

  return data as T;
}

export interface TestCaseStep {
  id?: string;
  step_no: number;
  test_step: string;
  expected_result: string;
}

export interface ParsedTestCase {
  id?: string;
  traceability_id: string;
  scenario: string;
  dr_no: string;
  requirement_id?: string | null;
  priority: string;
  severity: string;
  team: string;
  steps: TestCaseStep[];
  [key: string]: unknown;
}

export interface TestCoverage {
  [key: string]: unknown;
}

export interface TestSuitePreview {
  suite_id: string;
  screen_id: string;
  status?: string;
  filename: string;
  sheet_name?: string;
  total_test_cases: number;
  total_steps: number;
  coverage?: TestCoverage;
  cases?: ParsedTestCase[];
  warnings?: string[];
  validation?: {
    valid?: boolean;
    warnings?: string[];
    sheet_name?: string;
  };
  created_at?: string;
  confirmed_at?: string | null;
}

export interface TestSuiteUploadResponse {
  status: string;
  duplicate: boolean;
  message: string;
  preview: TestSuitePreview;
}

export interface TestSuiteListResponse {
  screen_id: string;
  total_suites: number;
  suites: TestSuitePreview[];
}

export interface TestCasesResponse {
  screen_id: string;
  suite_id?: string;
  total_test_cases: number;
  test_cases: ParsedTestCase[];
}

export interface ConfirmSuiteResponse {
  status: string;
  suite_id: string;
  screen_id: string;
  total_test_cases: number;
  total_steps: number;
  coverage: TestCoverage;
  message: string;
}

export interface TestSuggestion {
  id: string;
  screen_id: string;
  suite_id: string;
  requirement_id: string;
  dr_no: string;
  scenario: string;
  rationale: string;
  steps: TestCaseStep[];
  priority: string;
  severity: string;
  team: string;
  defaults_applied: string[];
  confidence: number;
  source_pages: number[];
  status: string;
  created_at: string;
}

export interface SuggestionsResponse {
  screen_id: string;
  total_suggestions: number;
  suggestions: TestSuggestion[];
}

export interface GenerateSuggestionsResponse {
  status: string;
  screen_id?: string;
  suite_id?: string;
  uncovered_requirements?: number;
  generated: number;
  skipped?: Array<{
    dr_no: string;
    reason: string;
  }>;
  suggestions: TestSuggestion[];
  message?: string;
}

export interface ExecutionPlanAction {
  [key: string]: unknown;
}

export interface ExecutionPlan {
  id: string;
  version: number;
  status: string;
  actions: ExecutionPlanAction[];
  warnings: string[];
}

export interface ExecutionPlanStep {
  test_case_id: string;
  traceability_id: string;
  scenario: string;
  step_id: string;
  step_no: number;
  test_step: string;
  expected_result: string;
  plan: ExecutionPlan | null;
}

export interface ExecutionPlansResponse {
  screen_id: string;
  suite_id: string;
  total_steps: number;
  planned_steps: number;
  steps: ExecutionPlanStep[];
}

// Download the standard Excel template.
export async function downloadTestCaseTemplate(): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/test-case-template`,
  );

  if (!response.ok) {
    throw new Error("Unable to download test case template.");
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);

  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "testpilot_test_cases_template.xlsx";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  URL.revokeObjectURL(url);
}

// Upload and parse an Excel workbook.
export async function uploadTestCasesExcel(
  screenId: string,
  file: File,
): Promise<TestSuiteUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  return request(
    `/api/screens/${screenId}/documents/test-cases`,
    {
      method: "POST",
      body: formData,
    },
  );
}

// Get all uploaded suites for a screen.
export function getTestCaseSuites(screenId: string) {
  return request<TestSuiteListResponse>(
    `/api/screens/${screenId}/test-case-suites`,
  );
}

// Get a suite including parsed cases.
export function getTestCaseSuite(
  screenId: string,
  suiteId: string,
) {
  return request<TestSuitePreview>(
    `/api/screens/${screenId}/test-case-suites/${suiteId}`,
  );
}

// Confirm a pending suite.
export function confirmTestCaseSuite(
  screenId: string,
  suiteId: string,
) {
  return request<ConfirmSuiteResponse>(
    `/api/screens/${screenId}/test-case-suites/${suiteId}/confirm`,
    {
      method: "POST",
    },
  );
}

// Get persisted cases from the active suite.
export function getScreenTestCases(screenId: string) {
  return request<TestCasesResponse>(
    `/api/screens/${screenId}/test-cases`,
  );
}

// Generate AI suggestions for uncovered requirements.
export function generateTestSuggestions(screenId: string) {
  return request<GenerateSuggestionsResponse>(
    `/api/screens/${screenId}/test-suggestions/generate`,
    {
      method: "POST",
    },
  );
}

// Get suggestions, optionally filtered by status.
export function getTestSuggestions(
  screenId: string,
  status?: string,
) {
  const query = status
    ? `?status=${encodeURIComponent(status)}`
    : "";

  return request<SuggestionsResponse>(
    `/api/screens/${screenId}/test-suggestions${query}`,
  );
}

// Approve or reject an AI suggestion.
export function reviewTestSuggestion(
  suggestionId: string,
  decision: "approved" | "rejected",
) {
  return request<{
    status: string;
    suggestion_id: string;
    test_case_id?: string;
    traceability_id?: string;
    message?: string;
  }>(`/api/test-suggestions/${suggestionId}/review`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ decision }),
  });
}

// Generate AI execution plans for test steps.
export function generateExecutionPlans(
  screenId: string,
  options?: {
    limit?: number;
    regenerate?: boolean;
  },
) {
  const params = new URLSearchParams();

  if (options?.limit !== undefined) {
    params.set("limit", String(options.limit));
  }

  if (options?.regenerate !== undefined) {
    params.set("regenerate", String(options.regenerate));
  }

  const query = params.toString()
    ? `?${params.toString()}`
    : "";

  return request<{
    status: string;
    screen_id: string;
    suite_id: string;
    total_test_cases_processed: number;
    total_plans_generated: number;
    plans: Array<Record<string, unknown>>;
    errors: Array<Record<string, unknown>>;
    message: string;
  }>(
    `/api/screens/${screenId}/execution-plans/generate${query}`,
    {
      method: "POST",
    },
  );
}

// Fetch execution plans for a screen.
export function getExecutionPlans(screenId: string) {
  return request<ExecutionPlansResponse>(
    `/api/screens/${screenId}/execution-plans`,
  );
}

// Approve an execution plan.
export function approveExecutionPlan(
  screenId: string,
  planId: string,
) {
  return request<{
    status: string;
    plan_id: string;
    approved_at: string;
  }>(
    `/api/screens/${screenId}/execution-plans/${planId}/approve`,
    {
      method: "POST",
    },
  );
}