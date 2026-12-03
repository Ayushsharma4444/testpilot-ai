import Link from "next/link";

import type { Project } from "@/features/dashboard/types";

interface ProjectCardProps {
  project: Project;
  onArchive: (id: string) => void;
}

function formatDate(value: string) {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
  }).format(date);
}

export function ProjectCard({
  project,
  onArchive,
}: ProjectCardProps) {
  return (
    <article className="group relative overflow-hidden rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition-all hover:-translate-y-1 hover:border-indigo-200 hover:shadow-lg">

      <div className="flex items-start justify-between gap-3">

        <div className="min-w-0">

          <h3 className="truncate text-lg font-bold text-slate-900">
            {project.name}
          </h3>

          <p className="mt-2 line-clamp-2 min-h-10 text-sm leading-5 text-slate-500">
            {project.description || "No project description added."}
          </p>

        </div>

        <span
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${
            project.is_active
              ? "bg-emerald-50 text-emerald-700"
              : "bg-slate-100 text-slate-500"
          }`}
        >
          {project.is_active ? "Active" : "Archived"}
        </span>

      </div>

      <div className="mt-6 space-y-3 border-t border-slate-100 pt-5">

        <div>
          <p className="text-xs font-medium text-slate-400">
            APPLICATION
          </p>

          <p className="mt-1 truncate text-sm text-slate-700">
            {project.website_url || "Not configured"}
          </p>
        </div>

        <div>
          <p className="text-xs font-medium text-slate-400">
            FIGMA INTEGRATION
          </p>

          <p className="mt-1 text-sm text-slate-700">
            {project.figma_file_url
              ? "Connected"
              : "Not connected"}
          </p>
        </div>

        <div>
          <p className="text-xs font-medium text-slate-400">
            CREATED
          </p>

          <p className="mt-1 text-sm text-slate-700">
            {formatDate(project.created_at)}
          </p>
        </div>

      </div>

      <div className="mt-6 flex items-center justify-between gap-3 border-t border-slate-100 pt-4">

        <Link
          href={`/projects/${project.id}`}
          className="inline-flex items-center gap-2 text-sm font-bold text-indigo-600 transition group-hover:text-indigo-800"
        >
          Open Project
          <span aria-hidden="true">→</span>
        </Link>

        {project.is_active && (
          <button
            type="button"
            onClick={() => onArchive(project.id)}
            className="rounded-lg px-3 py-2 text-xs font-semibold text-slate-500 hover:bg-rose-50 hover:text-rose-600"
          >
            Archive
          </button>
        )}

      </div>

    </article>
  );
}