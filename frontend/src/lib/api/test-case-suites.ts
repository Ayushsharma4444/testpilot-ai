import type {
  Project,
  TestCaseSuitePreview,
  ConfirmSuiteResponse,
} from "@/types/test-cases";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.json().catch(() => null);

    const detail = payload?.detail;

    const message =
      typeof detail === "string"
        ? detail
        : detail
          ? JSON.stringify(detail)
          : `Request failed: ${response.status}`;

    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export async function getProjects(): Promise<Project[]> {
  const response = await fetch(`${API_BASE_URL}/api/projects`);

  const result = await handleResponse<
    Project[] | { items?: Project[]; projects?: Project[]; data?: Project[] }
  >(response);

  if (Array.isArray(result)) {
    return result;
  }

  return result.items ?? result.projects ?? result.data ?? [];
}

export async function downloadTestCaseTemplate(): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/test-case-template`);

  if (!response.ok) {
    throw new Error("Unable to download Excel template.");
  }

  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);

  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "testpilot_test_case_template.xlsx";

  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  window.URL.revokeObjectURL(url);
}

export async function uploadTestCaseExcel(
  projectId: string,
  file: File
): Promise<TestCaseSuitePreview> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(
    `${API_BASE_URL}/api/projects/${projectId}/test-case-suites/preview`,
    {
      method: "POST",
      body: formData,
    }
  );

  return handleResponse<TestCaseSuitePreview>(response);
}

export async function confirmTestCaseSuite(
  suiteId: string
): Promise<ConfirmSuiteResponse> {
  const response = await fetch(
    `${API_BASE_URL}/api/test-case-suites/${suiteId}/confirm`,
    {
      method: "POST",
    }
  );

  return handleResponse<ConfirmSuiteResponse>(response);
}