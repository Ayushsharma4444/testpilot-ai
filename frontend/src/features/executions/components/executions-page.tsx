"use client";

import { useEffect, useState } from "react";

import { AppLayout } from "@/components/layout/app-layout";

import { getAllTestRuns } from "@/lib/api/test-runs";

import type { TestRun } from "@/features/dashboard/types";

import { ExecutionTable } from "./execution-table";

export function ExecutionsPage() {

  const [runs, setRuns] = useState<TestRun[]>([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  useEffect(() => {

    async function load() {

      try {

        const data = await getAllTestRuns();

        setRuns(data);

      } catch (error) {

        setError(
          error instanceof Error
            ? error.message
            : "Unable to load executions."
        );

      } finally {

        setLoading(false);

      }
    }

    load();

  }, []);

  return (

    <AppLayout
      title="Test Executions"
      description="View and monitor all visual and functional QA executions."
    >

      <div className="space-y-6">

        <div>
          <h3 className="text-lg font-bold">
            Execution History
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {runs.length} saved test executions
          </p>
        </div>

        {error && (
          <p className="text-sm text-rose-600">{error}</p>
        )}

        {loading ? (
          <div className="rounded-xl bg-white p-10 text-center">
            Loading test executions...
          </div>
        ) : (
          <ExecutionTable runs={runs} />
        )}

      </div>

    </AppLayout>
  );
}