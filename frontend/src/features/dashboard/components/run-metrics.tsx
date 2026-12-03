import { MetricCard } from "@/components/ui/metric-card";

import type { TestRun } from "../types";

interface RunMetricsProps {
  run: TestRun;
}

export function RunMetrics({
  run,
}: RunMetricsProps) {

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">

      <MetricCard
        title="Pixel Difference"
        value={
          run.pixel_difference != null
            ? `${run.pixel_difference.toFixed(2)}%`
            : "-"
        }
        description="Visual comparison"
      />

      <MetricCard
        title="SSIM"
        value={
          run.ssim != null
            ? run.ssim.toFixed(4)
            : "-"
        }
        description="Structural similarity"
      />

      <MetricCard
        title="Functional Passed"
        value={`${run.functional_passed}/${run.functional_total}`}
        description="Functional checks"
        accent="success"
      />

      <MetricCard
        title="Frames Compared"
        value={`${run.compared_frames}/${run.total_frames}`}
        description="Figma frames"
      />

    </div>
  );
}