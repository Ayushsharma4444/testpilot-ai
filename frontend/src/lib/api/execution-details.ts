import { apiRequest } from "./clients";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export interface ExecutionStepResult {
  id: string;

  test_case_id: string;
  traceability_id: string;
  scenario: string;
  dr_no: string;
  priority: string;
  severity: string;

  test_step_id: string;
  step_no: number;
  test_step: string;

  status: string;

  expected_result: string;
  actual_result: string | null;

  error_message: string | null;
  action_results: unknown;

  screenshot_path: string | null;
  duration_ms: number;

  started_at: string | null;
  completed_at: string | null;
}

export interface ExecutionDetail {
  execution_id: string;
  screen_id: string;
  suite_id: string;

  status: string;
  functional_status: string;
  visual_status: string;

  started_at: string | null;
  completed_at: string | null;

  browser: string;
  viewport: Record<string, number>;

  counts: {
    total_test_cases: number;
    passed_test_cases: number;
    failed_test_cases: number;
    needs_review_test_cases: number;

    total_steps: number;
    passed_steps: number;
    failed_steps: number;
    needs_review_steps: number;
    skipped_steps: number;
  };

  summary: Record<string, unknown> | null;
  error_message: string | null;

  visual: {
    status: string;
    verdict: string | null;
    summary: string | null;
    metrics: Record<string, unknown>;
    findings: unknown[];
    observations: unknown[];
  };

  step_results: ExecutionStepResult[];
}

export interface ScreenFinding {
  id: string;
  execution_id: string;

  category: "visual" | "functional";
  source: string;

  issue_class: string;
  title: string;
  description: string;

  dr_no: string | null;

  severity: string;
  priority: string;
  confidence: number | null;

  expected_result: string | null;
  actual_result: string | null;

  test_case_id: string | null;
  test_step_id: string | null;

  evidence: Record<string, unknown>;

  status: "needs_review" | "confirmed" | "rejected";
  triage_note: string | null;
}

export interface ExecutionFindingsResponse {
  execution_id: string;
  screen_id: string;
  total_findings: number;
  findings: ScreenFinding[];
}

export function getExecutionDetail(executionId: string) {
  return apiRequest<ExecutionDetail>(
    `/api/screen-executions/${executionId}`,
  );
}

export function getExecutionFindings(executionId: string) {
  return apiRequest<ExecutionFindingsResponse>(
    `/api/screen-executions/${executionId}/findings`,
  );
}

export function reviewFinding(
  findingId: string,
  decision: "confirmed" | "rejected" | "needs_review",
  note?: string,
) {
  return apiRequest<{
    status: string;
    finding: ScreenFinding;
  }>(
    `/api/screen-findings/${findingId}/review`,
    {
      method: "PATCH",
      body: JSON.stringify({
        decision,
        note: note ?? null,
      }),
    },
  );
}

export function getExecutionEvidenceUrl(
  executionId: string,
  kind: "figma" | "actual" | "diff" | "comparison",
) {
  return (
    `${API_BASE_URL}/api/screen-executions/` +
    `${executionId}/report/evidence/${kind}`
  );
}

export function getStepEvidenceUrl(
  executionId: string,
  stepResultId: string,
) {
  return (
    `${API_BASE_URL}/api/screen-executions/` +
    `${executionId}/report/evidence/steps/${stepResultId}`
  );
}