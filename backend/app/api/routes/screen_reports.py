import logging
import mimetypes

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from fastapi.responses import FileResponse

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.screen_test_execution import ScreenTestExecution
from app.models.functional_step_result import FunctionalStepResult

from app.reporting.screen_report_generator import (
    generate_screen_report,
    build_screen_report_preview,
    load_screen_report_data,
    get_report_path,
    get_execution_evidence_path,
    resolve_evidence_path,
)


router = APIRouter(
    prefix="/api/screen-executions",
    tags=["Screen Reports"],
)


EXCEL_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "spreadsheetml.sheet"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# REPORT PREVIEW
# --------------------------------------------------

@router.get(
    "/{execution_id}/report/preview",
)
async def preview_screen_report(

    execution_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    try:

        return await build_screen_report_preview(
            db,
            execution_id,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )


# --------------------------------------------------
# GENERATE EXCEL
# --------------------------------------------------

@router.post(
    "/{execution_id}/report",
)
async def generate_screen_excel_report(

    execution_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    try:

        return await generate_screen_report(
            db,
            execution_id,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except Exception as exc:
        logger.exception("Error generating screen Excel report")
        raise HTTPException(
            status_code=500,
            detail=f"Screen Excel report generation failed: {exc}",
        ) from exc


# --------------------------------------------------
# DOWNLOAD EXCEL
# --------------------------------------------------

@router.get(
    "/{execution_id}/report/download",
)
async def download_screen_report(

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
            detail="Screen execution not found.",
        )

    data = await load_screen_report_data(
        db,
        execution_id,
    )

    report_path = get_report_path(
        execution,
        data["screen"],
    )

    if not report_path.exists():

        raise HTTPException(
            status_code=404,
            detail="Generate the report before downloading.",
        )

    return FileResponse(

        path=str(report_path),

        media_type=EXCEL_MEDIA_TYPE,

        filename=report_path.name,

    )


# --------------------------------------------------
# FIGMA / ACTUAL / DIFF IMAGE PREVIEW
# --------------------------------------------------

@router.get(
    "/{execution_id}/report/evidence/{kind}",
)
async def get_screen_report_evidence(

    execution_id: UUID,

    kind: str,

    db: AsyncSession = Depends(get_db),

):

    execution = await db.get(
        ScreenTestExecution,
        execution_id,
    )

    if not execution:

        raise HTTPException(
            status_code=404,
            detail="Screen execution not found.",
        )

    path = get_execution_evidence_path(
        execution,
        kind,
    )

    if not path:

        raise HTTPException(
            status_code=404,
            detail="Evidence image not found.",
        )

    media_type, _ = mimetypes.guess_type(
        str(path)
    )

    return FileResponse(
        path=str(path),
        media_type=media_type or "application/octet-stream",
    )


# --------------------------------------------------
# FUNCTIONAL STEP SCREENSHOT
# --------------------------------------------------

@router.get(
    "/{execution_id}/report/evidence/steps/{step_result_id}",
)
async def get_functional_step_evidence(

    execution_id: UUID,

    step_result_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    execution = await db.get(
        ScreenTestExecution,
        execution_id,
    )

    if not execution:

        raise HTTPException(
            status_code=404,
            detail="Screen execution not found.",
        )

    result = await db.get(
        FunctionalStepResult,
        step_result_id,
    )

    if not result or result.execution_id != execution_id:

        raise HTTPException(
            status_code=404,
            detail="Functional step result not found.",
        )

    path = resolve_evidence_path(
        result.screenshot_path
    )

    if not path:

        raise HTTPException(
            status_code=404,
            detail="Functional screenshot evidence not found.",
        )

    media_type, _ = mimetypes.guess_type(
        str(path)
    )

    return FileResponse(
        path=str(path),
        media_type=media_type or "application/octet-stream",
    )