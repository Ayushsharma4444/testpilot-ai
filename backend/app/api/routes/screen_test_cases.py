import hashlib
import uuid
import zipfile

from io import BytesIO
from pathlib import Path
from uuid import UUID

from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
)
from openpyxl.worksheet.datavalidation import DataValidation

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)

from fastapi.concurrency import run_in_threadpool

from fastapi.responses import StreamingResponse

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.screen import Screen
from app.models.screen_document import ScreenDocument
from app.models.test_case_suite import TestCaseSuite
from app.models.test_case import TestCase, TestStep
from app.models.requirement import Requirement

from app.testcases.excel_parser import (
    parse_test_case_workbook,
)

from app.services.test_case_coverage import (
    build_test_case_coverage,
)


router = APIRouter(
    prefix="/api",
    tags=["Screen Test Cases"],
)


PROJECT_ROOT = Path(__file__).resolve().parents[4]

STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "projects"
).resolve()

MAX_FILE_SIZE = 10 * 1024 * 1024

EXCEL_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "spreadsheetml.sheet"
)


async def read_xlsx_upload(
    file: UploadFile,
) -> tuple[str, bytes]:

    filename = (
        file.filename or ""
    ).replace("\\", "/").split("/")[-1]

    if not filename.lower().endswith(".xlsx"):

        raise HTTPException(
            status_code=415,
            detail="Only .xlsx files are supported.",
        )

    content = bytearray()

    try:

        while True:

            chunk = await file.read(
                1024 * 1024
            )

            if not chunk:
                break

            content.extend(chunk)

            if len(content) > MAX_FILE_SIZE:

                raise HTTPException(
                    status_code=413,
                    detail="Maximum Excel file size is 10 MB.",
                )

    finally:

        await file.close()

    if not content:

        raise HTTPException(
            status_code=400,
            detail="Excel file is empty.",
        )

    try:

        with zipfile.ZipFile(
            BytesIO(content)
        ) as archive:

            filenames = set(
                archive.namelist()
            )

            if (
                "xl/workbook.xml" not in filenames
                or "[Content_Types].xml" not in filenames
            ):

                raise HTTPException(
                    status_code=415,
                    detail="Invalid XLSX workbook.",
                )

            total_uncompressed = sum(
                item.file_size
                for item in archive.infolist()
            )

            if total_uncompressed > 80 * 1024 * 1024:

                raise HTTPException(
                    status_code=413,
                    detail="Uncompressed workbook is too large.",
                )

    except zipfile.BadZipFile:

        raise HTTPException(
            status_code=415,
            detail="Uploaded file is not a valid XLSX archive.",
        )

    return filename, bytes(content)


def create_test_case_template() -> bytes:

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

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="243B64",
    )

    for cell in sheet[1]:

        cell.font = Font(
            bold=True,
            color="FFFFFF",
            size=10,
        )

        cell.fill = header_fill

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

    widths = {
        "A": 24,
        "B": 30,
        "C": 15,
        "D": 12,
        "E": 42,
        "F": 42,
        "G": 15,
        "H": 15,
        "I": 20,
    }

    for column, width in widths.items():

        sheet.column_dimensions[column].width = width

    sheet.row_dimensions[1].height = 30

    sheet.freeze_panes = "A2"

    sheet.auto_filter.ref = "A1:I1"

    for cell, comment in {

        "A1": "Unique test case ID. Example: TC001",

        "B1": "Test scenario. Repeat for every step.",

        "C1": "Related DR reference. Example: DR001",

        "D1": "Step number starting from 1.",

        "E1": "Action to perform.",

        "F1": "Expected application behaviour.",

        "G1": "Priority: P1, P2, P3 or P4 (also accepts Critical, High, Medium or Low).",

        "H1": "Critical, High, Medium or Low.",

        "I1": "Responsible team.",

    }.items():

        from openpyxl.comments import Comment

        sheet[cell].comment = Comment(
            comment,
            "TestPilot AI",
        )

    priority_validation = DataValidation(
        type="list",
        formula1='"P1,P2,P3,P4,Critical,High,Medium,Low"',
    )

    sheet.add_data_validation(
        priority_validation
    )

    priority_validation.add(
        "G2:G5001"
    )

    severity_validation = DataValidation(
        type="list",
        formula1='"Critical,High,Medium,Low"',
    )

    sheet.add_data_validation(
        severity_validation
    )

    severity_validation.add(
        "H2:H5001"
    )

    step_validation = DataValidation(
        type="whole",
        operator="greaterThan",
        formula1="0",
    )

    sheet.add_data_validation(
        step_validation
    )

    step_validation.add(
        "D2:D5001"
    )

    output = BytesIO()

    workbook.save(output)

    workbook.close()

    return output.getvalue()


