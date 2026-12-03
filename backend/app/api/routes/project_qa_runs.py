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
from app.models.test_run import TestRun
from app.models.screen_test_execution import ScreenTestExecution

from app.services.project_qa_orchestrator import run_project_qa


router = APIRouter(
    prefix="/api",
    tags=["Project QA Runs"],
)


class StartProjectQARunRequest(BaseModel):

    runtime_data: dict[str, str] = Field(
        default_factory=dict,
    )


@router.post(
    "/projects/{project_id}/qa-runs",
)
async def start_project_qa_run(

    project_id: UUID,

    payload: StartProjectQARunRequest,

    db: AsyncSession = Depends(get_db),

):

    project = await db.get(
        Project,
        project_id,
    )

    if not project:

        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    try:

        return await run_project_qa(
            db=db,
            project=project,
            runtime_data=payload.runtime_data,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except Exception as exc:

        await db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Project QA execution failed.",
        ) from exc


@router.get(
    "/projects/{project_id}/qa-runs/{test_run_id}",
)
async def get_project_qa_run(

    project_id: UUID,

    test_run_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    test_run = await db.get(
        TestRun,
        test_run_id,
    )

    if not test_run or test_run.project_id != project_id:

        raise HTTPException(
            status_code=404,
            detail="Test run not found.",
        )

    result = await db.execute(
        select(ScreenTestExecution)
        .where(
            ScreenTestExecution.test_run_id == test_run_id
        )
        .order_by(ScreenTestExecution.started_at.asc())
    )

    executions = result.scalars().all()

    return {
        "test_run_id": str(test_run.id),
        "project_id": str(project_id),
        "status": test_run.status,
        "summary": test_run.metrics,
        "screens": [
            {
                "execution_id": str(item.id),
                "screen_id": str(item.screen_id),
                "status": item.status,
                "visual_status": item.visual_status,
                "visual_verdict": item.visual_verdict,
                "functional_status": item.functional_status,
                "total_test_cases": item.total_test_cases,
                "passed_test_cases": item.passed_test_cases,
                "failed_test_cases": item.failed_test_cases,
                "needs_review_test_cases": item.needs_review_test_cases,
                "error_message": item.error_message,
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