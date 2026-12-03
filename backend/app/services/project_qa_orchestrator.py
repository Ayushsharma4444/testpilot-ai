import json
import uuid

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.screen import Screen
from app.models.test_run import TestRun
from app.models.test_case_suite import TestCaseSuite
from app.models.screen_test_execution import ScreenTestExecution

from app.services.screen_qa_orchestrator import run_screen_qa


def create_terminal_execution(
    *,
    project_id: UUID,
    test_run_id: UUID,
    screen: Screen,
    suite: TestCaseSuite | None,
    status: str,
    reason: str,
) -> ScreenTestExecution:

    now = datetime.now(timezone.utc)

    return ScreenTestExecution(
        id=uuid.uuid4(),

        project_id=project_id,
        test_run_id=test_run_id,
        screen_id=screen.id,

        suite_id=suite.id if suite else None,

        status=status,

        functional_status=(
            "skipped" if status == "blocked" else "failed"
        ),

        visual_status=(
            "skipped" if status == "blocked" else "failed"
        ),

        browser="chromium",

        viewport={
            "width": screen.viewport_width or 1440,
            "height": screen.viewport_height or 900,
        },

        summary={
            "screen_id": str(screen.id),
            "screen_name": screen.screen_name,
            "reason": reason,
        },

        error_message=reason,

        started_at=now,
        completed_at=now,
    )


async def record_screen_failure(
    *,
    db: AsyncSession,
    project_id: UUID,
    test_run_id: UUID,
    screen: Screen,
    suite: TestCaseSuite | None,
    reason: str,
):

    await db.rollback()

    result = await db.execute(
        select(ScreenTestExecution)
        .where(
            ScreenTestExecution.test_run_id == test_run_id,
            ScreenTestExecution.screen_id == screen.id,
        )
        .order_by(ScreenTestExecution.started_at.desc())
        .limit(1)
    )

    execution = result.scalars().first()

    now = datetime.now(timezone.utc)

    if execution:

        execution.status = "failed"

        execution.error_message = reason

        execution.completed_at = now

        execution.visual_status = (
            "failed"
            if execution.visual_status in ("pending", "running")
            else execution.visual_status
        )

        execution.functional_status = (
            "failed"
            if execution.functional_status == "running"
            else execution.functional_status
        )

        execution.summary = {
            **(execution.summary or {}),
            "orchestration_error": reason,
        }

    else:

        execution = create_terminal_execution(
            project_id=project_id,
            test_run_id=test_run_id,
            screen=screen,
            suite=suite,
            status="failed",
            reason=reason,
        )

        db.add(execution)

    await db.commit()


async def aggregate_project_run(
    *,
    db: AsyncSession,
    test_run: TestRun,
    screens_total: int,
):

    result = await db.execute(
        select(ScreenTestExecution)
        .where(
            ScreenTestExecution.test_run_id == test_run.id
        )
    )

    executions = result.scalars().all()

    total = len(executions)

    completed = sum(
        item.status == "completed"
        for item in executions
    )

    completed_with_errors = sum(
        item.status == "completed_with_errors"
        for item in executions
    )

    failed = sum(
        item.status == "failed"
        for item in executions
    )

    blocked = sum(
        item.status == "blocked"
        for item in executions
    )

    visual_success = sum(
        item.visual_status == "success"
        for item in executions
    )

    visual_mismatch = sum(
        item.visual_verdict == "mismatch"
        for item in executions
    )

    visual_needs_review = sum(
        item.visual_status != "success"
        or item.visual_verdict not in ("match", "mismatch")
        for item in executions
    )

    functional_total = sum(
        item.total_test_cases
        for item in executions
    )

    functional_passed = sum(
        item.passed_test_cases
        for item in executions
    )

    functional_failed = sum(
        item.failed_test_cases
        for item in executions
    )

    functional_needs_review = sum(
        item.needs_review_test_cases
        for item in executions
    )

    functional_total_steps = sum(
        item.total_steps
        for item in executions
    )

    functional_failed_steps = sum(
        item.failed_steps
        for item in executions
    )

    functional_skipped_steps = sum(
        item.skipped_steps
        for item in executions
    )

    if visual_mismatch:

        visual_verdict = "mismatch"

    elif (
        total > 0
        and visual_success == total
        and all(
            item.visual_verdict == "match"
            for item in executions
        )
    ):

        visual_verdict = "match"

    else:

        visual_verdict = "needs_review"

    if functional_failed:

        functional_status = "failed"

    elif functional_needs_review:

        functional_status = "needs_review"

    elif functional_total and functional_passed == functional_total:

        functional_status = "passed"

    else:

        functional_status = "partial"

    if completed == 0 and completed_with_errors == 0:

        run_status = "failed"

    elif failed or blocked or completed_with_errors:

        run_status = "completed_with_errors"

    else:

        run_status = "completed"

    summary = {
        "total_screens": screens_total,

        "executed_screens": total,

        "completed_screens": completed,

        "completed_with_errors": completed_with_errors,

        "failed_screens": failed,

        "blocked_screens": blocked,

        "visual": {
            "successful": visual_success,
            "mismatched": visual_mismatch,
            "needs_review": visual_needs_review,
            "verdict": visual_verdict,
        },

        "functional": {
            "total_test_cases": functional_total,
            "passed": functional_passed,
            "failed": functional_failed,
            "needs_review": functional_needs_review,
            "total_steps": functional_total_steps,
            "failed_steps": functional_failed_steps,
            "skipped_steps": functional_skipped_steps,
            "status": functional_status,
        },
    }

    test_run.status = run_status

    test_run.visual_verdict = visual_verdict

    test_run.functional_status = functional_status

    test_run.total_frames = screens_total

    test_run.compared_frames = visual_success

    test_run.functional_total = functional_total

    test_run.functional_passed = functional_passed

    test_run.functional_failed = functional_failed

    # functional_skipped counts are not available at test-case
    # level in the current child model. Keep step counts in metrics.
    test_run.functional_skipped = 0

    test_run.metrics = summary

    test_run.summary = json.dumps(
        summary,
        ensure_ascii=False,
    )

    test_run.completed_at = datetime.now(timezone.utc)

    await db.commit()

    return summary


