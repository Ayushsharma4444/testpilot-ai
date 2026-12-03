import hashlib
import json
import uuid
import zipfile

from io import BytesIO
from pathlib import Path
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation

from fastapi import (
    APIRouter,
    Depends,
    File,
    UploadFile,
    HTTPException,
    status,
)

from fastapi.responses import StreamingResponse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models import (
    Project,
    TestCaseSuite,
    TestCase,
    TestStep,
)

from app.testcases.excel_parser import (
    parse_test_case_workbook,
)

from starlette.concurrency import run_in_threadpool


router = APIRouter(
    prefix="/api",
    tags=["Test Case Management"],
)


BACKEND_DIR = Path(__file__).resolve().parents[3]
PROJECT_DIR = BACKEND_DIR.parent

STORAGE_DIR = PROJECT_DIR / "storage"

MAX_FILE_SIZE = 10 * 1024 * 1024


# --------------------------------------------------
# FILE READER
# --------------------------------------------------

async def read_upload(file: UploadFile):

    filename = Path(
        (file.filename or "").replace("\\", "/")
    ).name

    if not filename.lower().endswith(".xlsx"):

        raise HTTPException(
            status_code=415,
            detail="Only .xlsx Excel files are supported.",
        )

    content = bytearray()

    while True:

        chunk = await file.read(1024 * 1024)

        if not chunk:
            break

        content.extend(chunk)

        if len(content) > MAX_FILE_SIZE:

            raise HTTPException(
                status_code=413,
                detail="Maximum Excel upload size is 10 MB.",
            )

    if not content:

        raise HTTPException(
            status_code=400,
            detail="Uploaded Excel file is empty.",
        )

    if not zipfile.is_zipfile(BytesIO(content)):

        raise HTTPException(
            status_code=415,
            detail="Invalid XLSX workbook.",
        )

    return filename, bytes(content)


# --------------------------------------------------
# PARSE + SAVE PREVIEW
# --------------------------------------------------

