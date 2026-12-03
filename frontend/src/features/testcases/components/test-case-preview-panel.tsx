"use client";

import type { TestCaseSuitePreview } from "@/types/test-cases";

interface Props {
  preview: TestCaseSuitePreview;
  confirming: boolean;
  confirmAndSave: () => void;
}

export default function TestCasePreviewPanel({
  preview,
  confirming,
  confirmAndSave,
}: Props) {
  const isActive = preview.status === "active";

  return (
    <section className="mt-6 rounded-xl border border-gray-200 bg-white p-6 shadow-sm dark:border-gray-800 dark:bg-gray-900">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
            Test Case Preview
          </h2>

          <p className="mt-1 text-sm text-gray-500">
            Sheet: {preview.sheet_name}
          </p>
        </div>

        <span
          className={`rounded-full px-3 py-1 text-xs font-semibold ${
            isActive
              ? "bg-green-100 text-green-700"
              : "bg-amber-100 text-amber-700"
          }`}
        >
          {isActive ? "ACTIVE" : "PENDING REVIEW"}
        </span>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="rounded-lg bg-indigo-50 p-4 dark:bg-indigo-950">
          <p className="text-sm text-indigo-700 dark:text-indigo-300">
            Total Test Cases
          </p>
          <p className="mt-1 text-2xl font-bold text-indigo-900 dark:text-white">
            {preview.total_test_cases}
          </p>
        </div>

        <div className="rounded-lg bg-emerald-50 p-4 dark:bg-emerald-950">
          <p className="text-sm text-emerald-700 dark:text-emerald-300">
            Total Test Steps
          </p>
          <p className="mt-1 text-2xl font-bold text-emerald-900 dark:text-white">
            {preview.total_steps}
          </p>
        </div>
      </div>

      {preview.warnings?.length > 0 && (
        <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 dark:border-amber-900 dark:bg-amber-950">
          <h3 className="font-semibold text-amber-800 dark:text-amber-200">
            Warnings
          </h3>

          {preview.warnings.map((warning, index) => (
            <p key={index} className="mt-2 text-sm text-amber-700 dark:text-amber-300">
              {warning}
            </p>
          ))}
        </div>
      )}

      <div className="mt-6 space-y-4">
        <h3 className="font-semibold text-gray-900 dark:text-white">
          Imported Test Cases
        </h3>

        {preview.cases?.map((testCase, index) => (
          <details
            key={testCase.traceability_id || index}
            className="rounded-lg border border-gray-200 dark:border-gray-700"
            open={index === 0}
          >
            <summary className="cursor-pointer list-none p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white">
                    {testCase.traceability_id}
                  </p>

                  <p className="mt-1 text-sm text-gray-500">
                    {testCase.test_scenario}
                  </p>
                </div>

                <span className="rounded-md bg-gray-100 px-2 py-1 text-xs text-gray-700 dark:bg-gray-800 dark:text-gray-300">
                  {testCase.steps.length} Steps
                </span>
              </div>
            </summary>

            <div className="border-t border-gray-200 p-4 dark:border-gray-700">
              <div className="mb-4 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
                <div>
                  <p className="text-gray-500">DR No.</p>
                  <p className="font-medium text-gray-900 dark:text-white">
                    {testCase.dr_no}
                  </p>
                </div>

                <div>
                  <p className="text-gray-500">Priority</p>
                  <p className="font-medium text-gray-900 dark:text-white">
                    {testCase.priority}
                  </p>
                </div>

                <div>
                  <p className="text-gray-500">Severity</p>
                  <p className="font-medium text-gray-900 dark:text-white">
                    {testCase.severity}
                  </p>
                </div>

                <div>
                  <p className="text-gray-500">Team</p>
                  <p className="font-medium text-gray-900 dark:text-white">
                    {testCase.team}
                  </p>
                </div>
              </div>

              <div className="space-y-3">
                {testCase.steps.map((step) => (
                  <div
                    key={step.step_no}
                    className="rounded-lg bg-gray-50 p-3 dark:bg-gray-800"
                  >
                    <p className="text-xs font-semibold uppercase text-indigo-600">
                      Step {step.step_no}
                    </p>

                    <p className="mt-2 text-sm font-medium text-gray-900 dark:text-white">
                      {step.test_step}
                    </p>

                    <p className="mt-2 text-sm text-gray-500">
                      Expected: {step.expected_result}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </details>
        ))}

        {(!preview.cases || preview.cases.length === 0) && (
          <p className="text-sm text-gray-500">
            No test cases found in the preview.
          </p>
        )}
      </div>

      {!isActive && (
        <div className="mt-6 flex justify-end">
          <button
            type="button"
            onClick={confirmAndSave}
            disabled={confirming || !preview.valid}
            className="rounded-lg bg-green-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {confirming ? "Saving..." : "Confirm & Save Test Cases"}
          </button>
        </div>
      )}

      {isActive && (
        <div className="mt-6 rounded-lg bg-green-50 p-4 text-sm text-green-700 dark:bg-green-950 dark:text-green-300">
          Test case suite has been saved successfully.
        </div>
      )}
    </section>
  );
}