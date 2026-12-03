import asyncio
import uuid

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.screen import Screen

from app.models.test_case_suite import TestCaseSuite
from app.models.test_case import TestCase

from app.models.test_step_plan import TestStepPlan

from app.models.screen_test_execution import ScreenTestExecution
from app.models.functional_step_result import FunctionalStepResult

from app.browser.functional_executor import (
    execute_screen_functional_tests,
)

from app.services.screen_visual_qa import (
    run_screen_visual_qa,
)
from app.services.finding_consolidation import (
    consolidate_screen_findings,
)

def json_safe(value):

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, dict):
        return {
            key: json_safe(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [
            json_safe(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return [
            json_safe(item)
            for item in value
        ]

    return value


def get_application_base_url(
    project: Project,
) -> str | None:

    fields = [
        "application_url",
        "app_url",
        "base_url",
        "website_url",
        "url",
    ]

    for name in fields:

        value = getattr(
            project,
            name,
            None,
        )

        if isinstance(value, str) and value.strip():

            return value.strip().rstrip("/")

    return None


async def build_functional_test_payloads(
    db: AsyncSession,
    suite_id: UUID,
) -> list[dict]:

    result = await db.execute(

        select(TestCase)

        .options(
            selectinload(TestCase.steps)
        )

        .where(
            TestCase.suite_id == suite_id
        )

        .order_by(
            TestCase.traceability_id
        )

    )

    cases = result.scalars().all()

    payloads = []

    for case in cases:

        steps = []

        for step in sorted(
            case.steps,
            key=lambda item: item.step_no,
        ):

            plan_result = await db.execute(

                select(TestStepPlan)

                .where(
                    TestStepPlan.test_step_id == step.id
                )

                .order_by(
                    TestStepPlan.version.desc()
                )

                .limit(1)

            )

            plan = (
                plan_result.scalar_one_or_none()
            )

            step_plan = None

            if plan:

                step_plan = {

                    "id": str(plan.id),

                    "status": plan.plan_status,

                    "approved": (

                        plan.plan_status == "approved"

                        and plan.approved_at is not None

                    ),

                    "actions": (

                        plan.plan_json.get(
                            "actions",
                            [],
                        )

                    ),

                }

            steps.append({

                "id": str(step.id),

                "step_no": step.step_no,

                "test_step": step.test_step,

                "expected_result": step.expected_result,

                "plan": step_plan,

            })

        payloads.append({

            "id": str(case.id),

            "traceability_id": case.traceability_id,

            "scenario": case.scenario,

            "steps": steps,

        })

    return payloads


async def run_screen_qa(
    *,
    db: AsyncSession,
    project: Project,
    screen: Screen,
    suite: TestCaseSuite,
    runtime_data: dict[str, str],
    test_run_id: UUID | None = None,
) -> dict:

    execution_id = uuid.uuid4()

    viewport = {

        "width": screen.viewport_width or 1440,

        "height": screen.viewport_height or 900,

    }

    base_url = get_application_base_url(
        project
    )

    if not base_url:

        raise ValueError(
            "Project application URL is not configured."
        )

    if not screen.app_route:

        raise ValueError(
            "Screen application route is not configured."
        )

    if not screen.figma_screenshot_path:

        raise ValueError(
            "Figma screenshot is missing."
        )

    functional_cases = await build_functional_test_payloads(
        db,
        suite.id,
    )

    if not functional_cases:

        raise ValueError(
            "No functional test cases found."
        )

    all_steps = [

        step

        for case in functional_cases

        for step in case["steps"]

    ]

    execution = ScreenTestExecution(

        id=execution_id,

        project_id=project.id,

        screen_id=screen.id,
        
        test_run_id=test_run_id,

        suite_id=suite.id,

        status="running",

        functional_status="running",

        visual_status="running",

        browser="chromium",

        viewport=viewport,

        figma_screenshot_path=(
            screen.figma_screenshot_path
        ),

        total_test_cases=len(functional_cases),

        total_steps=len(all_steps),

        started_at=datetime.now(timezone.utc),

    )

    db.add(execution)

    await db.commit()

    # Visual and functional pipelines use separate browser
    # contexts and therefore cannot interfere with each other.
    visual_task = run_screen_visual_qa(

        execution_id=str(execution_id),

        figma_screenshot_path=(
            screen.figma_screenshot_path
        ),

        base_url=base_url,

        app_route=screen.app_route,

        viewport=viewport,

    )

    functional_task = execute_screen_functional_tests(

        execution_id=str(execution_id),

        base_url=base_url,

        screen_route=screen.app_route,

        viewport=viewport,

        test_cases=functional_cases,

        runtime_data=runtime_data,

    )

    visual_result, functional_result = await asyncio.gather(

        visual_task,

        functional_task,

        return_exceptions=True,

    )

    if isinstance(visual_result, Exception):

        visual_result = {

            "status": "failed",

            "verdict": "needs_review",

            "summary": "Visual QA could not complete.",

            "findings": [],

            "observations": [],

            "error": str(visual_result)[:1500],

        }

    if isinstance(functional_result, Exception):

        functional_result = {

            "functional_status": "failed",

            "counts": {

                "total_test_cases": len(functional_cases),

                "passed_test_cases": 0,

                "failed_test_cases": 0,

                "needs_review_test_cases": len(functional_cases),

                "total_steps": len(all_steps),

                "passed_steps": 0,

                "failed_steps": 0,

                "needs_review_steps": len(all_steps),

                "skipped_steps": 0,

            },

            "test_case_results": [],

            "step_results": [],

            "error": str(functional_result)[:1500],

        }

    visual_result = (
        visual_result
        if isinstance(visual_result, dict)
        else {}
    )

    functional_result = (
        functional_result
        if isinstance(functional_result, dict)
        else {}
    )

    counts = functional_result.get(
        "counts",
        {},
    )

    # Save functional step-level results.
    for item in functional_result.get(
        "step_results",
        [],
    ):

        db.add(

            FunctionalStepResult(

                id=uuid.uuid4(),

                execution_id=execution_id,

                test_case_id=UUID(
                    item["test_case_id"]
                ),

                test_step_id=UUID(
                    item["test_step_id"]
                ),

                plan_id=(

                    UUID(item["plan_id"])

                    if item.get("plan_id")

                    else None

                ),

                status=item["status"],

                expected_result=item["expected_result"],

                actual_result=item.get(
                    "actual_result"
                ),

                action_results=item.get(
                    "action_results"
                ),

                error_message=item.get(
                    "error_message"
                ),

                screenshot_path=item.get(
                    "screenshot_path"
                ),

                duration_ms=item.get(
                    "duration_ms",
                    0,
                ),

                started_at=item["started_at"],

                completed_at=item["completed_at"],

            )

        )

    # Update visual results.
    execution.visual_status = visual_result.get(
        "status",
        "failed",
    )

    execution.visual_verdict = visual_result.get(
        "verdict"
    )

    execution.visual_summary = visual_result.get(
        "summary"
    )

    execution.visual_metrics = json_safe(
        visual_result.get("metrics")
    )

    execution.visual_findings = json_safe(
        visual_result.get("findings", [])
    )

    execution.visual_observations = json_safe(
        visual_result.get("observations", [])
    )

    execution.actual_screenshot_path = (
        visual_result.get(
            "actual_screenshot_path"
        )
    )

    execution.diff_image_path = (
        visual_result.get(
            "diff_image_path"
        )
    )

    execution.comparison_image_path = (
        visual_result.get(
            "comparison_image_path"
        )
    )

    # Update functional results.
    execution.functional_status = (
        functional_result.get(
            "functional_status",
            "failed",
        )
    )

    execution.functional_summary = json_safe(
        functional_result
    )

    execution.total_test_cases = counts.get(
        "total_test_cases",
        len(functional_cases),
    )

    execution.passed_test_cases = counts.get(
        "passed_test_cases",
        0,
    )

    execution.failed_test_cases = counts.get(
        "failed_test_cases",
        0,
    )

    execution.needs_review_test_cases = counts.get(
        "needs_review_test_cases",
        len(functional_cases),
    )

    execution.total_steps = counts.get(
        "total_steps",
        len(all_steps),
    )

    execution.passed_steps = counts.get(
        "passed_steps",
        0,
    )

    execution.failed_steps = counts.get(
        "failed_steps",
        0,
    )

    execution.needs_review_steps = counts.get(
        "needs_review_steps",
        0,
    )

    execution.skipped_steps = counts.get(
        "skipped_steps",
        0,
    )

    visual_failed = (
        execution.visual_status == "failed"
    )

    functional_failed = (
        execution.functional_status == "failed"
    )

    if visual_failed or functional_failed:

        execution.status = "completed_with_errors"

    else:

        execution.status = "completed"

    execution.summary = {

        "screen_id": str(screen.id),

        "screen_name": screen.screen_name,

        "visual": {

            "status": execution.visual_status,

            "verdict": execution.visual_verdict,

            "findings_count": len(
                execution.visual_findings or []
            ),

        },

        "functional": {

            "status": execution.functional_status,

            "counts": counts,

        },

    }

    errors = []

    if visual_result.get("error"):

        errors.append(
            visual_result["error"]
        )

    if functional_result.get("error"):

        errors.append(
            functional_result["error"]
        )

    execution.error_message = (
        "\n".join(errors)
        if errors
        else None
    )

    execution.completed_at = datetime.now(
        timezone.utc
    )

    # Flush execution and functional results first.
    await db.flush()

    # Convert Visual Findings + Functional failures
    # into unified ScreenFinding records.
    finding_summary = await consolidate_screen_findings(
        db,
        execution,
    )

    execution.summary["finding_summary"] = finding_summary
    execution.summary = json_safe(execution.summary)

    await db.commit()

    return {
        "finding_summary": finding_summary, 

        "execution_id": str(execution.id),

        "screen_id": str(screen.id),

        "screen_name": screen.screen_name,

        "status": execution.status,

        "visual": {

            "status": execution.visual_status,

            "verdict": execution.visual_verdict,

            "summary": execution.visual_summary,

            "metrics": execution.visual_metrics,

            "findings": execution.visual_findings,

        },

        "functional": {

            "status": execution.functional_status,

            "counts": counts,

            "test_case_results": (
                functional_result.get(
                    "test_case_results",
                    [],
                )
            ),

        },

    }