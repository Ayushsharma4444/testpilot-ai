import uuid

from datetime import datetime, timezone
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db

from app.models.project import Project
from app.models.screen import Screen
from app.models.test_case_suite import TestCaseSuite
from app.models.test_case import TestCase, TestStep

from app.models.test_step_plan import TestStepPlan

from app.models.screen_test_execution import ScreenTestExecution
from app.models.functional_step_result import FunctionalStepResult

from app.browser.functional_executor import (
    execute_screen_functional_tests,
    FunctionalExecutionError,
)


router = APIRouter(
    prefix="/api",
    tags=["Functional Execution"],
)


class FunctionalExecutionRequest(BaseModel):

    runtime_data: dict[str, str] = Field(
        default_factory=dict,
    )

    @field_validator("runtime_data")
    @classmethod
    def validate_runtime_data(cls, value):

        if len(value) > 100:

            raise ValueError(
                "Maximum 100 runtime data fields allowed."
            )

        for key, item in value.items():

            if len(key) > 100 or len(item) > 2000:

                raise ValueError(
                    "Runtime data field exceeds allowed size."
                )

        return value


def get_application_base_url(
    project: Project,
) -> str | None:

    # Reuse the URL field already present in your Project model.
    candidates = (
        "application_url",
        "app_url",
        "base_url",
        "website_url",
        "url",
    )

    for name in candidates:

        value = getattr(
            project,
            name,
            None,
        )

        if isinstance(value, str) and value.strip():

            return value.strip().rstrip("/")

    return None


@router.post(
    "/screens/{screen_id}/functional-executions",
)
async def execute_screen_functional_tests_api(

    screen_id: UUID,

    payload: FunctionalExecutionRequest,

    db: AsyncSession = Depends(get_db),

):

    screen = await db.get(
        Screen,
        screen_id,
    )

    if not screen:

        raise HTTPException(
            status_code=404,
            detail="Screen not found.",
        )

    if not screen.is_enabled:

        raise HTTPException(
            status_code=409,
            detail="This screen is disabled for testing.",
        )

    if not screen.app_route:

        raise HTTPException(
            status_code=409,
            detail="Application route is not configured.",
        )

    project = await db.get(
        Project,
        screen.project_id,
    )

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    base_url = get_application_base_url(
        project
    )

    if not base_url:

        raise HTTPException(
            status_code=409,
            detail=(
                "Project application URL is missing. "
                "Configure its base application URL first."
            ),
        )

    suite_result = await db.execute(

        select(TestCaseSuite).where(

            TestCaseSuite.screen_id == screen_id,

            TestCaseSuite.status == "active",

        )

    )

    suite = suite_result.scalar_one_or_none()

    if not suite:

        raise HTTPException(
            status_code=409,
            detail="No active test case suite found.",
        )

    case_result = await db.execute(

        select(TestCase)

        .options(
            selectinload(TestCase.steps)
        )

        .where(
            TestCase.suite_id == suite.id
        )

        .order_by(
            TestCase.traceability_id
        )

    )

    cases = case_result.scalars().all()

    if not cases:

        raise HTTPException(
            status_code=404,
            detail="No test cases found in the active suite.",
        )

    if len(cases) > 100:

        raise HTTPException(
            status_code=413,
            detail="Maximum 100 test cases per execution.",
        )

    all_steps = [

        step

        for case in cases

        for step in case.steps

    ]

    if len(all_steps) > 500:

        raise HTTPException(
            status_code=413,
            detail="Maximum 500 steps per execution.",
        )

    step_ids = [
        step.id
        for step in all_steps
    ]

    plan_result = await db.execute(

        select(TestStepPlan)

        .where(
            TestStepPlan.test_step_id.in_(step_ids)
        )

        .order_by(
            TestStepPlan.version.desc()
        )

    )

    latest_plans = {}

    for plan in plan_result.scalars().all():

        if plan.test_step_id not in latest_plans:

            latest_plans[plan.test_step_id] = plan

    approved_plan_count = sum(

        1

        for step in all_steps

        if (

            latest_plans.get(step.id)

            and latest_plans[step.id].plan_status == "approved"

            and latest_plans[step.id].approved_at is not None

        )

    )

    if not approved_plan_count:

        raise HTTPException(
            status_code=409,
            detail=(
                "No approved execution plans found. "
                "Generate and approve execution plans before running tests."
            ),
        )

    viewport = {

        "width": screen.viewport_width or 1440,

        "height": screen.viewport_height or 900,

    }

    execution_id = uuid.uuid4()

    execution = ScreenTestExecution(

        id=execution_id,

        project_id=screen.project_id,

        screen_id=screen.id,

        suite_id=suite.id,

        status="running",

        functional_status="running",

        visual_status="pending",

        browser="chromium",

        viewport=viewport,

        total_test_cases=len(cases),

        total_steps=len(all_steps),

        started_at=datetime.now(timezone.utc),

    )

    db.add(execution)

    await db.commit()

    test_case_payloads = []

    for case in cases:

        step_payloads = []

        for step in sorted(
            case.steps,
            key=lambda item: item.step_no,
        ):

            plan = latest_plans.get(step.id)

            step_payloads.append({

                "id": str(step.id),

                "step_no": step.step_no,

                "test_step": step.test_step,

                "expected_result": step.expected_result,

                "plan": (

                    {

                        "id": str(plan.id),

                        "status": plan.plan_status,

                        "approved": (

                            plan.approved_at is not None

                        ),

                        "actions": (

                            plan.plan_json.get(
                                "actions",
                                [],
                            )

                        ),

                    }

                    if plan

                    else None

                ),

            })

        test_case_payloads.append({

            "id": str(case.id),

            "traceability_id": case.traceability_id,

            "scenario": case.scenario,

            "steps": step_payloads,

        })

    try:

        result = await execute_screen_functional_tests(

            execution_id=str(execution.id),

            base_url=base_url,

            screen_route=screen.app_route,

            viewport=viewport,

            test_cases=test_case_payloads,

            runtime_data=payload.runtime_data,

        )

        for item in result["step_results"]:

            db.add(

                FunctionalStepResult(

                    id=uuid.uuid4(),

                    execution_id=execution.id,

                    test_case_id=UUID(
                        item["test_case_id"]
                    ),

                    test_step_id=UUID(
                        item["test_step_id"]
                    ),

                    plan_id=(
                        UUID(item["plan_id"])
                        if item["plan_id"]
                        else None
                    ),

                    status=item["status"],

                    expected_result=item["expected_result"],

                    actual_result=item["actual_result"],

                    action_results=item["action_results"],

                    error_message=item["error_message"],

                    screenshot_path=item["screenshot_path"],

                    duration_ms=item["duration_ms"],

                    started_at=item["started_at"],

                    completed_at=item["completed_at"],

                )

            )

        counts = result["counts"]

        execution.functional_status = (
            result["functional_status"]
        )

        execution.status = "completed"

        execution.total_test_cases = (
            counts["total_test_cases"]
        )

        execution.passed_test_cases = (
            counts["passed_test_cases"]
        )

        execution.failed_test_cases = (
            counts["failed_test_cases"]
        )

        execution.needs_review_test_cases = (
            counts["needs_review_test_cases"]
        )

        execution.total_steps = (
            counts["total_steps"]
        )

        execution.passed_steps = (
            counts["passed_steps"]
        )

        execution.failed_steps = (
            counts["failed_steps"]
        )

        execution.needs_review_steps = (
            counts["needs_review_steps"]
        )

        execution.skipped_steps = (
            counts["skipped_steps"]
        )

        execution.summary = result

        execution.completed_at = datetime.now(
            timezone.utc
        )

        await db.commit()

        return {

            "status": execution.status,

            "execution_id": str(execution.id),

            "screen_id": str(screen.id),

            "screen_name": screen.screen_name,

            "functional_status": execution.functional_status,

            "counts": counts,

            "test_case_results": (
                result["test_case_results"]
            ),

            "message": (
                "Functional execution completed."
            ),

        }

    except Exception as exc:

        await db.rollback()

        execution = await db.get(
            ScreenTestExecution,
            execution_id,
        )

        if execution:

            execution.status = "failed"

            execution.functional_status = "failed"

            execution.error_message = str(exc)[:2000]

            execution.completed_at = datetime.now(
                timezone.utc
            )

            await db.commit()

        raise HTTPException(

            status_code=500,

            detail=(
                "Functional execution failed. "
                "Check execution logs and browser configuration."
            ),

        ) from exc


