import hashlib
import json
import re
import uuid

from sqlalchemy import select

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.screen_test_execution import ScreenTestExecution
from app.models.functional_step_result import FunctionalStepResult

from app.models.test_case import TestCase, TestStep

from app.models.screen_finding import ScreenFinding


def normalize_text(value: str | None) -> str:

    value = value or ""

    value = value.lower().strip()

    value = re.sub(
        r"\s+",
        " ",
        value,
    )

    value = re.sub(
        r"[^a-z0-9 ]",
        "",
        value,
    )

    return value


def create_dedup_key(
    category: str,
    issue_class: str,
    identity: str,
) -> str:

    source = "|".join([

        category,

        issue_class,

        normalize_text(identity),

    ])

    return hashlib.sha256(
        source.encode()
    ).hexdigest()


def normalize_severity(
    value: str | None,
) -> str:

    allowed = {
        "critical",
        "high",
        "medium",
        "low",
    }

    value = (value or "medium").lower()

    return (
        value
        if value in allowed
        else "medium"
    )


def normalize_priority(
    value: str | None,
) -> str:

    allowed = {
        "critical",
        "high",
        "medium",
        "low",
    }

    value = (value or "medium").lower()

    return (
        value
        if value in allowed
        else "medium"
    )


def clamp_confidence(value) -> float:

    try:

        confidence = float(value)

    except (ValueError, TypeError):

        return 0.0

    return max(
        0.0,
        min(1.0, confidence),
    )


def classify_functional_failure(
    error_message: str | None,
) -> str:

    message = (
        error_message or ""
    ).lower()

    assertion_patterns = [

        "assertion failed",

        "expected text was not found",

        "input value did not match",

        "checkbox state did not match",

        "url assertion failed",

        "expected result mismatch",

    ]

    if any(
        pattern in message
        for pattern in assertion_patterns
    ):

        return "assertion_mismatch"

    return "automation_or_environment_error"


async def insert_or_increment_finding(
    db: AsyncSession,
    finding_data: dict,
) -> tuple[ScreenFinding, bool]:

    existing_result = await db.execute(

        select(ScreenFinding).where(

            ScreenFinding.execution_id
            == finding_data["execution_id"],

            ScreenFinding.dedup_key
            == finding_data["dedup_key"],

        )

    )

    existing = (
        existing_result.scalar_one_or_none()
    )

    if existing:

        existing.occurrence_count += 1

        # Preserve the highest severity.
        severity_rank = {

            "low": 1,

            "medium": 2,

            "high": 3,

            "critical": 4,

        }

        if (
            severity_rank[finding_data["severity"]]
            > severity_rank[existing.severity]
        ):

            existing.severity = finding_data["severity"]

        return existing, False

    finding = ScreenFinding(
        **finding_data
    )

    db.add(finding)

    await db.flush()

    return finding, True


async def consolidate_screen_findings(
    db: AsyncSession,
    execution: ScreenTestExecution,
) -> dict:

    created = 0

    deduplicated = 0

    visual_findings = (
        execution.visual_findings or []
    )

    # -------------------------------
    # 1. Consolidate visual findings
    # -------------------------------

    for item in visual_findings:

        title = str(
            item.get(
                "title",
                "Visual difference candidate",
            )
        )[:500]

        description = str(
            item.get(
                "description",
                "Visual difference detected by AI.",
            )
        )

        identity = normalize_text(title)

        if not identity:

            identity = normalize_text(
                description
            )

        dedup_key = create_dedup_key(
            category="visual",
            issue_class="visual_difference_candidate",
            identity=identity,
        )

        evidence = {

            "figma_screenshot_path": (
                execution.figma_screenshot_path
            ),

            "actual_screenshot_path": (
                execution.actual_screenshot_path
            ),

            "diff_image_path": (
                execution.diff_image_path
            ),

            "comparison_image_path": (
                execution.comparison_image_path
            ),

        }

        finding_data = {

            "id": uuid.uuid4(),

            "project_id": execution.project_id,

            "screen_id": execution.screen_id,

            "execution_id": execution.id,

            "category": "visual",

            "source": "copilot_vision",

            "issue_class": "visual_difference_candidate",

            "title": title,

            "description": description,

            "severity": normalize_severity(
                item.get("severity")
            ),

            "priority": normalize_priority(
                item.get("priority")
            ),

            "confidence": clamp_confidence(
                item.get("confidence")
            ),

            "expected_result": item.get(
                "expected"
            ),

            "actual_result": item.get(
                "actual"
            ),

            "evidence": evidence,

            "dedup_key": dedup_key,

            "status": "needs_review",

        }

        _, was_created = await insert_or_increment_finding(
            db,
            finding_data,
        )

        if was_created:

            created += 1

        else:

            deduplicated += 1

    # ---------------------------------
    # 2. Consolidate functional failures
    # ---------------------------------

    result = await db.execute(

        select(
            FunctionalStepResult,
            TestCase,
            TestStep,
        )

        .join(
            TestCase,
            TestCase.id
            == FunctionalStepResult.test_case_id,
        )

        .join(
            TestStep,
            TestStep.id
            == FunctionalStepResult.test_step_id,
        )

        .where(

            FunctionalStepResult.execution_id
            == execution.id,

            FunctionalStepResult.status == "failed",

        )

    )

    failed_rows = result.all()

    for step_result, test_case, test_step in failed_rows:

        issue_class = classify_functional_failure(
            step_result.error_message
        )

        identity = (

            f"{test_step.id}|{issue_class}"

        )

        dedup_key = create_dedup_key(

            category="functional",

            issue_class=issue_class,

            identity=identity,

        )

        title = (
            f"{test_case.traceability_id}: "
            f"{test_case.scenario} - "
            f"Step {test_step.step_no} failed"
        )

        description = (

            step_result.error_message

            or "The functional test step failed."

        )

        evidence = {

            "figma_screenshot_path": (
                execution.figma_screenshot_path
            ),

            "actual_screenshot_path": (
                execution.actual_screenshot_path
            ),

            "failed_step_screenshot_path": (
                step_result.screenshot_path
            ),

            "diff_image_path": (
                execution.diff_image_path
            ),

        }

        finding_data = {

            "id": uuid.uuid4(),

            "project_id": execution.project_id,

            "screen_id": execution.screen_id,

            "execution_id": execution.id,

            "requirement_id": test_case.requirement_id,

            "test_case_id": test_case.id,

            "test_step_id": test_step.id,

            "step_result_id": step_result.id,

            "category": "functional",

            "source": "playwright",

            "issue_class": issue_class,

            "title": title,

            "description": description,

            "dr_no": test_case.dr_no,

            "severity": normalize_severity(
                test_case.severity
            ),

            "priority": normalize_priority(
                test_case.priority
            ),

            "confidence": (

                0.95

                if issue_class == "assertion_mismatch"

                else 0.50

            ),

            "expected_result": (
                step_result.expected_result
            ),

            "actual_result": (
                step_result.actual_result
                or step_result.error_message
            ),

            "evidence": evidence,

            "dedup_key": dedup_key,

            "status": "needs_review",

        }

        _, was_created = await insert_or_increment_finding(
            db,
            finding_data,
        )

        if was_created:

            created += 1

        else:

            deduplicated += 1

    await db.flush()

    return {

        "created": created,

        "deduplicated": deduplicated,

        "total_findings": created + deduplicated,

    }