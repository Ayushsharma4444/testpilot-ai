from uuid import UUID

from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy import select

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.screen_document import ScreenDocument
from app.models.requirement import Requirement

from app.agents.dr_requirement_understanding import (
    understand_dr_document,
    DRUnderstandingError,
)


router = APIRouter(
    prefix="/api",
    tags=["DR Requirement Understanding"],
)


def serialize_requirement(
    requirement: Requirement,
) -> dict:

    return {

        "id": str(requirement.id),

        "dr_no": requirement.dr_no,

        "title": requirement.title,

        "requirement_text": (
            requirement.requirement_text
        ),

        "requirement_type": (
            requirement.requirement_type
        ),

        "acceptance_criteria": (
            requirement.acceptance_criteria
        ),

        "preconditions": (
            requirement.preconditions or []
        ),

        "positive_scenarios": (
            requirement.positive_scenarios or []
        ),

        "negative_scenarios": (
            requirement.negative_scenarios or []
        ),

        "test_implications": (
            requirement.test_implications or []
        ),

        "ambiguities": (
            requirement.ambiguities or []
        ),

        "source_pages": (
            requirement.source_pages or []
        ),

        "source_excerpt": (
            requirement.source_excerpt
        ),

        "confidence": (
            requirement.extraction_confidence
        ),

        "is_active": requirement.is_active,

    }


@router.post(
    "/screen-documents/{document_id}/understand",
)
async def understand_screen_dr(

    document_id: UUID,

    db: AsyncSession = Depends(get_db),

):

    document = await db.get(
        ScreenDocument,
        document_id,
    )

    if not document:

        raise HTTPException(
            status_code=404,
            detail="DR document not found.",
        )

    if document.document_type != "dr_pdf":

        raise HTTPException(
            status_code=400,
            detail="Only DR PDFs can be analyzed.",
        )

    if document.status == "needs_ocr":

        raise HTTPException(
            status_code=409,
            detail="This scanned PDF requires OCR before AI analysis.",
        )

    if not document.extracted_text:

        raise HTTPException(
            status_code=422,
            detail="No extracted text available.",
        )

    metadata = document.parse_metadata or {}

    page_map = metadata.get("page_map", [])

    if not page_map:

        raise HTTPException(
            status_code=422,
            detail="PDF page metadata is missing.",
        )

    try:

        analysis = await understand_dr_document(

            document_name=document.original_filename,

            extracted_text=document.extracted_text,

            page_map=page_map,

        )

    except DRUnderstandingError as exc:

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    requirements = analysis["requirements"]

    # Load existing requirements for this screen.
    existing_result = await db.execute(

        select(Requirement).where(

            Requirement.screen_id == document.screen_id

        )

    )

    existing_requirements = (
        existing_result.scalars().all()
    )

    existing_by_dr = {

        item.dr_no: item

        for item in existing_requirements

        if item.dr_no

    }

    # Mark previous requirements inactive.
    for item in existing_requirements:

        item.is_active = False

    persisted_ids = []

    for item in requirements:

        dr_no = item["dr_no"]

        existing = (
            existing_by_dr.get(dr_no)
            if dr_no else None
        )

        acceptance_criteria = "\n".join(
            item.get("acceptance_criteria", [])
        )

        values = {

            "title": item["title"],

            "requirement_text": (
                item["requirement_text"]
            ),

            "requirement_type": (
                item["requirement_type"]
            ),

            "acceptance_criteria": (
                acceptance_criteria
            ),

            "preconditions": (
                item.get("preconditions", [])
            ),

            "positive_scenarios": (
                item.get("positive_scenarios", [])
            ),

            "negative_scenarios": (
                item.get("negative_scenarios", [])
            ),

            "test_implications": (
                item.get("test_implications", [])
            ),

            "ambiguities": (
                item.get("ambiguities", [])
            ),

            "source_pages": (
                item.get("source_pages", [])
            ),

            "source_excerpt": (
                item.get("source_excerpt", "")
            ),

            "extraction_confidence": (
                item.get("confidence", 0)
            ),

        }

        if existing:

            for field, value in values.items():

                setattr(
                    existing,
                    field,
                    value,
                )

            existing.source_document_id = (
                document.id
            )

            existing.is_active = True

            persisted_ids.append(
                str(existing.id)
            )

        else:

            new_requirement = Requirement(

                screen_id=document.screen_id,

                source_document_id=document.id,

                dr_no=dr_no,

                is_active=True,

                **values,

            )

            db.add(new_requirement)

            await db.flush()

            persisted_ids.append(
                str(new_requirement.id)
            )

    document.status = (
        "requirements_extracted"
        if requirements
        else "needs_review"
    )

    metadata["ai_understanding"] = {

        "analyzed_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "prompt_version": (
            analysis["prompt_version"]
        ),

        "document_summary": (
            analysis["document_summary"]
        ),

        "requirements_count": len(
            requirements
        ),

        "unreferenced_count": sum(
            1
            for item in requirements
            if not item["dr_no"]
        ),

        "chunk_count": analysis["chunk_count"],

        "document_level_ambiguities": (
            analysis["document_level_ambiguities"]
        ),

        "warnings": analysis["warnings"],

    }

    document.parse_metadata = metadata

    await db.commit()

    return {

        "status": document.status,

        "document_id": str(document.id),

        "screen_id": str(document.screen_id),

        "document_summary": (
            analysis["document_summary"]
        ),

        "total_requirements": len(requirements),

        "referenced_requirements": sum(
            1
            for item in requirements
            if item["dr_no"]
        ),

        "unreferenced_requirements": sum(
            1
            for item in requirements
            if not item["dr_no"]
        ),

        "ambiguities": (
            analysis["document_level_ambiguities"]
        ),

        "warnings": analysis["warnings"],

        "requirement_ids": persisted_ids,

    }


@router.get(
    "/screens/{screen_id}/requirements",
)
async def get_screen_requirements(

    screen_id: UUID,

    active_only: bool = True,

    db: AsyncSession = Depends(get_db),

):

    query = select(Requirement).where(
        Requirement.screen_id == screen_id
    )

    if active_only:

        query = query.where(
            Requirement.is_active.is_(True)
        )

    query = query.order_by(
        Requirement.dr_no.asc().nullslast()
    )

    result = await db.execute(query)

    requirements = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_requirements": len(
            requirements
        ),

        "requirements": [

            serialize_requirement(item)

            for item in requirements

        ],

    }