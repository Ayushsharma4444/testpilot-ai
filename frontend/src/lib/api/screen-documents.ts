import { apiUpload, apiRequest } from "./clients";

export interface UploadedDocument {
  id?: string;
  document_id?: string;
  suite_id?: string;
  status?: string;
  message?: string;
  filename?: string;
}

export function uploadDrPdf(
  screenId: string,
  file: File
) {
  const formData = new FormData();

  formData.append("file", file);

  return apiUpload<UploadedDocument>(
    `/api/screens/${screenId}/documents/dr`,
    formData
  );
}

export function uploadTestCasesExcel(
  screenId: string,
  file: File
) {
  const formData = new FormData();

  formData.append("file", file);

  return apiUpload<UploadedDocument>(
    `/api/screens/${screenId}/documents/test-cases`,
    formData
  );
}

export function understandDrDocument(
  documentId: string
) {
  return apiRequest<{
    status: string;
    requirements?: unknown[];
    total_requirements?: number;
  }>(
    `/api/screen-documents/${documentId}/understand`,
    {
      method: "POST",
    }
  );
}