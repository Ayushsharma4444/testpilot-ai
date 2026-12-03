

import type { TestRun } from "@/features/dashboard/types";
import { apiRequest } from "./clients";

export function getProjectRuns(projectId: string) {
  return apiRequest<TestRun[]>(
    `/api/projects/${projectId}/runs`
  );
}

export function getAllTestRuns() {
  return apiRequest<TestRun[]>("/api/runs");
}

export function getTestRun(runId: string) {
  return apiRequest<TestRun>(
    `/api/runs/${runId}`
  );
}