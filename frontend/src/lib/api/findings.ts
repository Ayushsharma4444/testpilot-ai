

import type { Finding } from "@/features/dashboard/types";
import { apiRequest } from "./clients";

export interface FindingFilters {
  project_id?: string;
  severity?: string;
  category?: string;
  is_bug?: boolean;
}

export function getAllFindings(
  filters: FindingFilters = {}
) {

  const params = new URLSearchParams();

  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      params.set(key, String(value));
    }
  });

  const query = params.toString();

  return apiRequest<Finding[]>(
    `/api/findings${query ? `?${query}` : ""}`
  );
}

export function getRunFindings(runId: string) {
  return apiRequest<Finding[]>(
    `/api/runs/${runId}/findings`
  );
}