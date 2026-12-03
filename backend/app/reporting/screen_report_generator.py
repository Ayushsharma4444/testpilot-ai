import json
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID

import xlsxwriter

from PIL import Image

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.project import Project
from app.models.screen import Screen
from app.models.screen_test_execution import ScreenTestExecution
from app.models.screen_finding import ScreenFinding
from app.models.functional_step_result import FunctionalStepResult
from app.models.test_case_suite import TestCaseSuite
from app.models.test_case import TestCase
from app.models.screen_document import ScreenDocument
from app.models.requirement import Requirement


# --------------------------------------------------
# PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

REPORT_ROOT = (
    PROJECT_ROOT
    / "storage"
    / "reports"
    / "screen_reports"
)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def safe_text(value: Any) -> str:

    if value is None:
        return ""

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, (dict, list, tuple)):
        return json.dumps(
            value,
            ensure_ascii=False,
            default=str,
        )

    return str(value)


def get_value(
    obj: Any,
    *names: str,
    default=None,
):

    for name in names:

        value = getattr(obj, name, None)

        if value is not None:
            return value

    return default


def safe_filename(value: str) -> str:

    value = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        value,
    )

    return value.strip("_")[:80] or "screen"


def resolve_evidence_path(
    raw_path: str | None,
) -> Path | None:

    if not raw_path:
        return None

    candidate = Path(raw_path).expanduser()

    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate

    try:
        resolved = candidate.resolve(strict=True)

        resolved.relative_to(
            PROJECT_ROOT.resolve()
        )

        if resolved.is_file():
            return resolved

    except (OSError, ValueError):
        return None

    return None


def get_report_path(
    execution: ScreenTestExecution,
    screen: Screen,
) -> Path:

    run_folder = (
        str(execution.test_run_id)
        if execution.test_run_id
        else "standalone"
    )

    screen_folder = (
        REPORT_ROOT
        / run_folder
        / str(screen.id)
    )

    screen_folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    return (
        screen_folder
        / f"{safe_filename(screen.screen_name)}_{execution.id}.xlsx"
    )


# --------------------------------------------------
# DATABASE DATA LOADING
# --------------------------------------------------

async def load_screen_report_data(
    db: AsyncSession,
    execution_id: UUID,
) -> dict:

    execution = await db.get(
        ScreenTestExecution,
        execution_id,
    )

    if not execution:
        raise ValueError("Screen execution not found.")

    screen = await db.get(
        Screen,
        execution.screen_id,
    )

    project = await db.get(
        Project,
        execution.project_id,
    )

    if not screen or not project:
        raise ValueError(
            "Screen or project associated with execution was not found."
        )

    suite = None

    if execution.suite_id:

        suite = await db.get(
            TestCaseSuite,
            execution.suite_id,
        )

    # Requirements

    requirement_query = (
        select(Requirement)
        .where(
            Requirement.screen_id == screen.id
        )
    )

    if hasattr(Requirement, "is_active"):

        requirement_query = requirement_query.where(
            Requirement.is_active.is_(True)
        )

    requirement_result = await db.execute(
        requirement_query
    )

    requirements = requirement_result.scalars().all()

    # Test cases and steps

    test_cases = []

    if suite:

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

        test_cases = case_result.scalars().all()

    # Functional step results

    step_result = await db.execute(

        select(FunctionalStepResult)

        .where(
            FunctionalStepResult.execution_id == execution.id
        )

        .order_by(
            FunctionalStepResult.started_at
        )

    )

    functional_results = step_result.scalars().all()

    # Consolidated findings

    finding_result = await db.execute(

        select(ScreenFinding)

        .where(
            ScreenFinding.execution_id == execution.id
        )

        .order_by(
            ScreenFinding.created_at
        )

    )

    findings = finding_result.scalars().all()

    # DR documents

    document_result = await db.execute(

        select(ScreenDocument)

        .where(
            ScreenDocument.screen_id == screen.id,
            ScreenDocument.document_type == "dr_pdf",
        )

        .order_by(
            ScreenDocument.version.desc()
        )

    )

    dr_documents = document_result.scalars().all()

    return {
        "execution": execution,
        "screen": screen,
        "project": project,
        "suite": suite,
        "requirements": requirements,
        "test_cases": test_cases,
        "functional_results": functional_results,
        "findings": findings,
        "dr_documents": dr_documents,
    }


