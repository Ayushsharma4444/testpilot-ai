"use client";

import Image from "next/image";

import Link from "next/link";

import {
  useCallback,
  useEffect,
  useState,
} from "react";

import { AppLayout } from "@/components/layout/app-layout";

import { Badge } from "@/components/ui/badge";

import type { Project } from "@/features/dashboard/types";

import { getProjects } from "@/lib/api/projects";

import {
  getProjectScreens,
  getFigmaScreenshotUrl,
  syncProjectScreens,
  type ProjectScreen,
  type ProjectScreensResponse,
} from "@/lib/api/screens";


interface ProjectDetailPageProps {
  projectId: string;
}


export function ProjectDetailPage({
  projectId,
}: ProjectDetailPageProps) {

  const [project, setProject] = useState<Project | null>(null);

  const [screens, setScreens] = useState<ProjectScreen[]>([]);

  const [screenSummary, setScreenSummary] =
    useState<ProjectScreensResponse | null>(null);

  const [figmaUrl, setFigmaUrl] = useState("");

  const [loading, setLoading] = useState(true);

  const [syncing, setSyncing] = useState(false);

  const [showSyncForm, setShowSyncForm] = useState(false);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");


  const loadProjectData = useCallback(async () => {

    try {

      setLoading(true);

      setError("");

      const [projects, screenData] = await Promise.all([

        getProjects(),

        getProjectScreens(projectId),

      ]);

      const currentProject = projects.find(
        (item) => item.id === projectId
      );

      if (!currentProject) {
        throw new Error("Project not found.");
      }

      setProject(currentProject);

      setScreens(screenData.screens);

      setScreenSummary(screenData);

      setFigmaUrl(currentProject.figma_file_url || "");

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Unable to load project."
      );

    } finally {

      setLoading(false);

    }

  }, [projectId]);


  useEffect(() => {
    void loadProjectData();
  }, [loadProjectData]);


  async function handleSyncFigma() {

    if (!figmaUrl.trim()) {

      setError("Enter a valid Figma file URL.");

      return;
    }

    try {

      setSyncing(true);

      setError("");

      setSuccess("");

      const result = await syncProjectScreens(
        projectId,
        figmaUrl.trim()
      );

      setSuccess(
        `${result.total_screens_found} screens found. ` +
        `${result.created} created and ${result.updated} updated.`
      );

      setShowSyncForm(false);

      await loadProjectData();

    } catch (err) {

      setError(
        err instanceof Error
          ? err.message
          : "Unable to sync Figma screens."
      );

    } finally {

      setSyncing(false);

    }

  }


  if (loading) {

    return (
      <AppLayout
        title="Project"
        description="Loading project details..."
      >
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading project...
        </div>
      </AppLayout>
    );

  }


  if (!project) {

    return (
      <AppLayout
        title="Project Not Found"
        description="Unable to open this project."
      >
        <div className="rounded-xl border border-rose-200 bg-white p-8">
          <p className="text-sm text-rose-600">
            {error || "Project not found."}
          </p>

          <Link
            href="/projects"
            className="mt-5 inline-block text-sm font-semibold text-indigo-600"
          >
            ← Back to Projects
          </Link>
        </div>
      </AppLayout>
    );

  }


  return (

    <AppLayout
      title={project.name}
      description="Manage Figma screens and screen-level QA configuration."
    >

      <div className="space-y-7">

        {/* Breadcrumb */}

        <div>
          <Link
            href="/projects"
            className="text-sm font-semibold text-indigo-600 hover:text-indigo-800"
          >
            ← All Projects
          </Link>
        </div>


        {/* Project Overview */}

        <section className="rounded-xl border border-slate-200 bg-white p-6">

          <div className="flex flex-wrap items-start justify-between gap-5">

            <div>

              <div className="flex flex-wrap items-center gap-3">

                <h2 className="text-xl font-bold text-slate-900">
                  {project.name}
                </h2>

                <Badge
                  value={
                    project.is_active
                      ? "Active"
                      : "Archived"
                  }
                />

              </div>

              <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">
                {project.description ||
                  "No project description available."}
              </p>

            </div>

            <button
              type="button"
              onClick={() => setShowSyncForm((value) => !value)}
              className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              {showSyncForm
                ? "Close"
                : "↻ Sync Figma Screens"}
            </button>

          </div>


          <div className="mt-6 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2">

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Application URL
              </p>

              <p className="mt-2 break-all text-sm font-medium text-slate-700">
                {project.website_url || "Not configured"}
              </p>
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Figma File
              </p>

              {project.figma_file_url ? (
                <a
                  href={project.figma_file_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-2 block break-all text-sm font-medium text-indigo-600 hover:underline"
                >
                  Open Figma File ↗
                </a>
              ) : (
                <p className="mt-2 text-sm text-slate-500">
                  Not connected
                </p>
              )}
            </div>

          </div>

        </section>


        {/* Figma Sync Form */}

        {showSyncForm && (

          <section className="rounded-xl border border-indigo-200 bg-white p-6">

            <h3 className="font-bold text-slate-900">
              Connect Figma
            </h3>

            <p className="mt-1 text-sm text-slate-500">
              Paste the Figma file URL to import eligible frames as project screens.
            </p>

            <div className="mt-5 flex flex-col gap-3 sm:flex-row">

              <input
                type="url"
                value={figmaUrl}
                onChange={(event) =>
                  setFigmaUrl(event.target.value)
                }
                placeholder="https://www.figma.com/design/..."
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />

              <button
                type="button"
                onClick={handleSyncFigma}
                disabled={syncing}
                className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {syncing
                  ? "Syncing..."
                  : "Sync Screens"}
              </button>

            </div>

          </section>

        )}


        {/* Feedback */}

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


        {/* Screen Summary */}

        <section>

          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">

            <div>

              <h3 className="text-lg font-bold text-slate-900">
                Figma Screens
              </h3>

              <p className="mt-1 text-sm text-slate-500">
                Every imported frame is managed as an independent testing screen.
              </p>

            </div>

            <div className="flex gap-3">

              <div className="rounded-lg border border-slate-200 bg-white px-4 py-2">
                <span className="text-xs text-slate-500">
                  Total
                </span>

                <p className="mt-1 text-lg font-bold text-slate-900">
                  {screenSummary?.total_screens ?? 0}
                </p>
              </div>

              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2">
                <span className="text-xs text-emerald-700">
                  Configured
                </span>

                <p className="mt-1 text-lg font-bold text-emerald-800">
                  {screenSummary?.configured_screens ?? 0}
                </p>
              </div>

            </div>

          </div>


          {screens.length === 0 ? (

            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">

              <div className="text-3xl text-slate-300">
                ◫
              </div>

              <h4 className="mt-4 font-bold text-slate-800">
                No screens imported yet
              </h4>

              <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
                Connect your Figma file and sync screens. Each screen will then have its own route, requirements and test case documents.
              </p>

              <button
                type="button"
                onClick={() => setShowSyncForm(true)}
                className="mt-5 rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Connect Figma
              </button>

            </div>

          ) : (

            <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">

              {screens.map((screen) => (

                <article
                  key={screen.id}
                  className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition hover:border-indigo-200 hover:shadow-md"
                >

                  {/* Figma Preview */}

                  <div className="relative aspect-[16/10] overflow-hidden bg-slate-100">

                    <Image
                      src={getFigmaScreenshotUrl(screen.id)}
                      alt={`${screen.screen_name} Figma reference`}
                      width={800}
                      height={500}
                      unoptimized
                      className="h-full w-full object-cover object-top"
                    />

                  </div>


                  <div className="space-y-4 p-5">

                    <div className="flex items-start justify-between gap-3">

                      <div className="min-w-0">

                        <h4 className="truncate font-bold text-slate-900">
                          {screen.screen_name}
                        </h4>

                        <p className="mt-1 truncate text-xs text-slate-500">
                          {screen.figma_page_name || "Figma Page"}
                        </p>

                      </div>

                      <Badge
                        value={
                          screen.is_enabled
                            ? "Active"
                            : "Disabled"
                        }
                      />

                    </div>


                    {/* Route */}

                    <div className="rounded-lg bg-slate-50 p-3">

                      <p className="text-xs font-semibold text-slate-400">
                        APPLICATION ROUTE
                      </p>

                      <p className="mt-1 truncate font-mono text-sm text-slate-700">
                        {screen.app_route || "Not mapped"}
                      </p>

                    </div>


                    {/* Documents */}

                    <div className="space-y-2">

                      <div className="flex items-center justify-between gap-2 text-xs">

                        <span className="font-medium text-slate-600">
                          DR PDF
                        </span>

                        <Badge
                          value={screen.documents.dr_pdf.status}
                        />

                      </div>

                      <div className="flex items-center justify-between gap-2 text-xs">

                        <span className="font-medium text-slate-600">
                          Test Cases Excel
                        </span>

                        <Badge
                          value={
                            screen.documents.test_cases_xlsx.status
                          }
                        />

                      </div>

                    </div>


                    {/* <div className="flex items-center justify-between border-t border-slate-100 pt-4">

                      <span className="text-xs text-slate-400">
                        {screen.configuration_complete
                          ? "Configuration complete"
                          : "Setup required"}
                      </span>

                      <span className="text-xs font-semibold text-indigo-600">
                        Screen details →
                      </span>

                    </div> */}
                    <div className="flex items-center justify-between border-t border-slate-100 pt-4">

                            <span className="text-xs text-slate-400">
                                {screen.configuration_complete
                                ? "Configuration complete"
                                : "Setup required"}
                            </span>

                            <Link
                                href={`/projects/${projectId}/screens/${screen.id}`}
                                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                            >
                                Configure Screen →
                            </Link>

                    </div>
                    
                  </div>

                </article>

              ))}

            </div>

          )}

        </section>

      </div>

    </AppLayout>

  );

}