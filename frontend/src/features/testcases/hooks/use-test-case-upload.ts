"use client";

import { useEffect, useState } from "react";

import {
  getProjects,
  uploadTestCaseExcel,
  confirmTestCaseSuite,
  downloadTestCaseTemplate,
} from "@/lib/api/test-case-suites";

import type {
  Project,
  TestCaseSuitePreview,
} from "@/types/test-cases";

export function useTestCaseUpload() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");

  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<TestCaseSuitePreview | null>(null);

  const [loadingProjects, setLoadingProjects] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    async function loadProjects() {
      try {
        const data = await getProjects();

        setProjects(data);

        if (data.length > 0) {
          setProjectId(data[0].id);
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Unable to load projects."
        );
      } finally {
        setLoadingProjects(false);
      }
    }

    loadProjects();
  }, []);

  function selectFile(selectedFile: File | null) {
    setError("");
    setSuccess("");
    setPreview(null);

    if (!selectedFile) {
      setFile(null);
      return;
    }

    if (!selectedFile.name.toLowerCase().endsWith(".xlsx")) {
      setError("Only .xlsx Excel files are supported.");
      setFile(null);
      return;
    }

    if (selectedFile.size > 10 * 1024 * 1024) {
      setError("Maximum file size is 10 MB.");
      setFile(null);
      return;
    }

    setFile(selectedFile);
  }

  async function downloadTemplate() {
    try {
      setError("");
      await downloadTestCaseTemplate();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Template download failed."
      );
    }
  }

  async function uploadForPreview() {
    if (!projectId) {
      setError("Please select a project.");
      return;
    }

    if (!file) {
      setError("Please select an Excel file.");
      return;
    }

    try {
      setUploading(true);
      setError("");
      setSuccess("");
      setPreview(null);

      const result = await uploadTestCaseExcel(projectId, file);

      setPreview(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Excel upload failed."
      );
    } finally {
      setUploading(false);
    }
  }

  async function confirmAndSave() {
    if (!preview?.suite_id) {
      setError("No valid test case preview found.");
      return;
    }

    try {
      setConfirming(true);
      setError("");

      await confirmTestCaseSuite(preview.suite_id);

      setPreview({
        ...preview,
        status: "active",
      });

      setSuccess("Test cases successfully saved to TestPilot AI.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to save test cases."
      );
    } finally {
      setConfirming(false);
    }
  }

  return {
    projects,
    projectId,
    setProjectId,

    file,
    selectFile,
    preview,

    loadingProjects,
    uploading,
    confirming,

    error,
    success,

    downloadTemplate,
    uploadForPreview,
    confirmAndSave,
  };
}