"use client";

import { AppLayout } from "@/components/layout/app-layout";

import { useDashboardData } from "../hooks/use-dashboard-data";

import { ProjectSelector } from "./project-selector";
import { DashboardMetrics } from "./dashboard-metrics";
import { RunHistory } from "./run-history";
import { RunMetrics } from "./run-metrics";
import { FindingsTable } from "./findings-table";


export function DashboardPage() {

  const {
    projects,
    runs,
    findings,

    selectedProjectId,
    setSelectedProjectId,

    selectedRunId,
    setSelectedRunId,

    loading,
    runsLoading,
    findingsLoading,

    error,

  } = useDashboardData();


  const selectedRun = runs.find(
    (run) => run.id === selectedRunId
  );


  return (
    <AppLayout
      title="QA Dashboard"
      description="Monitor your visual and functional testing."
    >

      <div className="space-y-7">

        {error && (

          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {error}
          </div>

        )}

        {loading ? (

          <div className="rounded-xl border bg-white p-10 text-center text-slate-500">
            Loading projects...
          </div>

        ) : projects.length === 0 ? (

          <div className="rounded-xl border bg-white p-10 text-center">
            <h3 className="font-semibold">
              No projects found
            </h3>

            <p className="mt-2 text-sm text-slate-500">
              Create your first project to start QA testing.
            </p>
          </div>

        ) : (

          <>

            <ProjectSelector
              projects={projects}
              selectedProjectId={selectedProjectId}
              onChange={setSelectedProjectId}
            />

            <DashboardMetrics
              runs={runs}
              findings={findings}
            />

            <RunHistory
              runs={runs}
              selectedRunId={selectedRunId}
              onSelect={setSelectedRunId}
            />

            {runsLoading ? (

              <div className="rounded-xl border bg-white p-8 text-center text-slate-500">
                Loading execution details...
              </div>

            ) : selectedRun ? (

              <>

                <RunMetrics run={selectedRun} />

                <FindingsTable
                  findings={findings}
                  loading={findingsLoading}
                />

              </>

            ) : null}

          </>

        )}

      </div>

    </AppLayout>
  );
}