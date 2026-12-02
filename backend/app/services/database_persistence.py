import asyncio
import json
import os
import uuid

from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import select

from app.db.session import AsyncSessionLocal

from app.models.project import Project
from app.models.test_run import TestRun
from app.models.finding import Finding


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

STORAGE_DIR = PROJECT_DIR / "storage"

SUMMARY_FILE = (
    STORAGE_DIR / "reports/unified_qa_summary.json"
)

load_dotenv(BACKEND_DIR / ".env")


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def load_json(path: Path):

    if not path.exists():
        return {}

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def resolve_path(value, fallback):

    if not value:
        return fallback

    path = Path(value)

    if not path.is_absolute():
        path = PROJECT_DIR / path

    return path


def safe_float(value, default=None):

    try:

        if value is None:
            return default

        return float(value)

    except (TypeError, ValueError):

        return default


def safe_int(value, default=0):

    try:

        if value is None:
            return default

        return int(value)

    except (TypeError, ValueError):

        return default


# --------------------------------------------------
# LOAD EXECUTION REPORTS
# --------------------------------------------------

# def load_execution_data(summary_path: Path):

#     summary = load_json(summary_path)

#     if not summary:
#         raise ValueError("Unified QA summary is empty.")

#     artifacts = summary.get("artifacts", {})

#     comparison = load_json(
#         resolve_path(
#             artifacts.get("comparison_report"),
#             STORAGE_DIR / "diff/comparison_report.json",
#         )
#     )

#     processed = load_json(
#         resolve_path(
#             artifacts.get("processed_findings"),
#             STORAGE_DIR / "diff/ai_analysis/processed_findings.json",
#         )
#     )

#     functional = load_json(
#         resolve_path(
#             artifacts.get("functional_report"),
#             STORAGE_DIR / "actual/functional/functional_test_report.json",
#         )
#     )

#     return summary, comparison, processed, functional


def load_execution_data(summary_path: Path):

    summary = load_json(summary_path)

    if not summary:
        raise ValueError("Unified QA summary is empty.")

    artifacts = summary.get("artifacts", {})

    stages = summary.get("stages", {})

    # Read comparison only when this run succeeded.
    comparison = (
        load_json(
            resolve_path(
                artifacts.get("comparison_report"),
                STORAGE_DIR / "diff/comparison_report.json",
            )
        )
        if stages.get("comparison") == "success"
        else {}
    )

    # Never read old findings after failed AI processing.
    processed = (
        load_json(
            resolve_path(
                artifacts.get("processed_findings"),
                STORAGE_DIR / "diff/ai_analysis/processed_findings.json",
            )
        )
        if stages.get("finding_processor") == "success"
        else {}
    )

    functional = (
        load_json(
            resolve_path(
                artifacts.get("functional_report"),
                STORAGE_DIR / "actual/functional/functional_test_report.json",
            )
        )
        if stages.get("functional_tests") == "success"
        else {}
    )

    return summary, comparison, processed, functional

# --------------------------------------------------
# BUILD FINDING EVIDENCE
# --------------------------------------------------

def build_evidence(finding, comparison):

    frame_id = str(finding.get("frame_id", ""))

    comparison_items = (
        comparison.get("results")
        or comparison.get("comparisons")
        or comparison.get("frames")
        or []
    )

    frame_comparison = next(
        (
            item
            for item in comparison_items
            if str(item.get("frame_id")) == frame_id
        ),
        {},
    )

    files = frame_comparison.get("files", {})

    return {
        "figma_screenshot": finding.get("figma_screenshot"),
        "actual_screenshot": finding.get("actual_screenshot"),
        "heatmap": files.get("heatmap"),
        "overlay": files.get("overlay"),
        "comparison": files.get("comparison"),
        "occurrences": finding.get("occurrences", []),
    }


# --------------------------------------------------
# BUILD FINDINGS
# --------------------------------------------------

def collect_findings(processed, comparison):

    findings = []

    groups = [
        "confirmed_bugs",
        "observations",
        "needs_review",
    ]

    for group in groups:

        for item in processed.get(group, []):

            confidence = safe_float(
                item.get("confidence"),
                0.0,
            )

            confidence = max(
                0.0,
                min(1.0, confidence),
            )

            bounding_box = item.get("bounding_box")

            if not isinstance(bounding_box, dict):
                bounding_box = None

            findings.append({

                "frame_id": item.get("frame_id"),

                "frame_name": item.get("frame_name"),

                "title": item.get("title") or "Untitled finding",

                "description": item.get("description"),

                "category": item.get("category", "other"),

                "finding_type": item.get(
                    "finding_type",
                    "observation",
                ),

                "severity": item.get(
                    "severity",
                    "info",
                ),

                "is_bug": bool(item.get("is_bug", False)),

                "classification_status": item.get(
                    "classification_status",
                    "needs_review",
                ),

                "expected": item.get("expected"),

                "actual": item.get("actual"),

                "recommendation": item.get("recommendation"),

                "confidence": confidence,

                "bounding_box": bounding_box,

                "evidence": build_evidence(
                    item,
                    comparison,
                ),

                "requires_human_review": bool(
                    item.get(
                        "requires_human_review",
                        False,
                    )
                ),
            })

    return findings