def serialize_suite(
    suite: TestCaseSuite,
) -> dict:

    preview = suite.preview_data or {}

    return {

        "suite_id": str(suite.id),

        "screen_id": str(suite.screen_id),

        "status": suite.status,

        "filename": suite.original_filename,

        "total_test_cases": suite.total_test_cases,

        "total_steps": suite.total_steps,

        "coverage": preview.get(
            "coverage",
            {},
        ),

        "created_at": suite.created_at.isoformat(),

        "confirmed_at": (
            suite.confirmed_at.isoformat()
            if suite.confirmed_at
            else None
        ),

    }


@router.get(
    "/test-case-template",
)
async def download_test_case_template():

    content = create_test_case_template()

    return StreamingResponse(

        BytesIO(content),

        media_type=EXCEL_CONTENT_TYPE,

        headers={

            "Content-Disposition":
                'attachment; filename="testpilot_test_cases_template.xlsx"'

        },

    )


@router.post(
    "/screens/{screen_id}/documents/test-cases",
)
async def upload_screen_test_cases(

    screen_id: UUID,

    file: UploadFile = File(...),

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

    original_filename, content = (
        await read_xlsx_upload(file)
    )

    parse_result = await run_in_threadpool(
        parse_test_case_workbook,
        content,
    )

    if not parse_result["valid"]:

        raise HTTPException(

            status_code=422,

            detail={

                "message": "Excel validation failed.",

                "errors": parse_result["errors"],

                "warnings": parse_result["warnings"],

            },

        )

    file_hash = hashlib.sha256(
        content
    ).hexdigest()

    duplicate_result = await db.execute(

        select(ScreenDocument).where(

            ScreenDocument.screen_id == screen_id,

            ScreenDocument.document_type == "test_cases_xlsx",

            ScreenDocument.sha256 == file_hash,

        )

    )

    existing_document = (
        duplicate_result.scalar_one_or_none()
    )

    if existing_document:

        existing_suite_result = await db.execute(

            select(TestCaseSuite).where(

                TestCaseSuite.source_document_id
                == existing_document.id,

            )

        )

        existing_suite = (
            existing_suite_result.scalar_one_or_none()
        )

        if existing_suite:

            return {

                "status": existing_suite.status,

                "duplicate": True,

                "message": "This Excel file has already been uploaded.",

                "preview": serialize_suite(
                    existing_suite
                ),

            }

    version_result = await db.execute(

        select(
            func.max(ScreenDocument.version)
        ).where(

            ScreenDocument.screen_id == screen_id,

            ScreenDocument.document_type
            == "test_cases_xlsx",

        )

    )

    version = (
        version_result.scalar() or 0
    ) + 1

    requirements_result = await db.execute(

        select(Requirement).where(

            Requirement.screen_id == screen_id,

            Requirement.is_active.is_(True),

        )

    )

    requirements = (
        requirements_result.scalars().all()
    )

    coverage = build_test_case_coverage(

        cases=parse_result["cases"],

        requirements=requirements,

    )

    document_id = uuid.uuid4()

    suite_id = uuid.uuid4()

    storage_dir = (

        STORAGE_ROOT

        / str(screen.project_id)

        / "screens"

        / str(screen.id)

        / "documents"

        / "test-cases"

        / f"v{version}"

    )

    storage_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_file = (
        storage_dir / f"{document_id}.xlsx"
    )

    relative_path = stored_file.relative_to(
        PROJECT_ROOT
    )

    enriched_cases = coverage["cases"]

    suite_preview = {

        "cases": enriched_cases,

        "coverage": {
            key: value
            for key, value in coverage.items()
            if key != "cases"
        },

        "validation": {

            "valid": True,

            "warnings": parse_result["warnings"],

            "sheet_name": parse_result["sheet_name"],

        },

    }

    document = ScreenDocument(

        id=document_id,

        screen_id=screen.id,

        document_type="test_cases_xlsx",

        original_filename=original_filename,

        stored_path=str(relative_path),

        sha256=file_hash,

        file_size_bytes=len(content),

        version=version,

        status="parsed",

        parse_metadata={

            "sheet_name": parse_result["sheet_name"],

            "total_test_cases": (
                parse_result["total_test_cases"]
            ),

            "total_steps": (
                parse_result["total_steps"]
            ),

            "coverage": suite_preview["coverage"],

        },

        created_at=datetime.now(timezone.utc),

    )

    suite = TestCaseSuite(

        id=suite_id,

        project_id=screen.project_id,

        screen_id=screen.id,

        source_document_id=document.id,

        original_filename=original_filename,

        stored_path=str(relative_path),

        sha256=file_hash,

        sheet_name=parse_result["sheet_name"],

        status="pending_review",

        total_test_cases=parse_result["total_test_cases"],

        total_steps=parse_result["total_steps"],

        preview_data=suite_preview,

        created_at=datetime.now(timezone.utc),

    )

    try:

        await run_in_threadpool(
            stored_file.write_bytes,
            content,
        )

        db.add(document)

        db.add(suite)

        await db.commit()

    except Exception:

        await db.rollback()

        stored_file.unlink(
            missing_ok=True
        )

        raise

    return {

        "status": "pending_review",

        "duplicate": False,

        "message": (
            "Excel parsed successfully. "
            "Review test cases and DR coverage before confirmation."
        ),

        "preview": {

            "suite_id": str(suite.id),

            "screen_id": str(screen.id),

            "filename": original_filename,

            "sheet_name": parse_result["sheet_name"],

            "total_test_cases": (
                parse_result["total_test_cases"]
            ),

            "total_steps": (
                parse_result["total_steps"]
            ),

            "coverage": suite_preview["coverage"],

            "cases": enriched_cases,

            "warnings": suite_preview["validation"]["warnings"],

        },

    }


@router.get(
    "/screens/{screen_id}/test-case-suites",
)
async def get_screen_test_case_suites(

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

        select(TestCaseSuite)

        .where(
            TestCaseSuite.screen_id == screen_id
        )

        .order_by(
            TestCaseSuite.created_at.desc()
        )

    )

    suites = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_suites": len(suites),

        "suites": [
            serialize_suite(suite)
            for suite in suites
        ],

    }