# --------------------------------------------------
# REPORT DATA TRANSFORMATION
# --------------------------------------------------

def build_test_case_rows(data: dict) -> list[list[str]]:

    result_map = {
        item.test_step_id: item
        for item in data["functional_results"]
    }

    rows = []

    for case in data["test_cases"]:

        steps = sorted(
            case.steps,
            key=lambda item: item.step_no,
        )

        for step in steps:

            result = result_map.get(step.id)

            rows.append([

                safe_text(case.traceability_id),

                safe_text(case.dr_no),

                safe_text(case.scenario),

                safe_text(case.priority),

                safe_text(case.severity),

                safe_text(case.team),

                safe_text(step.step_no),

                safe_text(step.test_step),

                safe_text(step.expected_result),

                safe_text(
                    result.actual_result
                    if result else None
                ),

                safe_text(
                    result.status
                    if result else "not_executed"
                ),

                safe_text(
                    result.error_message
                    if result else None
                ),

                "Yes" if (
                    result
                    and result.screenshot_path
                    and resolve_evidence_path(
                        result.screenshot_path
                    )
                ) else "No",

            ])

    return rows


def build_requirement_rows(data: dict) -> list[list[str]]:

    rows = []

    for requirement in data["requirements"]:

        rows.append([

            safe_text(
                get_value(
                    requirement,
                    "dr_no",
                    "requirement_no",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "requirement_type",
                    "type",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "title",
                    "name",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "requirement_text",
                    "description",
                    "text",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "acceptance_criteria",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "source_pages",
                    "source_page",
                    "page_number",
                )
            ),

            safe_text(
                get_value(
                    requirement,
                    "confidence",
                    default="",
                )
            ),

        ])

    return rows


def build_finding_rows(
    findings: list,
    category: str,
) -> list[list[str]]:

    rows = []

    for item in findings:

        if item.category != category:
            continue

        rows.append([

            safe_text(item.id),

            safe_text(item.dr_no),

            safe_text(item.title),

            safe_text(item.description),

            safe_text(item.issue_class),

            safe_text(item.severity),

            safe_text(item.priority),

            safe_text(item.confidence),

            safe_text(item.expected_result),

            safe_text(item.actual_result),

            safe_text(item.source),

            safe_text(item.status),

        ])

    return rows


def build_review_rows(
    findings: list,
) -> list[list[str]]:

    return [

        [

            safe_text(item.id),

            safe_text(item.title),

            safe_text(item.category),

            safe_text(item.issue_class),

            safe_text(item.severity),

            safe_text(item.status),

            safe_text(item.triage_note),

            safe_text(item.reviewed_at),

        ]

        for item in findings

    ]


# --------------------------------------------------
# EXCEL FORMATS
# --------------------------------------------------

def create_formats(workbook):

    return {

        "title": workbook.add_format({

            "bold": True,
            "font_size": 18,
            "font_color": "#FFFFFF",
            "bg_color": "#172554",
            "valign": "vcenter",

        }),

        "header": workbook.add_format({

            "bold": True,
            "font_color": "#FFFFFF",
            "bg_color": "#1D4ED8",
            "border": 1,
            "text_wrap": True,
            "valign": "vcenter",

        }),

        "label": workbook.add_format({

            "bold": True,
            "bg_color": "#DBEAFE",
            "border": 1,
            "text_wrap": True,

        }),

        "cell": workbook.add_format({

            "border": 1,
            "valign": "top",
            "text_wrap": True,

        }),

        "good": workbook.add_format({

            "font_color": "#166534",
            "bg_color": "#DCFCE7",
            "border": 1,

        }),

        "bad": workbook.add_format({

            "font_color": "#991B1B",
            "bg_color": "#FEE2E2",
            "border": 1,

        }),

        "review": workbook.add_format({

            "font_color": "#92400E",
            "bg_color": "#FEF3C7",
            "border": 1,

        }),

    }


