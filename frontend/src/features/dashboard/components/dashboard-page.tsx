"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

import { AppLayout } from "@/components/layout/app-layout";
import { MetricCard } from "@/components/ui/metric-card";
import { Badge } from "@/components/ui/badge";

import { getProjects } from "@/lib/api/projects";
import { getAllTestRuns } from "@/lib/api/test-runs";
import { getAllFindings } from "@/lib/api/findings";

import type {
  DashboardData,
  Project,
  TestRun,
  Finding,
} from "@/features/dashboard/types";

type LoadStatus = "loading" | "ready" | "error";

const initialData: DashboardData = {
  projects: [],
  runs: [],
  findings: [],
};

function formatDate(value?: string | null) {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatNumber(value: number) {
  return new Intl.NumberFormat("en-IN").format(value);
}

function getPercentage(value: number, total: number) {
  if (!total) return 0;
  return Math.round((value / total) * 100);
}

function SectionHeading({
  title,
  description,
  href,
  linkText,
}: {
  title: string;
  description: string;
  href?: string;
  linkText?: string;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 className="text-base font-bold text-slate-900">
          {title}
        </h3>

        <p className="mt-1 text-sm text-slate-500">
          {description}
        </p>
      </div>

      {href && (
        <Link
          href={href}
          className="text-sm font-semibold text-indigo-600 hover:text-indigo-800"
        >
          {linkText || "View all"} →
        </Link>
      )}
    </div>
  );
}

function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex min-h-40 flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center">
      <span className="text-2xl text-slate-300">◇</span>

      <p className="mt-3 text-sm font-semibold text-slate-700">
        {title}
      </p>

      <p className="mt-1 max-w-sm text-xs leading-5 text-slate-500">
        {description}
      </p>
    </div>
  );
}

function DashboardLoading() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="h-28 rounded-xl bg-slate-200" />

      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {[1, 2, 3, 4].map((item) => (
          <div
            key={item}
            className="h-32 rounded-xl bg-slate-200"
          />
        ))}
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <div className="h-72 rounded-xl bg-slate-200" />
        <div className="h-72 rounded-xl bg-slate-200" />
      </div>
    </div>
  );
}

