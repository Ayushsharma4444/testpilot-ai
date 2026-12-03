"use client";

import type { Project } from "@/types/test-cases";

interface Props {
  projects: Project[];
  projectId: string;
  setProjectId: (id: string) => void;

  file: File | null;
  selectFile: (file: File | null) => void;

  loadingProjects: boolean;
  uploading: boolean;

  downloadTemplate: () => void;
  uploadForPreview: () => void;
}

export default function TestCaseUploadPanel({
  projects,
  projectId,
  setProjectId,
  file,
  selectFile,
  loadingProjects,
  uploading,
  downloadTemplate,
  uploadForPreview,
}: Props) {
  return (
    <section className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm dark:border-gray-800 dark:bg-gray-900">
      <div className="mb-6">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
          Upload Test Cases
        </h2>

        <p className="mt-1 text-sm text-gray-500">
          Upload your Excel workbook to import test scenarios and test steps.
        </p>
      </div>

      <div className="space-y-5">
        <div>
          <label className="mb-2 block text-sm font-medium text-gray-700 dark:text-gray-300">
            Select Project
          </label>

          <select
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            disabled={loadingProjects || projects.length === 0}
            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-indigo-500 dark:border-gray-700 dark:bg-gray-800 dark:text-white"
          >
            {loadingProjects && <option>Loading projects...</option>}

            {!loadingProjects && projects.length === 0 && (
              <option value="">No projects available</option>
            )}

            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name || project.project_name || project.id}
              </option>
            ))}
          </select>
        </div>

        <div className="rounded-xl border-2 border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <div className="text-3xl">📄</div>

          <h3 className="mt-3 font-medium text-gray-900 dark:text-white">
            Select Excel Workbook
          </h3>

          <p className="mt-1 text-sm text-gray-500">
            Only .xlsx files, maximum 10 MB.
          </p>

          <input
            type="file"
            accept=".xlsx"
            onChange={(e) => selectFile(e.target.files?.[0] ?? null)}
            className="mx-auto mt-5 block max-w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:font-medium file:text-indigo-700 hover:file:bg-indigo-100 dark:text-gray-300"
          />

          {file && (
            <div className="mt-4 text-sm text-green-600">
              Selected: {file.name}
            </div>
          )}
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={downloadTemplate}
            type="button"
            className="rounded-lg border border-gray-300 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-700 dark:text-gray-200 dark:hover:bg-gray-800"
          >
            Download Excel Template
          </button>

          <button
            onClick={uploadForPreview}
            type="button"
            disabled={!file || !projectId || uploading}
            className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {uploading ? "Validating Excel..." : "Upload & Preview"}
          </button>
        </div>
      </div>
    </section>
  );
}