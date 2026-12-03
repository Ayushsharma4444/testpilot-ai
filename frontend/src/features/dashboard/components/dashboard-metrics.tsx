import { MetricCard } from "@/components/ui/metric-card";

import type {
  TestRun,
  Finding,
} from "../types";

interface DashboardMetricsProps {
  runs: TestRun[];
  findings: Finding[];
}

export function DashboardMetrics({
  runs,
  findings,
}: DashboardMetricsProps) {

  const bugCandidates = findings.filter(
    (item) => item.is_bug
  ).length;

  const observations = findings.filter(
    (item) => !item.is_bug
  ).length;

  const highPriority = findings.filter(
    (item) =>
      item.is_bug &&
      ["critical", "high"].includes(item.severity)
  ).length;

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

      <MetricCard
        title="Total Test Runs"
        value={runs.length}
        description="Saved executions"
      />

      <MetricCard
        title="AI Bug Candidates"
        value={bugCandidates}
        description="Classified by AI"
        accent="danger"
      />

      <MetricCard
        title="Observations"
        value={observations}
        description="Non-bug differences"
        accent="default"
      />

      <MetricCard
        title="High Priority"
        value={highPriority}
        description="High / Critical"
        accent="warning"
      />

    </div>
  );
}