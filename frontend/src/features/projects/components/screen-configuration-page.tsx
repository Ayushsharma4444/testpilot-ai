"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { AppLayout } from "@/components/layout/app-layout";
import { Badge } from "@/components/ui/badge";

import {
  getScreenDetails,
  updateScreenConfiguration,
  getFigmaScreenshotUrl,
  type ProjectScreen,
} from "@/lib/api/screens";

import {
  uploadDrPdf,
  uploadTestCasesExcel,
  understandDrDocument,
} from "@/lib/api/screen-documents";
import ScreenReviewPanel from "@/features/screens/components/screen-review-panel";
import ScreenQARunPanel from "@/features/screens/components/screen-qa-run-panel";

interface Props {
  projectId: string;
  screenId: string;
}

function DocumentCard({
  title,
  description,
  accept,
  filename,
  status,
  selectedFile,
  onFileChange,
  onUpload,
  uploading,
}: {
  title: string;
  description: string;
  accept: string;
  filename: string | null;
  status: string;
  selectedFile: File | null;
  onFileChange: (file: File | null) => void;
  onUpload: () => void;
  uploading: boolean;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">

      <div className="flex flex-wrap items-start justify-between gap-3">

        <div>
          <h3 className="font-bold text-slate-900">
            {title}
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {description}
          </p>
        </div>

        <Badge value={status} />

      </div>

      <div className="mt-5 rounded-lg border border-dashed border-slate-300 bg-slate-50 p-5">

        <input
          type="file"
          accept={accept}
          onChange={(event) => {
            onFileChange(event.target.files?.[0] || null);
          }}
          className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700 hover:file:bg-indigo-100"
        />

        {selectedFile && (
          <p className="mt-3 break-all text-xs text-slate-600">
            Selected: {selectedFile.name}
          </p>
        )}

        {filename && (
          <p className="mt-3 break-all text-xs text-emerald-700">
            Current file: {filename}
          </p>
        )}

      </div>

      <button
        type="button"
        onClick={onUpload}
        disabled={!selectedFile || uploading}
        className="mt-4 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {uploading ? "Uploading..." : "Upload Document"}
      </button>

    </div>
  );
}

