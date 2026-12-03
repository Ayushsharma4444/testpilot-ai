import { apiRequest } from "./clients";

export interface FunctionalCounts {
  total_test_cases: number;
  passed_test_cases: number;
  failed_test_cases: number;
  needs_review_test_cases: number;
  total_steps: number;
  passed_steps: number;
  failed_steps: number;
  needs_review_steps: number;
  skipped_steps: number;
}

export interface ScreenQARunResponse {
  status: string;
  message: string;
  execution_id: string;
  screen_id: string;
  screen_name: string;

  finding_summary?: Record<string, unknown>;

  visual: {
    status: string;
    verdict: string | null;
    summary: string | null;
    metrics: Record<string, unknown> | null;
    findings: unknown[];
  };

  functional: {
    status: string;
    counts: FunctionalCounts;
    test_case_results: unknown[];
  };
}

export interface ScreenQARunHistoryItem {
  execution_id: string;
  status: string;
  visual_status: string;
  visual_verdict: string | null;
  functional_status: string;
  passed_test_cases: number;
  failed_test_cases: number;
  visual_findings: number;
  started_at: string;
  completed_at: string | null;
}

export interface ScreenQARunHistory {
  screen_id: string;
  total_runs: number;
  runs: ScreenQARunHistoryItem[];
}

export function startScreenQARun(
  screenId: string,
  runtimeData: Record<string, string> = {},
) {
  return apiRequest<ScreenQARunResponse>(
    `/api/screens/${screenId}/qa-runs`,
    {
      method: "POST",
      body: JSON.stringify({
        runtime_data: runtimeData,
      }),
    },
  );
}

export function getScreenQARuns(screenId: string) {
  return apiRequest<ScreenQARunHistory>(
    `/api/screens/${screenId}/qa-runs`,
  );
}