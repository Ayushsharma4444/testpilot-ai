import { apiRequest } from "./clients";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export interface ScreenDocumentStatus {
  id: string | null;
  uploaded: boolean;
  filename: string | null;
  status: string;
}

export interface ProjectScreen {
  id: string;

  screen_name: string;

  figma_page_name: string | null;

  figma_node_id: string;

  figma_screenshot_path: string | null;

  app_route: string | null;

  viewport: {
    width: number | null;
    height: number | null;
  };

  is_enabled: boolean;

  documents: {
    dr_pdf: ScreenDocumentStatus;
    test_cases_xlsx: ScreenDocumentStatus;
  };

  configuration_complete: boolean;
}

export interface ProjectScreensResponse {
  project_id: string;

  total_screens: number;

  configured_screens: number;

  screens: ProjectScreen[];
}

export interface FigmaSyncResponse {
  status: string;

  project_id: string;

  figma_file_name: string;

  figma_version: string;

  total_screens_found: number;

  created: number;

  updated: number;

  warnings: string[];

  screens: unknown[];
}

export function getProjectScreens(projectId: string) {
  return apiRequest<ProjectScreensResponse>(
    `/api/projects/${projectId}/screens`
  );
}

export function syncProjectScreens(
  projectId: string,
  figmaUrl: string
) {
  return apiRequest<FigmaSyncResponse>(
    `/api/projects/${projectId}/screens/sync`,
    {
      method: "POST",
      body: JSON.stringify({
        figma_url: figmaUrl,
      }),
    }
  );
}

export function getFigmaScreenshotUrl(
  screenId: string
) {
  return (
    `${API_BASE_URL}/api/screens/` +
    `${screenId}/figma-screenshot`
  );
}

export interface ScreenConfigurationPayload {
  app_route: string | null;
  is_enabled: boolean;
  viewport_width: number | null;
  viewport_height: number | null;
}

export function getScreenDetails(screenId: string) {
  return apiRequest<ProjectScreen>(
    `/api/screens/${screenId}`
  );
}

export function updateScreenConfiguration(
  screenId: string,
  payload: ScreenConfigurationPayload
) {
  return apiRequest<{
    status: string;
    screen_id: string;
    app_route: string | null;
    is_enabled: boolean;
  }>(
    `/api/screens/${screenId}/configuration`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}