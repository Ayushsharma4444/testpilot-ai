from uuid import UUID

from datetime import datetime, timezone

from typing import Literal

from pydantic import BaseModel, Field

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy import select

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.screen import Screen
from app.models.screen_finding import ScreenFinding
from app.models.screen_test_execution import ScreenTestExecution

from app.services.finding_consolidation import (
    consolidate_screen_findings,
)


router = APIRouter(
    prefix="/api",
    tags=["Screen Finding Management"],
)


class FindingReviewRequest(BaseModel):

    decision: Literal[
        "confirmed",
        "rejected",
        "needs_review",
    ]

    note: str | None = Field(
        default=None,
        max_length=3000,
    )


def serialize_finding(
    finding: ScreenFinding,
) -> dict:

    return {

        "id": str(finding.id),

        "project_id": str(finding.project_id),

        "screen_id": str(finding.screen_id),

        "execution_id": str(finding.execution_id),

        "requirement_id": (

            str(finding.requirement_id)

            if finding.requirement_id

            else None

        ),

        "test_case_id": (

            str(finding.test_case_id)

            if finding.test_case_id

            else None

        ),

        "test_step_id": (

            str(finding.test_step_id)

            if finding.test_step_id

            else None

        ),

        "category": finding.category,

        "source": finding.source,

        "issue_class": finding.issue_class,

        "title": finding.title,

        "description": finding.description,

        "dr_no": finding.dr_no,

        "severity": finding.severity,

        "priority": finding.priority,

        "confidence": finding.confidence,

        "expected_result": finding.expected_result,

        "actual_result": finding.actual_result,

        "evidence": finding.evidence or {},

        "occurrence_count": finding.occurrence_count,

        "status": finding.status,

        "triage_note": finding.triage_note,

        "reviewed_at": (

            finding.reviewed_at.isoformat()

            if finding.reviewed_at

            else None

        ),

        "created_at": finding.created_at.isoformat(),

    }


@router.get(
    "/screens/{screen_id}/findings",
)
async def get_screen_findings(

    screen_id: UUID,

    category: Literal[
        "visual",
        "functional",
    ] | None = None,

    status: Literal[
        "needs_review",
        "confirmed",
        "rejected",
    ] | None = None,

    execution_id: UUID | None = None,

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

    query = select(ScreenFinding).where(
        ScreenFinding.screen_id == screen_id
    )

    if category:

        query = query.where(
            ScreenFinding.category == category
        )

    if status:

        query = query.where(
            ScreenFinding.status == status
        )

    if execution_id:

        query = query.where(
            ScreenFinding.execution_id == execution_id
        )

    query = query.order_by(
        ScreenFinding.created_at.desc()
    )

    result = await db.execute(query)

    findings = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_findings": len(findings),

        "visual_findings": sum(
            item.category == "visual"
            for item in findings
        ),

        "functional_findings": sum(
            item.category == "functional"
            for item in findings
        ),

        "needs_review": sum(
            item.status == "needs_review"
            for item in findings
        ),

        "confirmed": sum(
            item.status == "confirmed"
            for item in findings
        ),

        "rejected": sum(
            item.status == "rejected"
            for item in findings
        ),

        "findings": [
            serialize_finding(item)
            for item in findings
        ],

    }


@router.get(
    "/screen-executions/{execution_id}/findings",
)
async def get_execution_findings(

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
            detail="Execution not found.",
        )

    result = await db.execute(

        select(ScreenFinding)

        .where(
            ScreenFinding.execution_id == execution_id
        )

        .order_by(
            ScreenFinding.category,
            ScreenFinding.severity,
        )

    )

    findings = result.scalars().all()

    return {

        "execution_id": str(execution_id),

        "screen_id": str(execution.screen_id),

        "total_findings": len(findings),

        "findings": [
            serialize_finding(item)
            for item in findings
        ],

    }


@router.post(
    "/screen-executions/{execution_id}/findings/sync",
)
async def sync_execution_findings(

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
            detail="Execution not found.",
        )

    if execution.status not in {
        "completed",
        "completed_with_errors",
    }:

        raise HTTPException(
            status_code=409,
            detail="Only completed executions can be consolidated.",
        )

    summary = await consolidate_screen_findings(
        db,
        execution,
    )

    await db.commit()

    return {

        "status": "completed",

        "execution_id": str(execution.id),

        "screen_id": str(execution.screen_id),

        **summary,

    }


@router.patch(
    "/screen-findings/{finding_id}/review",
)
async def review_screen_finding(

    finding_id: UUID,

    payload: FindingReviewRequest,

    db: AsyncSession = Depends(get_db),

):

    finding = await db.get(
        ScreenFinding,
        finding_id,
    )

    if not finding:

        raise HTTPException(
            status_code=404,
            detail="Finding not found.",
        )

    finding.status = payload.decision

    finding.triage_note = payload.note

    finding.reviewed_at = datetime.now(
        timezone.utc
    )

    await db.commit()

    await db.refresh(finding)

    return {

        "status": "updated",

        "finding": serialize_finding(finding),

    }