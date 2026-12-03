"use client";

import { useCallback, useEffect, useState } from "react";

import {
  generateExecutionPlans,
  getExecutionPlans,
  approveExecutionPlan,
  type ExecutionPlansResponse,
  type ExecutionPlanStep,
} from "@/lib/api/screen-test-cases";

interface Props {
  screenId: string;
}

function PlanStatus({ status }: { status: string }) {
  const styles: Record<string, string> = {
    approved: "bg-green-100 text-green-700",
    ready_for_review: "bg-blue-100 text-blue-700",
    needs_review: "bg-amber-100 text-amber-700",
    needs_input: "bg-red-100 text-red-700",
  };

  return (
    <span
      className={`rounded-full px-2.5 py-1 text-xs font-medium ${
        styles[status] ?? "bg-gray-100 text-gray-600"
      }`}
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}

function ExecutionStepCard({
  item,
  onApprove,
  approving,
}: {
  item: ExecutionPlanStep;
  onApprove: (planId: string) => void;
  approving: boolean;
}) {
  const plan = item.plan;

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-blue-600">
            {item.traceability_id} · Step {item.step_no}
          </p>

          <h4 className="mt-2 text-sm font-semibold text-gray-900">
            {item.scenario}
          </h4>
        </div>

        {plan && <PlanStatus status={plan.status} />}
      </div>

      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <div className="rounded-lg bg-gray-50 p-3">
          <p className="text-xs font-semibold uppercase text-gray-500">
            Test Step
          </p>

          <p className="mt-2 text-sm text-gray-800">
            {item.test_step}
          </p>
        </div>

        <div className="rounded-lg bg-gray-50 p-3">
          <p className="text-xs font-semibold uppercase text-gray-500">
            Expected Result
          </p>

          <p className="mt-2 text-sm text-gray-800">
            {item.expected_result}
          </p>
        </div>
      </div>

      {!plan ? (
        <p className="mt-4 text-sm text-gray-500">
          No execution plan generated for this step yet.
        </p>
      ) : (
        <>
          <div className="mt-4">
            <p className="mb-2 text-sm font-semibold text-gray-800">
              Generated Browser Actions
            </p>

            {plan.actions.length === 0 ? (
              <p className="text-sm text-gray-500">
                No browser actions returned.
              </p>
            ) : (
              <div className="space-y-2">
                {plan.actions.map((action, index) => (
                  <div
                    key={index}
                    className="rounded-lg border border-gray-100 bg-gray-50 p-3"
                  >
                    <p className="mb-2 text-xs font-semibold text-gray-500">
                      ACTION {index + 1}
                    </p>

                    <pre className="overflow-x-auto whitespace-pre-wrap break-words text-xs leading-5 text-gray-700">
                      {JSON.stringify(action, null, 2)}
                    </pre>
                  </div>
                ))}
              </div>
            )}
          </div>

          {plan.warnings.length > 0 && (
            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3">
              <p className="text-xs font-semibold text-amber-800">
                Warnings
              </p>

              {plan.warnings.map((warning, index) => (
                <p
                  key={index}
                  className="mt-1 text-sm text-amber-700"
                >
                  {warning}
                </p>
              ))}
            </div>
          )}

          {plan.status === "ready_for_review" && (
            <button
              type="button"
              disabled={approving}
              onClick={() => onApprove(plan.id)}
              className="mt-4 rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
            >
              {approving ? "Approving..." : "Approve Execution Plan"}
            </button>
          )}

          {plan.status === "needs_input" && (
            <p className="mt-4 text-sm text-red-700">
              Additional input is required before this plan can be approved.
            </p>
          )}

          {plan.status === "needs_review" && (
            <p className="mt-4 text-sm text-amber-700">
              Manual review is required before this plan can be approved.
            </p>
          )}
        </>
      )}
    </div>
  );
}

export default function ExecutionPlanReview({
  screenId,
}: Props) {
  const [data, setData] = useState<ExecutionPlansResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [approvingPlanId, setApprovingPlanId] = useState<string | null>(
    null,
  );

  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadPlans = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const result = await getExecutionPlans(screenId);
      setData(result);
    } catch (err) {
      setData(null);
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load execution plans.",
      );
    } finally {
      setLoading(false);
    }
  }, [screenId]);

  useEffect(() => {
    void loadPlans();
  }, [loadPlans]);

  async function handleGenerate() {
    setGenerating(true);
    setError(null);
    setMessage(null);

    try {
      const result = await generateExecutionPlans(screenId, {
        limit: 50,
        regenerate: false,
      });

      setMessage(
        `${result.total_plans_generated} execution plans generated.`,
      );

      await loadPlans();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to generate execution plans.",
      );
    } finally {
      setGenerating(false);
    }
  }

  async function handleApprove(planId: string) {
    setApprovingPlanId(planId);
    setError(null);
    setMessage(null);

    try {
      await approveExecutionPlan(screenId, planId);

      setMessage("Execution plan approved successfully.");

      await loadPlans();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to approve execution plan.",
      );
    } finally {
      setApprovingPlanId(null);
    }
  }

  const steps = data?.steps ?? [];

  const approvedCount = steps.filter(
    (item) => item.plan?.status === "approved",
  ).length;

  const pendingCount = steps.filter(
    (item) =>
      item.plan?.status === "ready_for_review" ||
      item.plan?.status === "needs_review" ||
      item.plan?.status === "needs_input",
  ).length;

  if (loading) {
    return (
      <div className="rounded-xl border bg-white p-8 text-center text-sm text-gray-500">
        Loading execution plans...
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h3 className="text-lg font-semibold text-gray-900">
          AI Execution Plans
        </h3>

        <p className="mt-1 text-sm text-gray-500">
          Review the AI-generated browser actions for each test step.
          Approve eligible plans before execution.
        </p>
      </div>

      {(error || message) && (
        <div
          role="status"
          className={`rounded-lg border p-3 text-sm ${
            error
              ? "border-red-200 bg-red-50 text-red-700"
              : "border-green-200 bg-green-50 text-green-700"
          }`}
        >
          {error ?? message}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
        <div className="rounded-xl border bg-white p-4">
          <p className="text-xs text-gray-500">Total Steps</p>
          <p className="mt-2 text-2xl font-semibold">
            {data?.total_steps ?? 0}
          </p>
        </div>

        <div className="rounded-xl border bg-white p-4">
          <p className="text-xs text-gray-500">Plans Generated</p>
          <p className="mt-2 text-2xl font-semibold">
            {data?.planned_steps ?? 0}
          </p>
        </div>

        <div className="rounded-xl border bg-white p-4">
          <p className="text-xs text-gray-500">Approved / Pending</p>
          <p className="mt-2 text-2xl font-semibold">
            {approvedCount} / {pendingCount}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          disabled={generating}
          onClick={() => void handleGenerate()}
          className="rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {generating ? "Generating Plans..." : "Generate Execution Plans"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() => void loadPlans()}
          className="rounded-lg border border-gray-300 px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          Refresh
        </button>
      </div>

      {steps.length === 0 ? (
        <div className="rounded-xl border border-dashed border-gray-300 bg-white p-8 text-center">
          <h4 className="font-semibold text-gray-800">
            No execution plans available
          </h4>

          <p className="mt-2 text-sm text-gray-500">
            Confirm a test case suite and configure its application route
            before generating execution plans.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {steps.map((item) => (
            <ExecutionStepCard
              key={item.step_id}
              item={item}
              onApprove={(planId) => void handleApprove(planId)}
              approving={approvingPlanId === item.plan?.id}
            />
          ))}
        </div>
      )}
    </div>
  );
}