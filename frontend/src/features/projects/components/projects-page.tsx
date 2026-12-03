"use client";

import { useEffect, useState } from "react";

import { AppLayout } from "@/components/layout/app-layout";

import type { Project } from "@/features/dashboard/types";

import {
  createProject,
  getProjects,
  updateProject,
  type CreateProjectPayload,
} from "@/lib/api/projects";

import { ProjectForm } from "./project-form";
import { ProjectCard } from "./project-card";

export function ProjectsPage() {

  const [projects, setProjects] = useState<Project[]>([]);

  const [loading, setLoading] = useState(true);

  const [showForm, setShowForm] = useState(false);

  const [error, setError] = useState("");

  async function loadProjects() {

    try {
      setLoading(true);

      const data = await getProjects();

      setProjects(data);

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : "Unable to load projects."
      );

    } finally {

      setLoading(false);

    }
  }

  useEffect(() => {
    loadProjects();
  }, []);

  async function handleCreate(
    data: CreateProjectPayload
  ) {

    await createProject(data);

    await loadProjects();

    setShowForm(false);
  }

  async function handleArchive(id: string) {

    const confirmed = window.confirm(
      "Archive this project? Existing test history will be preserved."
    );

    if (!confirmed) return;

    await updateProject(id, {
      is_active: false,
    });

    await loadProjects();
  }

  return (

    <AppLayout
      title="Projects"
      description="Manage your website and Figma testing projects."
    >

      <div className="space-y-6">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <div>
            <h3 className="text-lg font-bold">
              All Projects
            </h3>

            <p className="mt-1 text-sm text-slate-500">
              {projects.length} projects registered
            </p>
          </div>

          <button
            onClick={() => setShowForm((value) => !value)}
            className="rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            {showForm ? "Close Form" : "+ New Project"}
          </button>

        </div>

        {showForm && (
          <ProjectForm
            onSubmit={handleCreate}
            onCancel={() => setShowForm(false)}
          />
        )}

        {error && (
          <div className="rounded-lg bg-rose-50 p-4 text-sm text-rose-700">
            {error}
          </div>
        )}

        {loading ? (

          <div className="rounded-xl bg-white p-10 text-center">
            Loading projects...
          </div>

        ) : projects.length === 0 ? (

          <div className="rounded-xl border border-dashed p-12 text-center">
            No projects found. Create your first project.
          </div>

        ) : (

          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">

            {projects.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                onArchive={handleArchive}
              />
            ))}

          </div>

        )}

      </div>

    </AppLayout>
  );
}