@router.get(
    "/screen-executions/{execution_id}",
)
async def get_screen_execution(

    execution_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    execution = await db.get(
        ScreenTestExecution,
        execution_id,
    )

    if not execution:

        raise HTTPException(
            status_code=404,
            detail="Execution not found.",
        )

    result = await db.execute(
        select(
            FunctionalStepResult,
            TestCase,
            TestStep,
        )
        .join(
            TestCase,
            TestCase.id == FunctionalStepResult.test_case_id,
        )
        .join(
            TestStep,
            TestStep.id == FunctionalStepResult.test_step_id,
        )
        .where(
            FunctionalStepResult.execution_id == execution_id
        )
        .order_by(
            TestCase.traceability_id,
            TestStep.step_no,
        )
    )

    rows = result.all()

    return {

        "execution_id": str(execution.id),

        "screen_id": str(execution.screen_id),

        "suite_id": str(execution.suite_id),

        "status": execution.status,

        "functional_status": execution.functional_status,

        "visual_status": execution.visual_status,
        "started_at": (
            execution.started_at.isoformat()
            if execution.started_at else None
        ),

        "completed_at": (
            execution.completed_at.isoformat()
            if execution.completed_at else None
        ),

        "browser": execution.browser,
        "viewport": execution.viewport,

        "counts": {

            "total_test_cases": execution.total_test_cases,

            "passed_test_cases": execution.passed_test_cases,

            "failed_test_cases": execution.failed_test_cases,

            "needs_review_test_cases": execution.needs_review_test_cases,

            "total_steps": execution.total_steps,

            "passed_steps": execution.passed_steps,

            "failed_steps": execution.failed_steps,

            "needs_review_steps": execution.needs_review_steps,

            "skipped_steps": execution.skipped_steps,

        },

        "summary": execution.summary,
        "error_message": execution.error_message,

        "visual": {
            "status": execution.visual_status,
            "verdict": execution.visual_verdict,
            "summary": execution.visual_summary,
            "metrics": execution.visual_metrics or {},
            "findings": execution.visual_findings or [],
            "observations": execution.visual_observations or [],
        },

        "step_results": [

            {
                "id": str(item.id),

                "test_case_id": str(case.id),
                "traceability_id": case.traceability_id,
                "scenario": case.scenario,
                "dr_no": case.dr_no,
                "priority": case.priority,
                "severity": case.severity,

                "test_step_id": str(step.id),
                "step_no": step.step_no,
                "test_step": step.test_step,

                "status": item.status,

                "expected_result": item.expected_result,
                "actual_result": item.actual_result,

                "error_message": item.error_message,
                "action_results": item.action_results,

                "screenshot_path": item.screenshot_path,
                "duration_ms": item.duration_ms,

                "started_at": (
                    item.started_at.isoformat()
                    if item.started_at else None
                ),

                "completed_at": (
                    item.completed_at.isoformat()
                    if item.completed_at else None
            ),
            }

            for item, case, step in rows

        ],

    }