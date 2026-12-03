"use client";

import { useState } from "react";

import type {
  CreateProjectPayload,
} from "@/lib/api/projects";

interface ProjectFormProps {
  onSubmit: (data: CreateProjectPayload) => Promise<void>;
  onCancel: () => void;
}

export function ProjectForm({
  onSubmit,
  onCancel,
}: ProjectFormProps) {

  const [form, setForm] = useState({
    name: "",
    description: "",
    website_url: "",
    figma_file_url: "",
  });

  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");

  function updateField(
    field: keyof typeof form,
    value: string
  ) {
    setForm((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  async function handleSubmit(
    event: React.FormEvent<HTMLFormElement>
  ) {

    event.preventDefault();

    try {

      setSaving(true);
      setError("");

      await onSubmit({
        name: form.name.trim(),
        description: form.description.trim(),
        website_url: form.website_url.trim(),
        figma_file_url: form.figma_file_url.trim(),
      });

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : "Unable to create project."
      );

    } finally {

      setSaving(false);

    }
  }

  return (

    <form
      onSubmit={handleSubmit}
      className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
    >

      <div>
        <h3 className="text-lg font-semibold">
          Create New Project
        </h3>

        <p className="mt-1 text-sm text-slate-500">
          Connect your website and Figma design.
        </p>
      </div>

      <div>
        <label className="mb-2 block text-sm font-medium">
          Project Name *
        </label>

        <input
          required
          minLength={2}
          maxLength={160}
          value={form.name}
          onChange={(event) =>
            updateField("name", event.target.value)
          }
          className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
          placeholder="My Website QA Project"
        />
      </div>

      <div>
        <label className="mb-2 block text-sm font-medium">
          Description
        </label>

        <textarea
          rows={3}
          value={form.description}
          onChange={(event) =>
            updateField("description", event.target.value)
          }
          className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
          placeholder="Describe your project..."
        />
      </div>

      <div>
        <label className="mb-2 block text-sm font-medium">
          Website URL
        </label>

        <input
          type="url"
          value={form.website_url}
          onChange={(event) =>
            updateField("website_url", event.target.value)
          }
          className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
          placeholder="https://example.com"
        />
      </div>

      <div>
        <label className="mb-2 block text-sm font-medium">
          Figma File URL
        </label>

        <input
          type="url"
          value={form.figma_file_url}
          onChange={(event) =>
            updateField("figma_file_url", event.target.value)
          }
          className="w-full rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-indigo-500"
          placeholder="https://www.figma.com/design/..."
        />
      </div>

      {error && (
        <p className="text-sm text-rose-600">
          {error}
        </p>
      )}

      <div className="flex justify-end gap-3">

        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-slate-300 px-5 py-2.5 text-sm font-medium"
        >
          Cancel
        </button>

        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          {saving ? "Creating..." : "Create Project"}
        </button>

      </div>

    </form>
  );
}