# --------------------------------------------------
# DATABASE PERSISTENCE
# --------------------------------------------------

async def persist_unified_qa_summary(
    summary_path: Path = SUMMARY_FILE,
):

    project_id_value = os.getenv(
        "TESTPILOT_PROJECT_ID"
    )

    if not project_id_value:
        raise RuntimeError(
            "TESTPILOT_PROJECT_ID missing from backend/.env"
        )

    try:
        project_id = uuid.UUID(project_id_value)
    except ValueError as error:
        raise ValueError(
            "TESTPILOT_PROJECT_ID must be a valid UUID."
        ) from error

    summary, comparison, processed, functional = (
        load_execution_data(summary_path)
    )

    run_id = str(
        summary.get("run_id") or uuid.uuid4()
    )

    visual = summary.get("visual_qa", {})

    comparison_metrics = visual.get(
        "comparison",
        {},
    )

    finding_statistics = processed.get(
        "statistics",
        {},
    )

    functional_summary = functional.get(
        "summary",
        {},
    )

    findings = collect_findings(
        processed,
        comparison,
    )

    pipeline_status = summary.get(
        "pipeline_status",
        "completed",
    )

    stages = summary.get(
        "stages",
        {},
    )

    execution_failed = (
        pipeline_status == "partial"
        or any(
            value == "failed"
            for value in stages.values()
        )
    )

    run_status = (
        "failed"
        if execution_failed
        else "completed"
    )

    functional_status = functional_summary.get(
        "overall_status"
    )

    if functional_status not in (
        "passed",
        "failed",
        "warning",
    ):
        functional_status = None

    visual_verdict = visual.get(
        "page_verdict"
    )

    if visual_verdict not in (
        "match",
        "page_mismatch",
        "uncertain",
    ):
        visual_verdict = None

    now = datetime.now(timezone.utc)

    metrics = {

        "unified_run_id": run_id,

        "visual_confidence": visual.get("confidence"),

        "finding_statistics": finding_statistics,

        "functional_scenarios": {
            "total": functional_summary.get(
                "scenario_total",
                0,
            ),
            "passed": functional_summary.get(
                "scenario_passed",
                0,
            ),
            "failed": functional_summary.get(
                "scenario_failed",
                0,
            ),
        },

        "pipeline_status": pipeline_status,

        "stages": stages,
    }

    test_run_id = None

    async with AsyncSessionLocal() as session:

        async with session.begin():

            project = await session.get(
                Project,
                project_id,
            )

            if project is None:

                raise ValueError(
                    f"Project not found: {project_id}"
                )

            # --------------------------------------
            # IDEMPOTENCY CHECK
            # --------------------------------------

            existing_run = await session.scalar(
                select(TestRun).where(
                    TestRun.project_id == project_id,
                    TestRun.metrics["unified_run_id"].as_string()
                    == run_id,
                )
            )

            if existing_run:

                return {
                    "status": "already_persisted",
                    "project_id": str(project_id),
                    "test_run_id": str(existing_run.id),
                    "findings_count": len(existing_run.findings),
                }

            # --------------------------------------
            # CREATE TEST RUN
            # --------------------------------------

            test_run = TestRun(

                project_id=project_id,

                status=run_status,

                visual_verdict=visual_verdict,

                functional_status=functional_status,

                total_frames=safe_int(
                    comparison.get("total_figma_frames")
                ),

                compared_frames=safe_int(
                    comparison.get("compared")
                ),

                pixel_difference=safe_float(
                    comparison_metrics.get(
                        "average_pixel_difference"
                    )
                ),

                ssim=safe_float(
                    comparison_metrics.get(
                        "average_ssim"
                    )
                ),

                functional_total=safe_int(
                    functional_summary.get(
                        "total_checks"
                    )
                ),

                functional_passed=safe_int(
                    functional_summary.get(
                        "passed"
                    )
                ),

                functional_failed=safe_int(
                    functional_summary.get(
                        "failed"
                    )
                ),

                functional_skipped=safe_int(
                    functional_summary.get(
                        "skipped"
                    )
                ),

                metrics=metrics,

                summary=visual.get("summary"),

                started_at=now,

                completed_at=now,
            )

            session.add(test_run)

            await session.flush()

            test_run_id = test_run.id

            # --------------------------------------
            # CREATE FINDINGS
            # --------------------------------------

            for item in findings:

                finding = Finding(

                    test_run_id=test_run.id,

                    **item,
                )

                session.add(finding)

    result = {

        "status": "persisted",

        "project_id": str(project_id),

        "test_run_id": str(test_run_id),

        "findings_count": len(findings),

        "confirmed_bugs": finding_statistics.get(
            "confirmed_bugs",
            0,
        ),

        "observations": finding_statistics.get(
            "observations",
            0,
        ),

        "needs_review": finding_statistics.get(
            "needs_review",
            0,
        ),
    }

    print("\n========== DATABASE PERSISTENCE ==========\n")

    print(json.dumps(result, indent=4))

    return result


# --------------------------------------------------
# STANDALONE TEST
# --------------------------------------------------

async def main():

    result = await persist_unified_qa_summary()

    print("\nDatabase persistence completed.")

    print(json.dumps(result, indent=4))


if __name__ == "__main__":

    asyncio.run(main())