async def create_suite_preview(
    project_id,
    filename,
    content,
    db,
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

    parsed = await run_in_threadpool(
        parse_test_case_workbook,
        content,
    )

    if not parsed["valid"]:

        raise HTTPException(
            status_code=422,
            detail={
                "message": "Excel validation failed.",
                "errors": parsed["errors"],
                "warnings": parsed["warnings"],
            },
        )

    suite_id = uuid.uuid4()

    file_hash = hashlib.sha256(
        content
    ).hexdigest()

    safe_storage_path = (
        STORAGE_DIR
        / "projects"
        / str(project_id)
        / "test-case-suites"
        / str(suite_id)
    )

    safe_storage_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_file = safe_storage_path / "test_cases.xlsx"

    relative_path = stored_file.relative_to(
        PROJECT_DIR
    )

    suite = TestCaseSuite(

        id=suite_id,

        project_id=project_id,

        original_filename=filename,

        stored_path=str(relative_path),

        file_sha256=file_hash,

        sheet_name=parsed["sheet_name"],

        status="pending_review",

        total_test_cases=parsed["total_test_cases"],

        total_steps=parsed["total_steps"],

        preview_data={
            "cases": parsed["cases"],
        },
    )

    try:

        await run_in_threadpool(
            stored_file.write_bytes,
            content,
        )

        db.add(suite)

        await db.commit()

        await db.refresh(suite)

    except Exception:

        await db.rollback()

        if stored_file.exists():
            stored_file.unlink()

        raise

    return {
        "suite_id": str(suite.id),
        "project_id": str(project_id),
        "filename": filename,
        "status": suite.status,
        "sheet_name": parsed["sheet_name"],
        "total_test_cases": parsed["total_test_cases"],
        "total_steps": parsed["total_steps"],
        "warnings": parsed["warnings"],
        "cases": parsed["cases"],
    }


# --------------------------------------------------
# UPLOAD FOR EXISTING PROJECT
# --------------------------------------------------

@router.post(
    "/projects/{project_id}/test-case-suites/preview"
)
async def upload_test_case_preview(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):

    filename, content = await read_upload(file)

    return await create_suite_preview(
        project_id,
        filename,
        content,
        db,
    )


# --------------------------------------------------
# LIST PROJECT TEST CASE SUITES
# --------------------------------------------------

@router.get(
    "/projects/{project_id}/test-case-suites"
)
async def list_test_case_suites(
    project_id: uuid.UUID,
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

    result = await db.scalars(
        select(TestCaseSuite)
        .where(
            TestCaseSuite.project_id == project_id
        )
        .order_by(
            TestCaseSuite.created_at.desc()
        )
    )

    suites = result.all()

    return [
        {
            "suite_id": str(suite.id),
            "filename": suite.original_filename,
            "status": suite.status,
            "total_test_cases": suite.total_test_cases,
            "total_steps": suite.total_steps,
            "created_at": suite.created_at,
        }
        for suite in suites
    ]


# --------------------------------------------------
# GET PREVIEW
# --------------------------------------------------

@router.get(
    "/test-case-suites/{suite_id}"
)
async def get_test_case_suite(
    suite_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    suite = await db.get(
        TestCaseSuite,
        suite_id,
    )

    if not suite:

        raise HTTPException(
            status_code=404,
            detail="Test case suite not found.",
        )

    return {
        "suite_id": str(suite.id),
        "project_id": str(suite.project_id),
        "filename": suite.original_filename,
        "status": suite.status,
        "total_test_cases": suite.total_test_cases,
        "total_steps": suite.total_steps,
        "cases": suite.preview_data.get("cases", []),
    }


# --------------------------------------------------
# CONFIRM + SAVE TEST CASES
# --------------------------------------------------

@router.post(
    "/test-case-suites/{suite_id}/confirm"
)
async def confirm_test_case_suite(
    suite_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):

    suite = await db.get(
        TestCaseSuite,
        suite_id,
    )

    if not suite:

        raise HTTPException(
            status_code=404,
            detail="Test case suite not found.",
        )

    if suite.status == "active":

        return {
            "status": "already_confirmed",
            "suite_id": str(suite.id),
            "total_test_cases": suite.total_test_cases,
            "total_steps": suite.total_steps,
        }

    if suite.status != "pending_review":

        raise HTTPException(
            status_code=409,
            detail=f"Cannot confirm suite with status {suite.status}.",
        )

    cases_data = suite.preview_data.get(
        "cases",
        [],
    )

    if not cases_data:

        raise HTTPException(
            status_code=422,
            detail="No test cases available.",
        )

    # Previous active suite becomes superseded.
    previous_suites = await db.scalars(
        select(TestCaseSuite).where(
            TestCaseSuite.project_id == suite.project_id,
            TestCaseSuite.status == "active",
        )
    )

    for previous in previous_suites:

        previous.status = "superseded"

    try:

        for case_data in cases_data:

            test_case = TestCase(

                suite_id=suite.id,

                traceability_id=case_data[
                    "traceability_id"
                ],

                test_scenario=case_data[
                    "test_scenario"
                ],

                dr_no=case_data["dr_no"],

                priority=case_data["priority"],

                severity=case_data["severity"],

                team=case_data["team"],
            )

            db.add(test_case)

            await db.flush()

            for step_data in case_data["steps"]:

                step = TestStep(

                    test_case_id=test_case.id,

                    step_no=step_data["step_no"],

                    test_step=step_data["test_step"],

                    expected_result=step_data[
                        "expected_result"
                    ],
                )

                db.add(step)

        suite.status = "active"

        suite.confirmed_at = datetime.now(
            timezone.utc
        )

        await db.commit()

    except Exception:

        await db.rollback()

        raise

    return {
        "status": "confirmed",
        "suite_id": str(suite.id),
        "project_id": str(suite.project_id),
        "total_test_cases": suite.total_test_cases,
        "total_steps": suite.total_steps,
        "message": "Test cases saved successfully.",
    }


# --------------------------------------------------
# DOWNLOAD SINGLE-SHEET TEMPLATE
# --------------------------------------------------

@router.get(
    "/test-case-template"
)
async def download_test_case_template():

    workbook = Workbook()

    sheet = workbook.active

    sheet.title = "TestCases"

    headers = [
        "TEST_tracebility_id",
        "test_scenerio",
        "DR_No",
        "step_no",
        "test_step",
        "expected_result",
        "priority",
        "severity",
        "Team",
    ]

    sheet.append(headers)

    # Professional header styling.
    for cell in sheet[1]:

        cell.font = Font(
            bold=True,
            color="FFFFFF",
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="334155",
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

    sheet.row_dimensions[1].height = 30

    widths = [
        24,
        28,
        16,
        12,
        45,
        45,
        16,
        16,
        20,
    ]

    for index, width in enumerate(widths, start=1):

        sheet.column_dimensions[
            chr(64 + index)
        ].width = width

    sheet.freeze_panes = "A2"

    sheet.auto_filter.ref = "A1:I5001"

    # Priority dropdown.
    priority_validation = DataValidation(
        type="list",
        formula1='"P1,P2,P3,P4,Critical,High,Medium,Low"',
        allow_blank=True,
    )

    # Severity dropdown.
    severity_validation = DataValidation(
        type="list",
        formula1='"Critical,High,Medium,Low"',
        allow_blank=True,
    )

    sheet.add_data_validation(
        priority_validation
    )

    sheet.add_data_validation(
        severity_validation
    )

    priority_validation.add("G2:G5001")

    severity_validation.add("H2:H5001")

    output = BytesIO()

    workbook.save(output)

    workbook.close()

    output.seek(0)

    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": (
                'attachment; filename="TestPilot_TestCases_Template.xlsx"'
            ),
        },
    )