@router.get(
    "/screens/{screen_id}/test-case-suites/{suite_id}",
)
async def get_screen_test_case_suite(

    screen_id: UUID,

    suite_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    suite = await db.get(
        TestCaseSuite,
        suite_id,
    )

    if not suite or suite.screen_id != screen_id:

        raise HTTPException(
            status_code=404,
            detail="Test case suite not found.",
        )

    return {

        **serialize_suite(suite),

        "cases": (
            suite.preview_data or {}
        ).get("cases", []),

        "validation": (
            suite.preview_data or {}
        ).get("validation", {}),

    }


@router.post(
    "/screens/{screen_id}/test-case-suites/{suite_id}/confirm",
)
async def confirm_screen_test_case_suite(

    screen_id: UUID,

    suite_id: UUID,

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

    suite = await db.get(
        TestCaseSuite,
        suite_id,
    )

    if not suite or suite.screen_id != screen_id:

        raise HTTPException(
            status_code=404,
            detail="Test case suite not found.",
        )

    if suite.status != "pending_review":

        raise HTTPException(
            status_code=409,
            detail=f"Suite cannot be confirmed from status: {suite.status}",
        )

    preview = suite.preview_data or {}

    cases = preview.get("cases", [])

    if not cases:

        raise HTTPException(
            status_code=422,
            detail="No test cases available for confirmation.",
        )

    requirements_result = await db.execute(

        select(Requirement).where(

            Requirement.screen_id == screen_id,

            Requirement.is_active.is_(True),

        )

    )

    requirements = (
        requirements_result.scalars().all()
    )

    if not requirements:

        raise HTTPException(

            status_code=409,

            detail=(
                "No active DR requirements found. "
                "Run DR Understanding before confirming test cases."
            ),

        )

    coverage = build_test_case_coverage(
        cases,
        requirements,
    )

    # Previous suite is preserved for historical test runs.
    previous_result = await db.execute(

        select(TestCaseSuite).where(

            TestCaseSuite.screen_id == screen_id,

            TestCaseSuite.status == "active",

        )

    )

    previous_suites = (
        previous_result.scalars().all()
    )

    for previous_suite in previous_suites:

        previous_suite.status = "superseded"

    requirement_map = {}

    for requirement in requirements:

        if not requirement.dr_no:
            continue

        dr_no = requirement.dr_no.upper()

        normalized = dr_no.replace(
            "-",
            "",
        ).replace(
            "_",
            "",
        ).replace(
            " ",
            "",
        )

        if normalized.startswith("DR"):

            normalized = normalized

        elif normalized.isdigit():

            normalized = f"DR{normalized}"

        requirement_map.setdefault(
            normalized,
            [],
        ).append(requirement)

    for case_data in coverage["cases"]:

        matching_id = case_data.get(
            "requirement_id"
        )

        test_case = TestCase(

            suite_id=suite.id,

            requirement_id=(
                UUID(matching_id)
                if matching_id
                else None
            ),

            traceability_id=(
                case_data["traceability_id"]
            ),

            scenario=case_data["scenario"],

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

                expected_result=(
                    step_data["expected_result"]
                ),

            )

            db.add(step)

    suite.status = "active"

    suite.preview_data = {

        "cases": coverage["cases"],

        "coverage": {
            key: value
            for key, value in coverage.items()
            if key != "cases"
        },

        "validation": preview.get(
            "validation",
            {},
        ),

    }

    suite.confirmed_at = datetime.now(
        timezone.utc
    )

    document = await db.get(
        ScreenDocument,
        suite.source_document_id,
    )

    if document:

        document.status = "processed"

        document.parse_metadata = {

            **(document.parse_metadata or {}),

            "coverage": suite.preview_data["coverage"],

            "confirmed_at": suite.confirmed_at.isoformat(),

        }

    await db.commit()

    return {

        "status": "active",

        "suite_id": str(suite.id),

        "screen_id": str(screen.id),

        "total_test_cases": suite.total_test_cases,

        "total_steps": suite.total_steps,

        "coverage": suite.preview_data["coverage"],

        "message": (
            "Test cases successfully confirmed and saved."
        ),

    }


@router.get(
    "/screens/{screen_id}/test-cases",
)
async def get_screen_test_cases(

    screen_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    active_suite_result = await db.execute(

        select(TestCaseSuite).where(

            TestCaseSuite.screen_id == screen_id,

            TestCaseSuite.status == "active",

        )

    )

    suite = active_suite_result.scalar_one_or_none()

    if not suite:

        return {

            "screen_id": str(screen_id),

            "total_test_cases": 0,

            "test_cases": [],

        }

    result = await db.execute(

        select(TestCase)

        .where(
            TestCase.suite_id == suite.id
        )

        .order_by(
            TestCase.traceability_id
        )

    )

    test_cases = result.scalars().all()

    response_cases = []

    for case in test_cases:

        response_cases.append({

            "id": str(case.id),

            "traceability_id": case.traceability_id,

            "scenario": case.scenario,

            "dr_no": case.dr_no,

            "requirement_id": (
                str(case.requirement_id)
                if case.requirement_id
                else None
            ),

            "priority": case.priority,

            "severity": case.severity,

            "team": case.team,

            "steps": [

                {

                    "id": str(step.id),

                    "step_no": step.step_no,

                    "test_step": step.test_step,

                    "expected_result": step.expected_result,

                }

                for step in sorted(
                    case.steps,
                    key=lambda item: item.step_no,
                )

            ],

        })

    return {

        "screen_id": str(screen_id),

        "suite_id": str(suite.id),

        "total_test_cases": len(response_cases),

        "test_cases": response_cases,

    }