export function DashboardPage() {
  const [data, setData] = useState<DashboardData>(initialData);

  const [status, setStatus] = useState<LoadStatus>("loading");

  const [errors, setErrors] = useState<string[]>([]);

  const [refreshing, setRefreshing] = useState(false);

  const loadDashboard = useCallback(async () => {
    setRefreshing(true);

    const results = await Promise.allSettled([
      getProjects(),
      getAllTestRuns(),
      getAllFindings(),
    ]);

    const nextErrors: string[] = [];

    const projects: Project[] =
      results[0].status === "fulfilled"
        ? results[0].value
        : [];

    const runs: TestRun[] =
      results[1].status === "fulfilled"
        ? results[1].value
        : [];

    const findings: Finding[] =
      results[2].status === "fulfilled"
        ? results[2].value
        : [];

    if (results[0].status === "rejected") {
      nextErrors.push("Projects could not be loaded.");
    }

    if (results[1].status === "rejected") {
      nextErrors.push("Test executions could not be loaded.");
    }

    if (results[2].status === "rejected") {
      nextErrors.push("Findings could not be loaded.");
    }

    setData({
      projects,
      runs,
      findings,
    });

    setErrors(nextErrors);

    setStatus(
      nextErrors.length === 3
        ? "error"
        : "ready"
    );

    setRefreshing(false);
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const metrics = useMemo(() => {
    const activeProjects = data.projects.filter(
      (project) => project.is_active
    ).length;

    const passedTests = data.runs.reduce(
      (total, run) => total + run.functional_passed,
      0
    );

    const failedTests = data.runs.reduce(
      (total, run) => total + run.functional_failed,
      0
    );

    const bugCandidates = data.findings.filter(
      (finding) => finding.is_bug
    ).length;

    const needsReview = data.findings.filter(
      (finding) =>
        finding.classification_status.toLowerCase() ===
        "needs_review"
    ).length;

    const completedRuns = data.runs.filter(
      (run) =>
        run.status === "completed" ||
        run.status === "completed_with_errors"
    ).length;

    return {
      activeProjects,
      passedTests,
      failedTests,
      bugCandidates,
      needsReview,
      completedRuns,
    };
  }, [data]);

  const recentRuns = useMemo(() => {
    return [...data.runs]
      .sort(
        (a, b) =>
          new Date(b.created_at).getTime() -
          new Date(a.created_at).getTime()
      )
      .slice(0, 6);
  }, [data.runs]);

//   const recentFindings = useMemo(() => {
//     return [...data.findings]
//       .sort(
//         (a, b) =>
//           new Date(b.test_run_id).getTime() -
//           new Date(a.test_run_id).getTime()
//       )
//       .slice(0, 6);
//   }, [data.findings]);
const recentFindings = useMemo(() => {
  return data.findings.slice(0, 6);
}, [data.findings]);

  const projectMap = useMemo(() => {
    return new Map(
      data.projects.map((project) => [
        project.id,
        project.name,
      ])
    );
  }, [data.projects]);

  const runStats = [
    {
      label: "Completed",
      value: data.runs.filter(
        (run) => run.status === "completed"
      ).length,
      color: "bg-emerald-500",
    },
    {
      label: "Running",
      value: data.runs.filter(
        (run) =>
          run.status === "running" ||
          run.status === "queued"
      ).length,
      color: "bg-blue-500",
    },
    {
      label: "Failed",
      value: data.runs.filter(
        (run) => run.status === "failed"
      ).length,
      color: "bg-rose-500",
    },
    {
      label: "With Errors",
      value: data.runs.filter(
        (run) => run.status === "completed_with_errors"
      ).length,
      color: "bg-amber-500",
    },
  ];

  const totalRunCount = data.runs.length;

  if (status === "loading") {
    return (
      <AppLayout
        title="Dashboard"
        description="Monitor your visual and functional QA activity."
      >
        <DashboardLoading />
      </AppLayout>
    );
  }

  return (
    <AppLayout
      title="Dashboard"
      description="Monitor your visual and functional QA activity."
    >
      <div className="space-y-8">

        {/* Welcome Section */}

        <section className="flex flex-wrap items-center justify-between gap-5 rounded-2xl bg-gradient-to-r from-indigo-700 to-violet-700 p-6 text-white shadow-sm sm:p-8">

          <div>
            <p className="text-sm font-medium text-indigo-200">
              TESTPILOT AI WORKSPACE
            </p>

            <h2 className="mt-2 text-2xl font-bold sm:text-3xl">
              Quality at a glance.
            </h2>

            <p className="mt-2 max-w-xl text-sm leading-6 text-indigo-100">
              Monitor automated visual comparisons, functional
              test executions and AI-generated bug candidates.
            </p>
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => void loadDashboard()}
              disabled={refreshing}
              className="rounded-lg border border-white/30 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-white/20 disabled:opacity-50"
            >
              {refreshing ? "Refreshing..." : "↻ Refresh"}
            </button>

            <Link
              href="/projects"
              className="rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-indigo-700 transition hover:bg-indigo-50"
            >
              View Projects →
            </Link>
          </div>

        </section>

        {/* API Errors */}

        {errors.length > 0 && (
          <div
            role="alert"
            className="rounded-xl border border-amber-200 bg-amber-50 p-4"
          >
            <p className="text-sm font-semibold text-amber-900">
              Some dashboard data could not be loaded.
            </p>

            {errors.map((error) => (
              <p
                key={error}
                className="mt-1 text-xs text-amber-800"
              >
                {error}
              </p>
            ))}
          </div>
        )}

        {/* Metrics */}

        <section>
          <SectionHeading
            title="Workspace Overview"
            description="Current QA platform statistics."
          />

          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">

            <MetricCard
              title="Total Projects"
              value={formatNumber(data.projects.length)}
              description={`${metrics.activeProjects} active projects`}
              accent="default"
            />

            <MetricCard
              title="Test Executions"
              value={formatNumber(data.runs.length)}
              description={`${metrics.completedRuns} completed executions`}
              accent="default"
            />

            <MetricCard
              title="Failed Test Cases"
              value={formatNumber(metrics.failedTests)}
              description={`${formatNumber(metrics.passedTests)} passed test cases`}
              accent="danger"
            />

            <MetricCard
              title="Bug Candidates"
              value={formatNumber(metrics.bugCandidates)}
              description={`${metrics.needsReview} findings awaiting review`}
              accent="warning"
            />

          </div>
        </section>

        {/* QA Summary */}

        <section className="grid gap-6 xl:grid-cols-2">

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

            <SectionHeading
              title="Execution Summary"
              description="Distribution of test run statuses."
              href="/executions"
              linkText="View executions"
            />

            {totalRunCount === 0 ? (
              <EmptyState
                title="No test executions yet"
                description="Run your first QA test to see execution statistics here."
              />
            ) : (
              <div className="space-y-6">

                {runStats.map((stat) => {
                  const percentage = getPercentage(
                    stat.value,
                    totalRunCount
                  );

                  return (
                    <div key={stat.label}>

                      <div className="mb-2 flex items-center justify-between">

                        <div className="flex items-center gap-2">
                          <span
                            className={`h-2.5 w-2.5 rounded-full ${stat.color}`}
                          />

                          <span className="text-sm font-medium text-slate-600">
                            {stat.label}
                          </span>
                        </div>

                        <span className="text-sm font-bold text-slate-900">
                          {formatNumber(stat.value)}
                        </span>

                      </div>

                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={`h-full rounded-full transition-all ${stat.color}`}
                          style={{
                            width: `${percentage}%`,
                          }}
                        />
                      </div>

                    </div>
                  );
                })}

              </div>
            )}

          </div>

          {/* Functional Summary */}

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

            <SectionHeading
              title="Functional Test Health"
              description="Pass and failure distribution."
            />

            {metrics.passedTests + metrics.failedTests === 0 ? (
              <EmptyState
                title="No functional results available"
                description="Functional test statistics will appear after test execution."
              />
            ) : (
              <>
                <div className="grid grid-cols-2 gap-4">

                  <div className="rounded-xl bg-emerald-50 p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">
                      Passed
                    </p>

                    <p className="mt-3 text-3xl font-bold text-emerald-800">
                      {formatNumber(metrics.passedTests)}
                    </p>
                  </div>

                  <div className="rounded-xl bg-rose-50 p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-rose-700">
                      Failed
                    </p>

                    <p className="mt-3 text-3xl font-bold text-rose-800">
                      {formatNumber(metrics.failedTests)}
                    </p>
                  </div>

                </div>

                <div className="mt-6">

                  <div className="mb-2 flex justify-between text-sm">
                    <span className="font-medium text-slate-600">
                      Pass Rate
                    </span>

                    <span className="font-bold text-slate-900">
                      {getPercentage(
                        metrics.passedTests,
                        metrics.passedTests + metrics.failedTests
                      )}%
                    </span>
                  </div>

                  <div className="h-3 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-emerald-500 transition-all"
                      style={{
                        width: `${getPercentage(
                          metrics.passedTests,
                          metrics.passedTests + metrics.failedTests
                        )}%`,
                      }}
                    />
                  </div>

                  <p className="mt-3 text-xs text-slate-400">
                    Calculated from passed and failed functional test cases.
                  </p>

                </div>
              </>
            )}

          </div>

        </section>

        {/* Recent Executions */}

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

          <SectionHeading
            title="Recent Test Executions"
            description="Latest project-level test runs."
            href="/executions"
            linkText="View all executions"
          />

          {recentRuns.length === 0 ? (
            <EmptyState
              title="No executions found"
              description="Your recent visual and functional QA runs will appear here."
            />
          ) : (
            <div className="overflow-x-auto">

              <table className="w-full min-w-[700px] text-left">

                <thead>
                  <tr className="border-b border-slate-100 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <th className="px-3 py-4">Project</th>
                    <th className="px-3 py-4">Execution ID</th>
                    <th className="px-3 py-4">Visual</th>
                    <th className="px-3 py-4">Functional</th>
                    <th className="px-3 py-4">Status</th>
                    <th className="px-3 py-4">Date</th>
                  </tr>
                </thead>

                <tbody>

                  {recentRuns.map((run) => (

                    <tr
                      key={run.id}
                      className="border-b border-slate-50 transition hover:bg-slate-50"
                    >

                      <td className="px-3 py-4">
                        <Link
                          href="/projects"
                          className="text-sm font-semibold text-slate-800 hover:text-indigo-600"
                        >
                          {projectMap.get(run.project_id) || "Unknown Project"}
                        </Link>
                      </td>

                      <td className="px-3 py-4 font-mono text-xs text-slate-500">
                        {run.id.slice(0, 8)}...
                      </td>

                      <td className="px-3 py-4">
                        <Badge value={run.visual_verdict} />
                      </td>

                      <td className="px-3 py-4">
                        <Badge value={run.functional_status} />
                      </td>

                      <td className="px-3 py-4">
                        <Badge value={run.status} />
                      </td>

                      <td className="px-3 py-4 text-xs text-slate-500">
                        {formatDate(run.created_at)}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>
          )}

        </section>

        {/* Recent Findings */}

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

          <SectionHeading
            title="Recent AI Findings"
            description="Visual and functional issue candidates."
            href="/findings"
            linkText="View all findings"
          />

          {recentFindings.length === 0 ? (
            <EmptyState
              title="No findings available"
              description="AI-generated visual and functional findings will appear here after QA execution."
            />
          ) : (
            <div className="divide-y divide-slate-100">

              {recentFindings.map((finding) => (

                <div
                  key={finding.id}
                  className="flex flex-wrap items-start justify-between gap-4 py-4 first:pt-0 last:pb-0"
                >

                  <div className="min-w-0 flex-1">

                    <div className="flex flex-wrap items-center gap-2">

                      <p className="text-sm font-semibold text-slate-900">
                        {finding.title}
                      </p>

                      <Badge value={finding.severity} />

                    </div>

                    <p className="mt-1 line-clamp-2 text-xs leading-5 text-slate-500">
                      {finding.description || "No description available."}
                    </p>

                    <div className="mt-2 flex flex-wrap gap-2">

                      <Badge value={finding.category} />

                      <Badge value={finding.classification_status} />

                    </div>

                  </div>

                  <div className="shrink-0 text-right">

                    <p className="text-xs text-slate-400">
                      Confidence
                    </p>

                    <p className="mt-1 text-sm font-bold text-slate-700">
                      {Math.round(
                        Math.max(0, Math.min(1, finding.confidence)) * 100
                      )}%
                    </p>

                  </div>

                </div>

              ))}

            </div>
          )}

        </section>

        {/* Quick Actions */}

        <section className="grid gap-4 sm:grid-cols-3">

          <Link
            href="/projects"
            className="rounded-xl border border-slate-200 bg-white p-5 transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
          >
            <p className="text-sm font-bold text-slate-900">
              Manage Projects →
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-500">
              Create projects and configure application environments.
            </p>
          </Link>

          <Link
            href="/executions"
            className="rounded-xl border border-slate-200 bg-white p-5 transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
          >
            <p className="text-sm font-bold text-slate-900">
              Test Executions →
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-500">
              Monitor visual comparisons and functional test results.
            </p>
          </Link>

          <Link
            href="/reports"
            className="rounded-xl border border-slate-200 bg-white p-5 transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md"
          >
            <p className="text-sm font-bold text-slate-900">
              QA Reports →
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-500">
              Review QA reports and download Excel workbooks.
            </p>
          </Link>

        </section>

      </div>
    </AppLayout>
  );
}