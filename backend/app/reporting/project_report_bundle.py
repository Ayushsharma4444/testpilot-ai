import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.test_run import TestRun
from app.models.screen import Screen
from app.models.screen_test_execution import ScreenTestExecution

from app.reporting.screen_report_generator import (
    generate_screen_report,
    get_report_path,
    safe_filename,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

ZIP_ROOT = (
    PROJECT_ROOT
    / "storage"
    / "reports"
    / "project_reports"
)


async def generate_project_report_bundle(
    db: AsyncSession,
    project_id,
    test_run_id,
) -> dict:

    # ------------------------------------------
    # Validate parent test run
    # ------------------------------------------

    test_run = await db.get(
        TestRun,
        test_run_id,
    )

    if not test_run or test_run.project_id != project_id:
        raise ValueError("Test run not found for this project.")

    if test_run.status == "running":
        raise ValueError(
            "Cannot generate reports while the test run is running."
        )

    # ------------------------------------------
    # Fetch child screen executions
    # ------------------------------------------

    result = await db.execute(
        select(ScreenTestExecution)
        .where(
            ScreenTestExecution.test_run_id == test_run_id,
            ScreenTestExecution.project_id == project_id,
        )
        .order_by(
            ScreenTestExecution.started_at.asc()
        )
    )

    executions = result.scalars().all()

    if not executions:
        raise ValueError(
            "No screen executions found for this test run."
        )

    # ------------------------------------------
    # Prepare ZIP location
    # ------------------------------------------

    output_dir = (
        ZIP_ROOT
        / str(project_id)
        / str(test_run_id)
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    zip_path = (
        output_dir
        / f"TestPilot_Reports_{test_run_id}.zip"
    )

    generated_reports = []
    failed_reports = []

    manifest = {
        "project_id": str(project_id),
        "test_run_id": str(test_run_id),
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "screens": [],
    }

    # ------------------------------------------
    # Generate each screen workbook
    # ------------------------------------------

    with ZipFile(
        zip_path,
        "w",
        compression=ZIP_DEFLATED,
    ) as archive:

        for execution in executions:

            screen = await db.get(
                Screen,
                execution.screen_id,
            )

            if not screen:

                failed_reports.append({
                    "execution_id": str(execution.id),
                    "reason": "Screen not found.",
                })

                continue

            try:

                report_info = await generate_screen_report(
                    db,
                    execution.id,
                )

                report_path = get_report_path(
                    execution,
                    screen,
                )

                if not report_path.exists():

                    raise FileNotFoundError(
                        "Generated Excel file was not found."
                    )

                archive_name = (
                    f"{safe_filename(screen.screen_name)}"
                    f"_{execution.id}.xlsx"
                )

                archive.write(
                    report_path,
                    arcname=archive_name,
                )

                generated_reports.append({
                    "screen_id": str(screen.id),
                    "screen_name": screen.screen_name,
                    "execution_id": str(execution.id),
                    "filename": archive_name,
                    "status": "generated",
                    "file_size_bytes": report_info["file_size_bytes"],
                })

            except Exception as exc:

                failed_reports.append({
                    "execution_id": str(execution.id),
                    "screen_name": screen.screen_name,
                    "reason": str(exc)[:1000],
                })

        # --------------------------------------
        # Include generation manifest
        # --------------------------------------

        manifest["screens"] = generated_reports
        manifest["failed_reports"] = failed_reports

        manifest["summary"] = {
            "total_executions": len(executions),
            "generated_reports": len(generated_reports),
            "failed_reports": len(failed_reports),
        }

        archive.writestr(
            "manifest.json",
            json.dumps(
                manifest,
                indent=2,
                ensure_ascii=False,
            ),
        )

    return {
        "project_id": str(project_id),
        "test_run_id": str(test_run_id),
        "status": (
            "completed"
            if not failed_reports
            else "completed_with_errors"
        ),
        "total_screens": len(executions),
        "generated_reports": len(generated_reports),
        "failed_reports": len(failed_reports),
        "zip_filename": zip_path.name,
        "zip_size_bytes": zip_path.stat().st_size,
        "download_url": (
            f"/api/projects/{project_id}/qa-runs/"
            f"{test_run_id}/reports.zip"
        ),
        "errors": failed_reports,
    }


def get_project_report_zip_path(
    project_id,
    test_run_id,
) -> Path:

    return (
        ZIP_ROOT
        / str(project_id)
        / str(test_run_id)
        / f"TestPilot_Reports_{test_run_id}.zip"
    )