async def run_project_qa(
    *,
    db: AsyncSession,
    project: Project,
    runtime_data: dict[str, str],
    screen_ids: list[UUID] | None = None,
) -> dict:

    project_id = project.id

    screen_query = (
        select(Screen)
        .where(
            Screen.project_id == project_id,
            Screen.is_enabled.is_(True),
        )
        .order_by(Screen.screen_name.asc())
    )

    if screen_ids is not None:

        if not screen_ids:
            raise ValueError(
                "At least one screen ID must be provided."
            )

        if len(screen_ids) != len(set(screen_ids)):
            raise ValueError(
                "Duplicate screen IDs are not allowed."
            )

        screen_query = screen_query.where(
            Screen.id.in_(screen_ids)
        )

    screen_result = await db.execute(screen_query)

    screens = screen_result.scalars().all()

    if screen_ids is not None:

        found_ids = {screen.id for screen in screens}

        missing_ids = set(screen_ids) - found_ids

        if missing_ids:
            raise ValueError(
                "Some screens do not belong to this project "
                "or are disabled: "
                + ", ".join(str(item) for item in missing_ids)
            )

    if not screens:
        raise ValueError(
            "No enabled screens found in this project."
        )

    screens = screen_result.scalars().all()

    if not screens:

        raise ValueError(
            "No enabled screens found in this project."
        )

    test_run = TestRun(
        id=uuid.uuid4(),

        project_id=project_id,

        status="running",

        total_frames=len(screens),

        started_at=datetime.now(timezone.utc),

        metrics={
            "total_screens": len(screens),
            "execution_mode": "sequential",
        },
    )

    db.add(test_run)

    await db.commit()

    await db.refresh(test_run)

    test_run_id = test_run.id

    screen_results = []

    for screen in screens:

        screen_id = screen.id

        screen_name = screen.screen_name

        suite_result = await db.execute(
            select(TestCaseSuite)
            .where(
                TestCaseSuite.screen_id == screen_id,
                TestCaseSuite.status == "active",
            )
        )

        active_suites = suite_result.scalars().all()

        suite = (
            active_suites[0]
            if len(active_suites) == 1
            else None
        )

        if not suite:

            reason = (
                "No active test case suite found."
                if len(active_suites) == 0
                else "Multiple active test case suites found."
            )

            db.add(
                create_terminal_execution(
                    project_id=project_id,
                    test_run_id=test_run_id,
                    screen=screen,
                    suite=None,
                    status="blocked",
                    reason=reason,
                )
            )

            await db.commit()

            screen_results.append({
                "screen_id": str(screen_id),
                "screen_name": screen_name,
                "status": "blocked",
                "reason": reason,
            })

            continue

        try:

            result = await run_screen_qa(
                db=db,

                project=project,

                screen=screen,

                suite=suite,

                runtime_data=runtime_data,

                test_run_id=test_run_id,
            )

            screen_results.append(result)

        except Exception as exc:

            reason = str(exc)[:1500]

            try:

                await record_screen_failure(
                    db=db,
                    project_id=project_id,
                    test_run_id=test_run_id,
                    screen=screen,
                    suite=suite,
                    reason=reason,
                )

            except Exception:

                await db.rollback()

                raise

            screen_results.append({
                "screen_id": str(screen_id),
                "screen_name": screen_name,
                "status": "failed",
                "error": reason,
            })

    summary = await aggregate_project_run(
        db=db,
        test_run=test_run,
        screens_total=len(screens),
    )

    return {
        "test_run_id": str(test_run_id),
        "project_id": str(project_id),
        "status": test_run.status,
        "summary": summary,
        "screens": screen_results,
    }