# --------------------------------------------------
# GENERIC WORKSHEET
# --------------------------------------------------

def write_table_sheet(
    workbook,
    name: str,
    headers: list[str],
    rows: list[list[str]],
):

    sheet = workbook.add_worksheet(name)

    sheet.freeze_panes(1, 0)

    sheet.set_default_row(28)

    sheet.set_row(
        0,
        34,
    )

    sheet.write_row(
        0,
        0,
        headers,
        workbook.custom_formats["header"],
    )

    for row_index, row in enumerate(rows, start=1):

        for col_index, value in enumerate(row):

            sheet.write_string(
                row_index,
                col_index,
                safe_text(value),
                workbook.custom_formats["cell"],
            )

    if headers:

        sheet.autofilter(
            0,
            0,
            max(0, len(rows)),
            len(headers) - 1,
        )

        sheet.set_column(
            0,
            len(headers) - 1,
            24,
        )

    return sheet


# --------------------------------------------------
# SUMMARY SHEET
# --------------------------------------------------

def create_summary_sheet(
    workbook,
    data: dict,
):

    execution = data["execution"]
    project = data["project"]
    screen = data["screen"]
    suite = data["suite"]

    sheet = workbook.add_worksheet("Summary")

    formats = workbook.custom_formats

    sheet.merge_range(
        "A1:D2",
        "TestPilot AI - Screen QA Report",
        formats["title"],
    )

    sheet.set_column("A:A", 30)
    sheet.set_column("B:B", 45)
    sheet.set_column("C:D", 24)

    metrics = execution.visual_metrics or {}

    functional = execution.functional_summary or {}

    counts = functional.get("counts", {})

    summary = [

        ("Project", project.name),

        ("Screen", screen.screen_name),

        ("Screen ID", screen.id),

        ("Figma Frame ID", screen.figma_node_id),

        ("Application Route", screen.app_route),

        ("Test Run ID", execution.test_run_id),

        ("Execution ID", execution.id),

        ("Test Case Suite", suite.original_filename if suite else "Not available"),

        ("Generated At", datetime.now(timezone.utc)),

        ("Execution Status", execution.status),

        ("Visual Status", execution.visual_status),

        ("Visual Verdict", execution.visual_verdict),

        ("Functional Status", execution.functional_status),

        ("Total Test Cases", execution.total_test_cases),

        ("Passed Test Cases", execution.passed_test_cases),

        ("Failed Test Cases", execution.failed_test_cases),

        ("Needs Review Test Cases", execution.needs_review_test_cases),

        ("Total Steps", execution.total_steps),

        ("Passed Steps", execution.passed_steps),

        ("Failed Steps", execution.failed_steps),

        ("Needs Review Steps", execution.needs_review_steps),

        ("Skipped Steps", execution.skipped_steps),

        ("Pixel Difference", metrics.get("pixel_difference_percentage")),

        ("SSIM Score", metrics.get("ssim_score")),

        ("Visual Findings", len(execution.visual_findings or [])),

        ("Consolidated Findings", len(data["findings"])),

        ("DR Requirements", len(data["requirements"])),

        ("Duration Started", execution.started_at),

        ("Duration Completed", execution.completed_at),

        ("Execution Error", execution.error_message),

    ]

    row = 3

    for label, value in summary:

        sheet.write_string(
            row,
            0,
            label,
            formats["label"],
        )

        sheet.write_string(
            row,
            1,
            safe_text(value),
            formats["cell"],
        )

        row += 1


# --------------------------------------------------
# EVIDENCE SHEET
# --------------------------------------------------

def prepare_image(
    path: Path,
) -> tuple[bytes, int, int, str] | None:

    try:

        raw = path.read_bytes()

        image = Image.open(
            BytesIO(raw)
        )

        image.load()

        width, height = image.size

        image_format = image.format

        if image_format not in ("PNG", "JPEG"):

            output = BytesIO()

            image.convert("RGB").save(
                output,
                format="PNG",
            )

            raw = output.getvalue()

            image_format = "PNG"

        return raw, width, height, image_format

    except Exception:

        return None


