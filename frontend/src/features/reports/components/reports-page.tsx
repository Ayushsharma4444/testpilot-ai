import { AppLayout } from "@/components/layout/app-layout";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://127.0.0.1:8000";

export function ReportsPage() {

  return (

    <AppLayout
      title="Reports"
      description="Access generated TestPilot QA reports."
    >

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">

        <article className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

          <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-xl">
            XLS
          </div>

          <h3 className="font-semibold">
            Visual & Functional QA Report
          </h3>

          <p className="mt-2 text-sm leading-6 text-slate-500">
            Download the latest Excel workbook containing
            QA comparisons, AI findings and evidence paths.
          </p>

          <a
            href={`${API_BASE}/api/reports/latest`}
            className="mt-6 inline-flex rounded-lg bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Download Excel Report
          </a>

        </article>

      </div>

    </AppLayout>
  );
}