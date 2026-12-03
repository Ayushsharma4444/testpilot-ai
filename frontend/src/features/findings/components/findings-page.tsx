"use client";

import { useEffect, useState } from "react";

import { AppLayout } from "@/components/layout/app-layout";

import {
  getAllFindings,
} from "@/lib/api/findings";

import type { Finding } from "@/features/dashboard/types";

import { FindingsTable } from "./findings-table";

export function FindingsPage() {

  const [findings, setFindings] = useState<Finding[]>([]);

  const [severity, setSeverity] = useState("");

  const [bugOnly, setBugOnly] = useState("all");

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  useEffect(() => {

    let active = true;

    async function load() {

      try {

        setLoading(true);

        const data = await getAllFindings({
          severity: severity || undefined,
          is_bug:
            bugOnly === "all"
              ? undefined
              : bugOnly === "bugs",
        });

        if (active) setFindings(data);

      } catch (error) {

        if (active) {
          setError(
            error instanceof Error
              ? error.message
              : "Unable to load findings."
          );
        }

      } finally {

        if (active) setLoading(false);

      }
    }

    load();

    return () => {
      active = false;
    };

  }, [severity, bugOnly]);

  return (

    <AppLayout
      title="AI Findings"
      description="Review visual defects and content differences detected by TestPilot."
    >

      <div className="space-y-6">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <h3 className="text-lg font-bold">
            All Findings ({findings.length})
          </h3>

          <div className="flex gap-3">

            <select
              value={bugOnly}
              onChange={(event) => setBugOnly(event.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="all">All Findings</option>
              <option value="bugs">Bug Candidates</option>
              <option value="observations">Observations</option>
            </select>

            <select
              value={severity}
              onChange={(event) => setSeverity(event.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Severity</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
              <option value="info">Info</option>
            </select>

          </div>

        </div>

        {error && (
          <p className="text-sm text-rose-600">{error}</p>
        )}

        {loading ? (
          <div className="rounded-xl bg-white p-10 text-center">
            Loading AI findings...
          </div>
        ) : (
          <FindingsTable findings={findings} />
        )}

      </div>

    </AppLayout>
  );
}