def create_evidence_sheet(
    workbook,
    data: dict,
):

    sheet = workbook.add_worksheet("Evidence")

    sheet.set_column("A:Z", 13)

    sheet.freeze_panes(3, 0)

    formats = workbook.custom_formats

    sheet.merge_range(
        "A1:J2",
        "Visual and Functional Evidence",
        formats["title"],
    )

    execution = data["execution"]

    images = [

        (
            "Figma Reference Screenshot",
            execution.figma_screenshot_path,
        ),

        (
            "Actual Application Screenshot",
            execution.actual_screenshot_path,
        ),

        (
            "Visual Difference Image",
            execution.diff_image_path,
        ),

        (
            "Visual Comparison Image",
            execution.comparison_image_path,
        ),

    ]

    for index, result in enumerate(
        data["functional_results"],
        start=1,
    ):

        images.append((

            f"Functional Failure Evidence - Step {index}",

            result.screenshot_path,

        ))

    row = 3

    for label, raw_path in images:

        path = resolve_evidence_path(
            raw_path
        )

        sheet.merge_range(

            row,
            0,
            row,
            9,

            label,

            formats["label"],

        )

        row += 1

        prepared = (
            prepare_image(path)
            if path
            else None
        )

        if not prepared:

            sheet.write_string(
                row,
                0,
                "Image evidence not available.",
                formats["cell"],
            )

        else:

            image_bytes, width, height, image_format = prepared

            scale = min(
                1.0,
                700 / max(width, 1),
                420 / max(height, 1),
            )

            sheet.set_row(
                row,
                330,
            )

            sheet.insert_image(

                row,
                0,

                f"evidence.{image_format.lower()}",

                {

                    "image_data": BytesIO(image_bytes),

                    "x_scale": scale,

                    "y_scale": scale,

                    "object_position": 1,

                },

            )

        # Keep enough space for the image.

        row += 23


# --------------------------------------------------
# REPORT GENERATION
# --------------------------------------------------

def generate_excel_from_data(
    data: dict,
) -> Path:

    execution = data["execution"]
    screen = data["screen"]

    report_path = get_report_path(
        execution,
        screen,
    )

    workbook = xlsxwriter.Workbook(

        str(report_path),

        {

            "strings_to_formulas": False,

            "strings_to_urls": False,

        },

    )

    workbook.custom_formats = create_formats(
        workbook
    )

    try:

        create_summary_sheet(
            workbook,
            data,
        )

        write_table_sheet(

            workbook,

            "Requirements",

            [

                "DR No",

                "Requirement Type",

                "Title",

                "Requirement",

                "Acceptance Criteria",

                "Source Page",

                "Confidence",

            ],

            build_requirement_rows(data),

        )

        write_table_sheet(

            workbook,

            "Test Cases",

            [

                "Traceability ID",

                "DR No",

                "Scenario",

                "Priority",

                "Severity",

                "Team",

                "Step No",

                "Test Step",

                "Expected Result",

                "Actual Result",

                "Status",

                "Error",

                "Screenshot Available",

            ],

            build_test_case_rows(data),

        )

        write_table_sheet(

            workbook,

            "Visual Findings",

            [

                "Finding ID",

                "DR No",

                "Title",

                "Description",

                "Issue Class",

                "Severity",

                "Priority",

                "Confidence",

                "Expected",

                "Actual",

                "Source",

                "Review Status",

            ],

            build_finding_rows(
                data["findings"],
                "visual",
            ),

        )

        write_table_sheet(

            workbook,

            "Functional Findings",

            [

                "Finding ID",

                "DR No",

                "Title",

                "Description",

                "Issue Class",

                "Severity",

                "Priority",

                "Confidence",

                "Expected",

                "Actual",

                "Source",

                "Review Status",

            ],

            build_finding_rows(
                data["findings"],
                "functional",
            ),

        )

        create_evidence_sheet(
            workbook,
            data,
        )

        write_table_sheet(

            workbook,

            "Review Status",

            [

                "Finding ID",

                "Title",

                "Category",

                "Issue Class",

                "Severity",

                "Review Status",

                "Triage Note",

                "Reviewed At",

            ],

            build_review_rows(
                data["findings"]
            ),

        )

    finally:

        workbook.close()

    return report_path


