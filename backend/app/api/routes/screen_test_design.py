import hashlib
import json
import uuid

from datetime import datetime, timezone

from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from pydantic import BaseModel

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db

from app.models.screen import Screen
from app.models.requirement import Requirement
from app.models.test_case_suite import TestCaseSuite
from app.models.test_case import TestCase, TestStep

from app.models.test_case_suggestion import TestCaseSuggestion
from app.models.test_step_plan import TestStepPlan

from app.services.test_case_coverage import (
    build_test_case_coverage,
)

from app.agents.test_design_agent import (
    generate_test_suggestions,
    generate_execution_plan,
    generate_batch_execution_plan,
    TestDesignError,
)
from app.models.test_step_plan import TestStepPlan
from app.models.test_case import TestStep

router = APIRouter(
    prefix="/api",
    tags=["AI Test Design"],
)


class SuggestionReviewRequest(BaseModel):

    decision: Literal[
        "approved",
        "rejected",
    ]


def normalize_scenario(value: str) -> str:

    return " ".join(
        value.lower().strip().split()
    )


def suggestion_fingerprint(
    screen_id: UUID,
    dr_no: str,
    scenario: str,
) -> str:

    source = (
        f"{screen_id}|{dr_no}|"
        f"{normalize_scenario(scenario)}"
    )

    return hashlib.sha256(
        source.encode()
    ).hexdigest()


async def get_active_suite(
    db: AsyncSession,
    screen_id: UUID,
):

    result = await db.execute(

        select(TestCaseSuite).where(

            TestCaseSuite.screen_id == screen_id,

            TestCaseSuite.status == "active",

        )

    )

    return result.scalar_one_or_none()


async def get_current_coverage(
    db: AsyncSession,
    screen_id: UUID,
    suite_id: UUID,
):

    requirements_result = await db.execute(

        select(Requirement).where(

            Requirement.screen_id == screen_id,

            Requirement.is_active.is_(True),

        )

    )

    requirements = (
        requirements_result.scalars().all()
    )

    test_cases_result = await db.execute(

        select(TestCase)

        .options(
            selectinload(TestCase.steps)
        )

        .where(
            TestCase.suite_id == suite_id
        )

    )

    test_cases = (
        test_cases_result.scalars().all()
    )

    case_data = []

    for case in test_cases:

        case_data.append({

            "traceability_id": case.traceability_id,

            "scenario": case.scenario,

            "dr_no": case.dr_no,

            "priority": case.priority,

            "severity": case.severity,

            "team": case.team,

            "steps": [

                {

                    "step_no": step.step_no,

                    "test_step": step.test_step,

                    "expected_result": step.expected_result,

                }

                for step in case.steps

            ],

        })

    return build_test_case_coverage(
        case_data,
        requirements,
    ), requirements, test_cases


def serialize_suggestion(
    suggestion: TestCaseSuggestion,
) -> dict:

    return {

        "id": str(suggestion.id),

        "screen_id": str(suggestion.screen_id),

        "suite_id": str(suggestion.suite_id),

        "requirement_id": str(suggestion.requirement_id),

        "dr_no": suggestion.dr_no,

        "scenario": suggestion.scenario,

        "rationale": suggestion.rationale,

        "steps": suggestion.suggested_steps,

        "priority": suggestion.priority,

        "severity": suggestion.severity,

        "team": suggestion.team,

        "defaults_applied": suggestion.defaults_applied or [],

        "confidence": suggestion.confidence,

        "source_pages": suggestion.source_pages or [],

        "status": suggestion.status,

        "created_at": suggestion.created_at.isoformat(),

    }