export function ScreenConfigurationPage({
  projectId,
  screenId,
}: Props) {

  const [screen, setScreen] = useState<ProjectScreen | null>(null);

  const [route, setRoute] = useState("");

  const [width, setWidth] = useState(1440);

  const [height, setHeight] = useState(900);

  const [enabled, setEnabled] = useState(true);

  const [drFile, setDrFile] = useState<File | null>(null);

  const [testCaseFile, setTestCaseFile] = useState<File | null>(null);

  const [loading, setLoading] = useState(true);

  const [saving, setSaving] = useState(false);

  const [uploadingDr, setUploadingDr] = useState(false);

  const [uploadingTests, setUploadingTests] = useState(false);

  const [analyzingDr, setAnalyzingDr] = useState(false);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");

  const loadScreen = useCallback(async () => {
    try {
      setLoading(true);
      setError("");

      const data = await getScreenDetails(screenId);

      setScreen(data);

      setRoute(data.app_route || "");

      setWidth(data.viewport.width || 1440);

      setHeight(data.viewport.height || 900);

      setEnabled(data.is_enabled);

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load screen."
      );
    } finally {
      setLoading(false);
    }
  }, [screenId]);

  useEffect(() => {
    void loadScreen();
  }, [loadScreen]);

  async function handleSaveConfiguration() {
    try {
      setSaving(true);
      setError("");
      setSuccess("");

      await updateScreenConfiguration(screenId, {
        app_route: route.trim() || null,
        is_enabled: enabled,
        viewport_width: width,
        viewport_height: height,
      });

      setSuccess("Screen configuration saved successfully.");

      await loadScreen();

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to save configuration."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleDrUpload() {
    if (!drFile) return;

    try {
      setUploadingDr(true);
      setError("");
      setSuccess("");

      const result = await uploadDrPdf(screenId, drFile);

      setSuccess(
        result.message || "DR PDF uploaded successfully."
      );

      setDrFile(null);

      await loadScreen();

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "DR PDF upload failed."
      );
    } finally {
      setUploadingDr(false);
    }
  }

  async function handleTestCasesUpload() {
    if (!testCaseFile) return;

    try {
      setUploadingTests(true);
      setError("");
      setSuccess("");

      const result = await uploadTestCasesExcel(
        screenId,
        testCaseFile
      );

      setSuccess(
        result.message ||
        "Test Cases Excel uploaded. Review and confirm the imported cases next."
      );

      setTestCaseFile(null);

      await loadScreen();

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Test Cases upload failed."
      );
    } finally {
      setUploadingTests(false);
    }
  }

  async function handleUnderstandDr() {
    const documentId = screen?.documents.dr_pdf.id;

    if (!documentId) {
      setError("DR document ID is unavailable. Refresh the screen.");
      return;
    }

    try {
      setAnalyzingDr(true);
      setError("");
      setSuccess("");

      const result = await understandDrDocument(documentId);

      setSuccess(
        `DR analysis completed. ${
          result.total_requirements ?? result.requirements?.length ?? ""
        } requirements processed.`
      );

      await loadScreen();

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "DR analysis failed."
      );
    } finally {
      setAnalyzingDr(false);
    }
  }

  if (loading) {
    return (
      <AppLayout
        title="Screen Configuration"
        description="Loading screen..."
      >
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading screen configuration...
        </div>
      </AppLayout>
    );
  }

  if (!screen) {
    return (
      <AppLayout
        title="Screen Not Found"
        description="Unable to load this screen."
      >
        <p className="text-sm text-rose-600">
          {error || "Screen not found."}
        </p>
      </AppLayout>
    );
  }

  return (
    <AppLayout
      title={screen.screen_name}
      description="Configure route, requirements and functional test cases."
    >
      <div className="mx-auto max-w-5xl space-y-7">

        <Link
          href={`/projects/${projectId}`}
          className="text-sm font-semibold text-indigo-600 hover:text-indigo-800"
        >
          ← Back to Project Screens
        </Link>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"
          >
            {error}
          </div>
        )}

        {success && (
          <div
            role="status"
            className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700"
          >
            {success}
          </div>
        )}

        {/* Screen Reference */}

        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white">

          <div className="flex items-center justify-between border-b border-slate-100 p-5">
            <div>
              <h3 className="font-bold text-slate-900">
                Figma Reference
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                {screen.figma_page_name} · {screen.figma_node_id}
              </p>
            </div>

            <Badge value={enabled ? "Active" : "Disabled"} />
          </div>

          {screen.figma_screenshot_path ? (
            <div className="bg-slate-50 p-4">
              {/* Backend serves this image through the screenshot API. */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={getFigmaScreenshotUrl(screen.id)}
                alt={`${screen.screen_name} Figma reference`}
                className="mx-auto max-h-[520px] w-full rounded-lg object-contain"
              />
            </div>
          ) : (
            <div className="p-10 text-center text-sm text-slate-500">
              Figma screenshot is unavailable.
            </div>
          )}

        </section>

        {/* Application Configuration */}

        <section className="rounded-xl border border-slate-200 bg-white p-6">

          <h3 className="font-bold text-slate-900">
            Application Configuration
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            Map this Figma screen to its application route.
          </p>

          <div className="mt-5 grid gap-5 sm:grid-cols-2">

            <div className="sm:col-span-2">
              <label className="mb-2 block text-sm font-semibold text-slate-700">
                Application Route
              </label>

              <input
                type="text"
                value={route}
                onChange={(event) => setRoute(event.target.value)}
                placeholder="/dashboard"
                className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

              <p className="mt-1 text-xs text-slate-400">
                Example: /dashboard, /login, /settings
              </p>
            </div>

            <div>
              <label className="mb-2 block text-sm font-semibold text-slate-700">
                Viewport Width
              </label>

              <input
                type="number"
                min={320}
                value={width}
                onChange={(event) => setWidth(Number(event.target.value))}
                className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-semibold text-slate-700">
                Viewport Height
              </label>

              <input
                type="number"
                min={320}
                value={height}
                onChange={(event) => setHeight(Number(event.target.value))}
                className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
              />
            </div>

          </div>

          <label className="mt-5 flex items-center gap-3 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={enabled}
              onChange={(event) => setEnabled(event.target.checked)}
              className="h-4 w-4 accent-indigo-600"
            />

            Include this screen in project QA runs.
          </label>

          <button
            type="button"
            onClick={handleSaveConfiguration}
            disabled={saving}
            className="mt-6 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save Configuration"}
          </button>

        </section>

        {/* DR Document */}

        <DocumentCard
          title="Design Requirements Document"
          description="Upload the DR PDF containing requirements and acceptance criteria for this screen."
          accept=".pdf,application/pdf"
          filename={screen.documents.dr_pdf.filename}
          status={screen.documents.dr_pdf.status}
          selectedFile={drFile}
          onFileChange={setDrFile}
          onUpload={handleDrUpload}
          uploading={uploadingDr}
        />

        {screen.documents.dr_pdf.uploaded && (
          <section className="rounded-xl border border-indigo-100 bg-indigo-50 p-5">

            <h3 className="font-semibold text-indigo-900">
              Understand DR Requirements
            </h3>

            <p className="mt-1 text-sm text-indigo-800">
              Extract requirements, business rules and acceptance criteria from the uploaded PDF.
            </p>

            <button
              type="button"
              onClick={handleUnderstandDr}
              disabled={
                analyzingDr ||
                !screen.documents.dr_pdf.id
              }
              className="mt-4 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {analyzingDr
                ? "Analyzing Requirements..."
                : "Analyze DR Document"}
            </button>

          </section>
        )}

        {/* Test Case Document */}

        <DocumentCard
          title="Functional Test Cases"
          description="Upload the Excel workbook containing test scenarios, steps, expected results and DR references."
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          filename={screen.documents.test_cases_xlsx.filename}
          status={screen.documents.test_cases_xlsx.status}
          selectedFile={testCaseFile}
          onFileChange={setTestCaseFile}
          onUpload={handleTestCasesUpload}
          uploading={uploadingTests}
        />

        {/* Configuration status */}

        <section className="rounded-xl border border-slate-200 bg-white p-6">

          <h3 className="font-bold text-slate-900">
            Screen Readiness
          </h3>

          <div className="mt-4 space-y-3">

            {[
              {
                label: "Application route mapped",
                done: Boolean(screen.app_route),
              },
              {
                label: "DR PDF uploaded and processed",
                done: screen.documents.dr_pdf.status === "processed",
              },
              {
                label: "Test Cases Excel processed",
                done: screen.documents.test_cases_xlsx.status === "processed",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="flex items-center justify-between gap-4 text-sm"
              >
                <span className="text-slate-600">
                  {item.label}
                </span>

                <Badge
                  value={item.done ? "Completed" : "Pending"}
                />
              </div>
            ))}

          </div>

          <div className="mt-5 border-t border-slate-100 pt-4">

            <p className="text-sm font-semibold text-slate-800">
              {screen.configuration_complete
                ? "Screen configuration complete."
                : "Complete the pending setup before starting QA."}
            </p>

          </div>

        </section>

        <ScreenReviewPanel screenId={screenId} />
        <ScreenQARunPanel screenId={screenId} />
        
      </div>
    </AppLayout>
  );
}