# --------------------------------------------------
# PUBLIC FUNCTIONS
# --------------------------------------------------

async def generate_screen_report(
    db: AsyncSession,
    execution_id: UUID,
) -> dict:

    data = await load_screen_report_data(
        db,
        execution_id,
    )

    report_path = generate_excel_from_data(
        data
    )

    return {

        "execution_id": str(execution_id),

        "screen_id": str(data["screen"].id),

        "screen_name": data["screen"].screen_name,

        "report_filename": report_path.name,

        "file_size_bytes": report_path.stat().st_size,

        "status": "generated",

    }


async def build_screen_report_preview(
    db: AsyncSession,
    execution_id: UUID,
) -> dict:

    data = await load_screen_report_data(
        db,
        execution_id,
    )

    execution = data["execution"]

    screen = data["screen"]

    report_path = get_report_path(
        execution,
        screen,
    )

    requirement_rows = build_requirement_rows(data)

    test_case_rows = build_test_case_rows(data)

    visual_rows = build_finding_rows(
        data["findings"],
        "visual",
    )

    functional_rows = build_finding_rows(
        data["findings"],
        "functional",
    )

    return {

        "execution_id": str(execution.id),

        "test_run_id": (
            str(execution.test_run_id)
            if execution.test_run_id
            else None
        ),

        "project_name": data["project"].name,

        "screen_id": str(screen.id),

        "screen_name": screen.screen_name,

        "execution_status": execution.status,

        "visual_status": execution.visual_status,

        "visual_verdict": execution.visual_verdict,

        "functional_status": execution.functional_status,

        "metrics": execution.visual_metrics or {},

        "counts": {

            "requirements": len(requirement_rows),

            "test_case_steps": len(test_case_rows),

            "visual_findings": len(visual_rows),

            "functional_findings": len(functional_rows),

            "total_findings": len(data["findings"]),

        },

        "requirements": [

            {

                "dr_no": row[0],

                "title": row[2],

                "requirement": row[3],

                "acceptance_criteria": row[4],

            }

            for row in requirement_rows[:100]

        ],

        "test_cases": [

            {

                "traceability_id": row[0],

                "dr_no": row[1],

                "scenario": row[2],

                "step_no": row[6],

                "test_step": row[7],

                "expected_result": row[8],

                "actual_result": row[9],

                "status": row[10],

            }

            for row in test_case_rows[:100]

        ],

        "visual_findings": [

            {

                "title": row[2],

                "description": row[3],

                "severity": row[5],

                "review_status": row[11],

            }

            for row in visual_rows[:100]

        ],

        "functional_findings": [

            {

                "title": row[2],

                "description": row[3],

                "severity": row[5],

                "review_status": row[11],

            }

            for row in functional_rows[:100]

        ],

        "evidence": {

            "figma_available": bool(
                resolve_evidence_path(
                    execution.figma_screenshot_path
                )
            ),

            "actual_available": bool(
                resolve_evidence_path(
                    execution.actual_screenshot_path
                )
            ),

            "diff_available": bool(
                resolve_evidence_path(
                    execution.diff_image_path
                )
            ),

            "comparison_available": bool(
                resolve_evidence_path(
                    execution.comparison_image_path
                )
            ),

        },

        "report_generated": report_path.exists(),

        "report_download_url": (
            f"/api/screen-executions/{execution.id}/report/download"
            if report_path.exists()
            else None
        ),

    }


def get_execution_evidence_path(
    execution: ScreenTestExecution,
    kind: str,
) -> Path | None:

    allowed_fields = {

        "figma": "figma_screenshot_path",

        "actual": "actual_screenshot_path",

        "diff": "diff_image_path",

        "comparison": "comparison_image_path",

    }

    field = allowed_fields.get(kind)

    if not field:
        return None

    return resolve_evidence_path(
        getattr(execution, field, None)
    )