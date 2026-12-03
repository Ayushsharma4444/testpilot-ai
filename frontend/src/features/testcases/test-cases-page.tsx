"use client";

import TestCaseUploadPanel from "./components/test-case-upload-panel";
import TestCasePreviewPanel from "./components/test-case-preview-panel";

import { useTestCaseUpload } from "./hooks/use-test-case-upload";

export default function TestCasesPage() {
  const {
    projects,
    projectId,
    setProjectId,

    file,
    selectFile,
    preview,

    loadingProjects,
    uploading,
    confirming,

    error,
    success,

    downloadTemplate,
    uploadForPreview,
    confirmAndSave,
  } = useTestCaseUpload();

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
          Test Case Management
        </h1>

        <p className="mt-2 text-sm text-gray-500">
          Import, validate and manage your project test cases.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
          {error}
        </div>
      )}

      {success && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700 dark:border-green-900 dark:bg-green-950 dark:text-green-300">
          {success}
        </div>
      )}

      <TestCaseUploadPanel
        projects={projects}
        projectId={projectId}
        setProjectId={setProjectId}
        file={file}
        selectFile={selectFile}
        loadingProjects={loadingProjects}
        uploading={uploading}
        downloadTemplate={downloadTemplate}
        uploadForPreview={uploadForPreview}
      />

      {preview && (
        <TestCasePreviewPanel
          preview={preview}
          confirming={confirming}
          confirmAndSave={confirmAndSave}
        />
      )}
    </div>
  );
}