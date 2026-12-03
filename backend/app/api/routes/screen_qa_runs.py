import logging

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import BaseModel, Field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.project import Project
from app.models.screen import Screen
from app.models.test_case_suite import TestCaseSuite
from app.models.screen_test_execution import ScreenTestExecution

from app.services.screen_qa_orchestrator import (
    run_screen_qa,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api",
    tags=["Unified Screen QA"],
)


class StartScreenQARunRequest(BaseModel):

    runtime_data: dict[str, str] = Field(
        default_factory=dict,
    )


@router.post(
    "/screens/{screen_id}/qa-runs",
)
async def start_screen_qa_run(

    screen_id: UUID,

    payload: StartScreenQARunRequest,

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
            detail="Screen is disabled.",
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

    try:

        result = await run_screen_qa(

            db=db,

            project=project,

            screen=screen,

            suite=suite,

            runtime_data=payload.runtime_data,

        )

        return {

            "status": "completed",

            "message": (
                "Visual and functional testing completed."
            ),

            **result,

        }

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except Exception as exc:
        logger.exception("Screen QA execution failed")
        raise HTTPException(
            status_code=500,
            detail=f"Screen QA execution failed: {exc}",
        ) from exc


@router.get(
    "/screens/{screen_id}/qa-runs",
)
async def get_screen_qa_runs(

    screen_id: UUID,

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

    result = await db.execute(

        select(ScreenTestExecution)

        .where(
            ScreenTestExecution.screen_id == screen_id
        )

        .order_by(
            ScreenTestExecution.started_at.desc()
        )

    )

    executions = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_runs": len(executions),

        "runs": [

            {

                "execution_id": str(item.id),

                "status": item.status,

                "visual_status": item.visual_status,

                "visual_verdict": item.visual_verdict,

                "functional_status": item.functional_status,

                "passed_test_cases": item.passed_test_cases,

                "failed_test_cases": item.failed_test_cases,

                "visual_findings": len(
                    item.visual_findings or []
                ),

                "started_at": item.started_at.isoformat(),

                "completed_at": (

                    item.completed_at.isoformat()

                    if item.completed_at

                    else None

                ),

            }

            for item in executions

        ],

    }