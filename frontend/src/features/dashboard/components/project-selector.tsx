import type { Project } from "../types";

interface ProjectSelectorProps {
  projects: Project[];
  selectedProjectId: string;
  onChange: (id: string) => void;
}

export function ProjectSelector({
  projects,
  selectedProjectId,
  onChange,
}: ProjectSelectorProps) {

  const selectedProject = projects.find(
    (project) => project.id === selectedProjectId
  );

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">

      <div className="grid gap-5 md:grid-cols-2">

        <div>

          <label
            htmlFor="project-select"
            className="mb-2 block text-sm font-semibold"
          >
            Select Project
          </label>

          <select
            id="project-select"
            value={selectedProjectId}
            onChange={(event) => onChange(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          >

            {projects.map((project) => (
              <option
                key={project.id}
                value={project.id}
              >
                {project.name}
              </option>
            ))}

          </select>

        </div>

        <div>

          <label className="mb-2 block text-sm font-semibold">
            Website
          </label>

          <div className="truncate rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
            {selectedProject?.website_url || "Not configured"}
          </div>

        </div>

      </div>

    </div>
  );
}