@router.post(
    "/screens/{screen_id}/test-suggestions/generate",
)
async def generate_screen_test_suggestions(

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

    suite = await get_active_suite(
        db,
        screen_id,
    )

    if not suite:

        raise HTTPException(
            status_code=409,
            detail="Confirm a test case suite before generating suggestions.",
        )

    coverage, requirements, existing_cases = (
        await get_current_coverage(
            db,
            screen_id,
            suite.id,
        )
    )

    missing_requirements = [

        requirement

        for requirement in requirements

        if requirement.dr_no

        and any(

            item["dr_no"] == requirement.dr_no

            and item["status"] == "not_covered"

            for item in coverage["requirements"]

        )

    ]

    if not missing_requirements:

        return {

            "status": "completed",

            "message": "No uncovered referenced requirements found.",

            "generated": 0,

            "suggestions": [],

        }

    requirement_payload = [

        {

            "dr_no": item.dr_no,

            "title": item.title,

            "requirement_text": item.requirement_text,

            "type": item.requirement_type,

            "acceptance_criteria": (
                item.acceptance_criteria or ""
            ),

            "positive_scenarios": (
                item.positive_scenarios or []
            ),

            "negative_scenarios": (
                item.negative_scenarios or []
            ),

            "ambiguities": item.ambiguities or [],

            "source_pages": item.source_pages or [],

        }

        for item in missing_requirements

    ]

    existing_payload = [

        {

            "traceability_id": item.traceability_id,

            "scenario": item.scenario,

            "dr_no": item.dr_no,

        }

        for item in existing_cases

    ]

    try:

        ai_result = await generate_test_suggestions(

            missing_requirements=requirement_payload,

            existing_test_cases=existing_payload,

        )

    except TestDesignError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    requirement_map = {

        item.dr_no: item

        for item in missing_requirements

    }

    generated = []

    skipped = []

    for item in ai_result.suggestions:

        dr_no = item.dr_no.strip().upper()

        requirement = requirement_map.get(dr_no)

        if not requirement:

            skipped.append({

                "dr_no": dr_no,

                "reason": "Unknown or non-uncovered requirement.",

            })

            continue

        if len(item.steps) > 12:

            skipped.append({

                "dr_no": dr_no,

                "reason": "Suggestion exceeds maximum step count.",

            })

            continue

        fingerprint = suggestion_fingerprint(

            screen_id,

            dr_no,

            item.scenario,

        )

        existing_result = await db.execute(

            select(TestCaseSuggestion).where(

                TestCaseSuggestion.fingerprint == fingerprint

            )

        )

        if existing_result.scalar_one_or_none():

            skipped.append({

                "dr_no": dr_no,

                "reason": "Duplicate suggestion already exists.",

            })

            continue

        suggestion = TestCaseSuggestion(

            id=uuid.uuid4(),

            screen_id=screen_id,

            suite_id=suite.id,

            requirement_id=requirement.id,

            dr_no=dr_no,

            scenario=item.scenario,

            rationale=item.rationale,

            suggested_steps=[

                step.model_dump()

                for step in item.steps

            ],

            # Defaults are explicitly marked for human review.
            priority="Medium",

            severity="Medium",

            team="QA",

            defaults_applied=[

                "Priority defaulted to Medium.",

                "Severity defaulted to Medium.",

                "Team defaulted to QA.",

            ],

            confidence=item.confidence,

            source_pages=requirement.source_pages or [],

            fingerprint=fingerprint,

            status="pending_review",

        )

        db.add(suggestion)

        generated.append(suggestion)

    await db.commit()

    return {

        "status": "completed",

        "screen_id": str(screen_id),

        "suite_id": str(suite.id),

        "uncovered_requirements": len(
            missing_requirements
        ),

        "generated": len(generated),

        "skipped": skipped,

        "suggestions": [

            serialize_suggestion(item)

            for item in generated

        ],

    }


@router.get(
    "/screens/{screen_id}/test-suggestions",
)
async def get_screen_test_suggestions(

    screen_id: UUID,

    status: str | None = Query(
        default=None,
    ),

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

    query = select(TestCaseSuggestion).where(

        TestCaseSuggestion.screen_id == screen_id

    )

    if status:

        query = query.where(
            TestCaseSuggestion.status == status
        )

    query = query.order_by(
        TestCaseSuggestion.created_at.desc()
    )

    result = await db.execute(query)

    suggestions = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_suggestions": len(suggestions),

        "suggestions": [

            serialize_suggestion(item)

            for item in suggestions

        ],

    }


@router.post(
    "/test-suggestions/{suggestion_id}/review",
)
async def review_test_suggestion(

    suggestion_id: UUID,

    payload: SuggestionReviewRequest,

    db: AsyncSession = Depends(get_db),

):

    suggestion = await db.get(
        TestCaseSuggestion,
        suggestion_id,
    )

    if not suggestion:

        raise HTTPException(
            status_code=404,
            detail="Suggestion not found.",
        )

    if suggestion.status != "pending_review":

        raise HTTPException(
            status_code=409,
            detail="Suggestion has already been reviewed.",
        )

    suite = await get_active_suite(
        db,
        suggestion.screen_id,
    )

    if not suite:

        raise HTTPException(
            status_code=409,
            detail="No active test case suite found.",
        )

    if suite.id != suggestion.suite_id:

        raise HTTPException(
            status_code=409,
            detail="Suggestion belongs to an older test suite.",
        )

    if payload.decision == "rejected":

        suggestion.status = "rejected"

        suggestion.reviewed_at = datetime.now(
            timezone.utc
        )

        await db.commit()

        return {

            "status": "rejected",

            "suggestion_id": str(suggestion.id),

        }

    test_case_id = uuid.uuid4()

    generated_traceability_id = (
        f"AI-{suggestion.dr_no}-"
        f"{suggestion.id.hex[:8].upper()}"
    )

    test_case = TestCase(

        id=test_case_id,

        suite_id=suite.id,

        requirement_id=suggestion.requirement_id,

        traceability_id=generated_traceability_id,

        scenario=suggestion.scenario,

        dr_no=suggestion.dr_no,

        priority=suggestion.priority,

        severity=suggestion.severity,

        team=suggestion.team,

    )

    db.add(test_case)

    await db.flush()

    for step_data in suggestion.suggested_steps:

        db.add(

            TestStep(

                test_case_id=test_case.id,

                step_no=step_data["step_no"],

                test_step=step_data["test_step"],

                expected_result=(
                    step_data["expected_result"]
                ),

            )

        )

    suggestion.status = "approved"

    suggestion.approved_test_case_id = test_case.id

    suggestion.reviewed_at = datetime.now(
        timezone.utc
    )

    suite.total_test_cases += 1

    suite.total_steps += len(
        suggestion.suggested_steps
    )

    await db.commit()

    return {

        "status": "approved",

        "suggestion_id": str(suggestion.id),

        "test_case_id": str(test_case.id),

        "traceability_id": generated_traceability_id,

        "message": "AI suggestion added to the active test suite.",

    }

@router.post(
    "/screens/{screen_id}/execution-plans/generate",
)
async def generate_screen_execution_plans(

    screen_id: UUID,

    limit: int = Query(
        default=20,
        ge=1,
        le=50,
    ),

    regenerate: bool = Query(
        default=False,
    ),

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

    if not screen.app_route:

        raise HTTPException(
            status_code=409,
            detail="Configure the application route first.",
        )

    suite = await get_active_suite(
        db,
        screen_id,
    )

    if not suite:

        raise HTTPException(
            status_code=409,
            detail="No active test case suite found.",
        )

    result = await db.execute(

        select(TestCase)

        .options(
            selectinload(TestCase.steps),
            selectinload(TestCase.requirement),
        )

        .where(
            TestCase.suite_id == suite.id
        )

        .order_by(
            TestCase.traceability_id
        )

        .limit(limit)

    )

    cases = result.scalars().all()

    if not cases:

        raise HTTPException(
            status_code=404,
            detail="No test cases found.",
        )

    step_ids = [

        step.id

        for case in cases

        for step in case.steps

    ]

    existing_result = await db.execute(

        select(TestStepPlan)

        .where(
            TestStepPlan.test_step_id.in_(step_ids)
        )

        .order_by(
            TestStepPlan.version.desc()
        )

    )

    existing_plans = (
        existing_result.scalars().all()
    )

    latest_plan_by_step = {}

    for plan in existing_plans:

        if plan.test_step_id not in latest_plan_by_step:

            latest_plan_by_step[
                plan.test_step_id
            ] = plan

    created_plans = []

    errors = []

    batch_cases = []
    batch_context = []

    for case in cases:

        requirement_data = None

        if case.requirement:

            requirement_data = {
                "dr_no": case.requirement.dr_no,
                "title": case.requirement.title,
                "requirement_text": case.requirement.requirement_text,
                "acceptance_criteria": case.requirement.acceptance_criteria,
                "preconditions": case.requirement.preconditions or [],
            }

        case_steps = [
            {
                "step_no": step.step_no,
                "test_step": step.test_step,
                "expected_result": step.expected_result,
            }
            for step in sorted(case.steps, key=lambda item: item.step_no)
        ]

        case_payload = {
            "traceability_id": case.traceability_id,
            "scenario": case.scenario,
            "dr_no": case.dr_no,
            "steps": case_steps,
            "requirement": requirement_data,
        }

        steps_to_generate = [
            step
            for step in case.steps
            if regenerate or step.id not in latest_plan_by_step
        ]

        if not steps_to_generate:
            continue

        batch_cases.append(case_payload)
        batch_context.append((case, steps_to_generate))

    if batch_cases:

        try:

            batch_plan = await generate_batch_execution_plan(
                screen_route=screen.app_route,
                test_cases=batch_cases,
                requirement=None,
            )

        except TestDesignError as exc:

            for case, _ in batch_context:
                errors.append({
                    "test_case": case.traceability_id,
                    "error": str(exc),
                })

        else:

            ai_plan_by_traceability = {
                plan.traceability_id: plan
                for plan in batch_plan.plans
            }

            for case, steps_to_generate in batch_context:

                ai_plan = ai_plan_by_traceability.get(case.traceability_id)

                if ai_plan is None:
                    errors.append({
                        "test_case": case.traceability_id,
                        "error": "AI did not return a plan for this test case.",
                    })
                    continue

                ai_plan_map = {
                    step.step_no: step
                    for step in ai_plan.steps
                }

                for test_step in steps_to_generate:

                    planned_step = ai_plan_map.get(test_step.step_no)

                    if not planned_step:
                        errors.append({
                            "test_case": case.traceability_id,
                            "step_no": test_step.step_no,
                            "error": "AI did not return a plan for this step.",
                        })
                        continue

                    if planned_step.needs_input:
                        plan_status = "needs_input"
                    elif (
                        planned_step.needs_review
                        or any(
                            action.action == "manual_review"
                            for action in planned_step.actions
                        )
                    ):
                        plan_status = "needs_review"
                    else:
                        plan_status = "ready_for_review"

                    previous_plan = latest_plan_by_step.get(test_step.id)

                    version = (
                        previous_plan.version + 1
                        if previous_plan
                        else 1
                    )

                    plan_json = planned_step.model_dump()

                    plan = TestStepPlan(
                        id=uuid.uuid4(),
                        test_step_id=test_step.id,
                        version=version,
                        plan_status=plan_status,
                        plan_json=plan_json,
                        warnings=planned_step.warnings,
                        prompt_version="1.0",
                    )

                    db.add(plan)

                    created_plans.append({
                        "test_case": case.traceability_id,
                        "step_no": test_step.step_no,
                        "plan_id": str(plan.id),
                        "status": plan_status,
                        "actions": plan_json["actions"],
                    })

    await db.commit()

    return {

        "status": (
            "completed"
            if not errors
            else "completed_with_errors"
        ),

        "screen_id": str(screen_id),

        "suite_id": str(suite.id),

        "total_test_cases_processed": len(cases),

        "total_plans_generated": len(created_plans),

        "plans": created_plans,

        "errors": errors,

        "message": (
            "Review generated execution plans before browser execution."
        ),

    }


@router.get(
    "/screens/{screen_id}/execution-plans",
)
async def get_screen_execution_plans(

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

    suite = await get_active_suite(
        db,
        screen_id,
    )

    if not suite:

        raise HTTPException(
            status_code=404,
            detail="Active test suite not found.",
        )

    result = await db.execute(

        select(TestCase)

        .options(
            selectinload(TestCase.steps)
        )

        .where(
            TestCase.suite_id == suite.id
        )

    )

    cases = result.scalars().all()

    response = []

    for case in cases:

        for step in case.steps:

            plan_result = await db.execute(

                select(TestStepPlan)

                .where(
                    TestStepPlan.test_step_id == step.id
                )

                .order_by(
                    TestStepPlan.version.desc()
                )

                .limit(1)

            )

            plan = (
                plan_result.scalar_one_or_none()
            )

            response.append({

                "test_case_id": str(case.id),

                "traceability_id": (
                    case.traceability_id
                ),

                "scenario": case.scenario,

                "step_id": str(step.id),

                "step_no": step.step_no,

                "test_step": step.test_step,

                "expected_result": (
                    step.expected_result
                ),

                "plan": (

                    {

                        "id": str(plan.id),

                        "version": plan.version,

                        "status": plan.plan_status,

                        "actions": (
                            plan.plan_json.get("actions", [])
                        ),

                        "warnings": plan.warnings,

                    }

                    if plan

                    else None

                ),

            })

    return {

        "screen_id": str(screen_id),

        "suite_id": str(suite.id),

        "total_steps": len(response),

        "planned_steps": sum(
            1
            for item in response
            if item["plan"] is not None
        ),

        "steps": response,

    }

@router.post(
    "/screens/{screen_id}/execution-plans/{plan_id}/approve"
)
async def approve_execution_plan(

    screen_id: UUID,

    plan_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    result = await db.execute(

        select(TestStepPlan)

        .join(
            TestStep,
            TestStep.id == TestStepPlan.test_step_id,
        )

        .join(
            TestCase,
            TestCase.id == TestStep.test_case_id,
        )

        .join(
            TestCaseSuite,
            TestCaseSuite.id == TestCase.suite_id,
        )

        .where(

            TestStepPlan.id == plan_id,

            TestCaseSuite.screen_id == screen_id,

            TestCaseSuite.status == "active",

        )

    )

    plan = result.scalar_one_or_none()

    if not plan:

        raise HTTPException(
            status_code=404,
            detail="Execution plan not found.",
        )

    if plan.plan_status != "ready_for_review":

        raise HTTPException(
            status_code=409,
            detail=(
                "Only ready_for_review plans can be approved. "
                "Plans requiring input or manual review must "
                "be corrected first."
            ),
        )

    if not plan.plan_json:

        raise HTTPException(
            status_code=422,
            detail="Execution plan is empty.",
        )

    plan.plan_status = "approved"

    plan.approved_at = datetime.now(
        timezone.utc
    )

    await db.commit()

    return {

        "status": "approved",

        "plan_id": str(plan.id),

        "approved_at": plan.approved_at.isoformat(),

    }