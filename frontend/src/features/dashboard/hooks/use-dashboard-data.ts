"use client";

import { useEffect, useState } from "react";

import {
  getProjects,
} from "@/lib/api/projects";

import {
  getProjectRuns,
} from "@/lib/api/test-runs";

import {
  getRunFindings,
} from "@/lib/api/findings";

import type {
  Project,
  TestRun,
  Finding,
} from "../types";

export function useDashboardData() {

  const [projects, setProjects] = useState<Project[]>([]);

  const [runs, setRuns] = useState<TestRun[]>([]);

  const [findings, setFindings] = useState<Finding[]>([]);

  const [selectedProjectId, setSelectedProjectId] = useState("");

  const [selectedRunId, setSelectedRunId] = useState("");

  const [loading, setLoading] = useState(true);

  const [runsLoading, setRunsLoading] = useState(false);

  const [findingsLoading, setFindingsLoading] = useState(false);

  const [error, setError] = useState("");

  // Load projects.
  useEffect(() => {

    let active = true;

    async function load() {

      try {

        setLoading(true);

        const data = await getProjects();

        if (!active) return;

        setProjects(data);

        setSelectedProjectId(data[0]?.id || "");

      } catch (error) {

        if (!active) return;

        setError(
          error instanceof Error
            ? error.message
            : "Unable to load projects."
        );

      } finally {

        if (active) {
          setLoading(false);
        }

      }
    }

    load();

    return () => {
      active = false;
    };

  }, []);

  // Load test runs whenever project changes.
  useEffect(() => {

    let active = true;

    async function load() {

      if (!selectedProjectId) {
        setRuns([]);
        setSelectedRunId("");
        return;
      }

      try {

        setRunsLoading(true);
        setError("");

        setRuns([]);
        setSelectedRunId("");

        const data = await getProjectRuns(
          selectedProjectId
        );

        if (!active) return;

        setRuns(data);

        setSelectedRunId(
          data[0]?.id || ""
        );

      } catch (error) {

        if (!active) return;

        setError(
          error instanceof Error
            ? error.message
            : "Unable to load executions."
        );

      } finally {

        if (active) {
          setRunsLoading(false);
        }

      }
    }

    load();

    return () => {
      active = false;
    };

  }, [selectedProjectId]);

  // Load findings whenever selected run changes.
  useEffect(() => {

    let active = true;

    async function load() {

      if (!selectedRunId) {
        setFindings([]);
        return;
      }

      try {

        setFindingsLoading(true);

        setFindings([]);

        const data = await getRunFindings(
          selectedRunId
        );

        if (active) {
          setFindings(data);
        }

      } catch (error) {

        if (!active) return;

        setError(
          error instanceof Error
            ? error.message
            : "Unable to load findings."
        );

      } finally {

        if (active) {
          setFindingsLoading(false);
        }

      }
    }

    load();

    return () => {
      active = false;
    };

  }, [selectedRunId]);

  return {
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

  };
}