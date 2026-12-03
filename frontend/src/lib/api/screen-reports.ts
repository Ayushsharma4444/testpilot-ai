import { apiRequest } from "./clients";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export interface ReportPreview {
  execution_id: string;
  test_run_id: string | null;

  project_name: string;
  screen_id: string;
  screen_name: string;

  execution_status: string;
  visual_status: string;
  visual_verdict: string | null;
  functional_status: string;

  metrics: Record<string, unknown>;

  counts: {
    requirements: number;
    test_case_steps: number;
    visual_findings: number;
    functional_findings: number;
    total_findings: number;
  };

  requirements: Array<{
    dr_no: string | null;
    title: string | null;
    requirement: string;
    acceptance_criteria: string | null;
  }>;

  test_cases: Array<{
    traceability_id: string;
    dr_no: string;
    scenario: string;
    step_no: number;
    test_step: string;
    expected_result: string;
    actual_result: string | null;
    status: string;
  }>;

  visual_findings: Array<{
    title: string;
    description: string;
    severity: string;
    review_status: string;
  }>;

  functional_findings: Array<{
    title: string;
    description: string;
    severity: string;
    review_status: string;
  }>;

  evidence: {
    figma_available: boolean;
    actual_available: boolean;
    diff_available: boolean;
    comparison_available: boolean;
  };

  report_download_url: string | null;
}

export interface GenerateReportResponse {
  execution_id: string;
  screen_id: string;
  screen_name: string;
  report_filename: string;
  file_size_bytes: number;
  status: string;
}

export function getScreenReportPreview(executionId: string) {
  return apiRequest<ReportPreview>(
    `/api/screen-executions/${executionId}/report/preview`,
  );
}

export function generateScreenReport(executionId: string) {
  return apiRequest<GenerateReportResponse>(
    `/api/screen-executions/${executionId}/report`,
    {
      method: "POST",
    },
  );
}

export function getScreenReportDownloadUrl(executionId: string) {
  return (
    `${API_BASE_URL}/api/screen-executions/` +
    `${executionId}/report/download`
  );
}