const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8000";

export interface ScreenDocument {
  id: string;
  screen_id: string;
  document_type: string;
  filename: string;
  status: string;
  version: number;
  file_size_bytes: number;
  page_count: number;
  text_char_count: number;
  dr_reference_count: number;
  created_at: string;
}

export interface DocumentsResponse {
  screen_id: string;
  total_documents: number;
  documents: ScreenDocument[];
}

export interface Requirement {
  id: string;
  dr_no: string | null;
  title: string | null;
  requirement_text: string;
  requirement_type: string;
  acceptance_criteria: string | null;
  preconditions: string[];
  positive_scenarios: string[];
  negative_scenarios: string[];
  test_implications: string[];
  ambiguities: string[];
  source_pages: number[];
  source_excerpt: string | null;
  confidence: number | null;
  is_active: boolean;
}

export interface RequirementsResponse {
  screen_id: string;
  total_requirements: number;
  requirements: Requirement[];
}

export interface DocumentPreview {
  document_id: string;
  screen_id: string;
  filename: string;
  status: string;
  page_number: number;
  total_pages: number;
  page_text: string;
  dr_reference_candidates: Array<Record<string, unknown>>;
  warnings: string[];
}

export interface UnderstandDrResponse {
  status: string;
  document_id: string;
  screen_id: string;
  document_summary: string;
  total_requirements: number;
  referenced_requirements: number;
  unreferenced_requirements: number;
  ambiguities: string[];
  warnings: string[];
  requirement_ids: string[];
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    cache: "no-store",
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const message =
      data?.detail ??
      data?.message ??
      `Request failed with status ${response.status}`;

    throw new Error(
      typeof message === "string"
        ? message
        : JSON.stringify(message),
    );
  }

  return data as T;
}

export async function uploadDrPdf(
  screenId: string,
  file: File,
) {
  const formData = new FormData();
  formData.append("file", file);

  return apiFetch<{
    status: string;
    duplicate: boolean;
    message: string;
    document: ScreenDocument;
    warnings?: string[];
  }>(`/api/screens/${screenId}/documents/dr`, {
    method: "POST",
    body: formData,
  });
}

export function getScreenDocuments(
  screenId: string,
) {
  return apiFetch<DocumentsResponse>(
    `/api/screens/${screenId}/documents`,
  );
}

export function getDocumentPreview(
  documentId: string,
  page = 1,
) {
  return apiFetch<DocumentPreview>(
    `/api/screen-documents/${documentId}/preview?page=${page}`,
  );
}

export function understandDrDocument(
  documentId: string,
) {
  return apiFetch<UnderstandDrResponse>(
    `/api/screen-documents/${documentId}/understand`,
    {
      method: "POST",
    },
  );
}

export function getScreenRequirements(
  screenId: string,
) {
  return apiFetch<RequirementsResponse>(
    `/api/screens/${screenId}/requirements`,
  );
}