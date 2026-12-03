from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from fastapi.responses import FileResponse

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.test_run import TestRun

from app.reporting.project_report_bundle import (
    generate_project_report_bundle,
    get_project_report_zip_path,
)


router = APIRouter(
    prefix="/api/projects",
    tags=["Project Reports"],
)


@router.post(
    "/{project_id}/qa-runs/{test_run_id}/reports",
)
async def generate_project_reports(

    project_id: UUID,

    test_run_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    try:

        return await generate_project_report_bundle(
            db=db,
            project_id=project_id,
            test_run_id=test_run_id,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Project report generation failed.",
        ) from exc


@router.get(
    "/{project_id}/qa-runs/{test_run_id}/reports.zip",
)
async def download_project_reports(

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

    zip_path = get_project_report_zip_path(
        project_id,
        test_run_id,
    )

    if not zip_path.exists():

        raise HTTPException(
            status_code=404,
            detail="Generate the project reports before downloading.",
        )

    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=zip_path.name,
    )