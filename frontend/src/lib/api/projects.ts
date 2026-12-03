

import type { Project } from "@/features/dashboard/types";
import { apiRequest } from "./clients";

export interface CreateProjectPayload {
  name: string;
  description?: string;
  website_url?: string;
  figma_file_url?: string;
}

export function getProjects() {
  return apiRequest<Project[]>("/api/projects");
}

export function createProject(data: CreateProjectPayload) {
  return apiRequest<Project>(
    "/api/projects",
    {
      method: "POST",
      body: JSON.stringify(data),
    }
  );
}

export function updateProject(
  projectId: string,
  data: Partial<Project>
) {
  return apiRequest<Project>(
    `/api/projects/${projectId}`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    }
  );
}