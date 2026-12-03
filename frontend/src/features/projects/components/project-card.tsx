import type { Project } from "@/features/dashboard/types";

interface ProjectCardProps {
  project: Project;
  onArchive: (id: string) => void;
}

export function ProjectCard({
  project,
  onArchive,
}: ProjectCardProps) {

  return (

    <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md">

      <div className="flex items-start justify-between">

        <div>
          <h3 className="font-semibold text-slate-900">
            {project.name}
          </h3>

          <p className="mt-1 text-sm text-slate-500">
            {project.description || "No description"}
          </p>
        </div>

        <span
          className={`rounded-full px-3 py-1 text-xs font-semibold ${
            project.is_active
              ? "bg-emerald-50 text-emerald-700"
              : "bg-slate-100 text-slate-500"
          }`}
        >
          {project.is_active ? "Active" : "Archived"}
        </span>

      </div>

      <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">

        <div>
          <p className="text-xs text-slate-400">
            Website
          </p>

          <p className="mt-1 break-all text-sm text-slate-700">
            {project.website_url || "-"}
          </p>
        </div>

        <div>
          <p className="text-xs text-slate-400">
            Figma Design
          </p>

          {project.figma_file_url ? (
            <a
              href={project.figma_file_url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-block break-all text-sm text-indigo-600 hover:underline"
            >
              Open Figma File
            </a>
          ) : (
            <p className="mt-1 text-sm">Not connected</p>
          )}
        </div>

      </div>

      {project.is_active && (
        <div className="mt-5 flex justify-end border-t border-slate-100 pt-4">

          <button
            type="button"
            onClick={() => onArchive(project.id)}
            className="text-sm font-medium text-rose-600 hover:text-rose-700"
          >
            Archive Project
          </button>

        </div>
      )}

    </article>
  );
}