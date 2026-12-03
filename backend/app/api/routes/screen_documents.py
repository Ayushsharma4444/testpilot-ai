import hashlib
import uuid

from pathlib import Path
from uuid import UUID

from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    Query,
)

from fastapi.concurrency import run_in_threadpool

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.screen import Screen
from app.models.screen_document import ScreenDocument

from app.services.dr_pdf_service import (
    extract_dr_pdf,
    DRPDFExtractionError,
)


router = APIRouter(
    prefix="/api",
    tags=["Screen Documents"],
)


PROJECT_ROOT = Path(__file__).resolve().parents[4]

STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "projects"
).resolve()

MAX_FILE_SIZE = 25 * 1024 * 1024


async def read_pdf_upload(
    file: UploadFile,
) -> bytes:

    filename = (
        file.filename or ""
    ).replace("\\", "/").split("/")[-1]

    if not filename.lower().endswith(".pdf"):

        raise HTTPException(
            status_code=415,
            detail="Only PDF files are supported for DR documents.",
        )

    content = bytearray()

    try:

        while True:

            chunk = await file.read(1024 * 1024)

            if not chunk:
                break

            content.extend(chunk)

            if len(content) > MAX_FILE_SIZE:

                raise HTTPException(
                    status_code=413,
                    detail="Maximum PDF upload size is 25 MB.",
                )

    finally:

        await file.close()

    if not content:

        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF is empty.",
        )

    if not bytes(content).startswith(b"%PDF-"):

        raise HTTPException(
            status_code=415,
            detail="Uploaded file is not a valid PDF.",
        )

    return bytes(content)


def serialize_document(
    document: ScreenDocument,
) -> dict:

    metadata = document.parse_metadata or {}

    return {

        "id": str(document.id),

        "screen_id": str(document.screen_id),

        "document_type": document.document_type,

        "filename": document.original_filename,

        "status": document.status,

        "version": document.version,

        "file_size_bytes": document.file_size_bytes,

        "page_count": metadata.get("page_count", 0),

        "text_char_count": metadata.get(
            "text_char_count",
            0,
        ),

        "dr_reference_count": len(
            metadata.get(
                "dr_reference_candidates",
                [],
            )
        ),

        "created_at": document.created_at.isoformat(),

    }


@router.post(
    "/screens/{screen_id}/documents/dr",
)
async def upload_screen_dr(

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

    content = await read_pdf_upload(file)

    file_hash = hashlib.sha256(
        content
    ).hexdigest()

    # Check whether the same PDF already exists.
    duplicate_result = await db.execute(

        select(ScreenDocument).where(

            ScreenDocument.screen_id == screen_id,

            ScreenDocument.document_type == "dr_pdf",

            ScreenDocument.sha256 == file_hash,

        )

    )

    existing_document = (
        duplicate_result.scalar_one_or_none()
    )

    if existing_document:

        return {

            "status": existing_document.status,

            "duplicate": True,

            "message": "This DR PDF is already uploaded.",

            "document": serialize_document(
                existing_document
            ),

        }

    version_result = await db.execute(

        select(
            func.max(ScreenDocument.version)
        ).where(

            ScreenDocument.screen_id == screen_id,

            ScreenDocument.document_type == "dr_pdf",

        )

    )

    current_version = (
        version_result.scalar() or 0
    )

    new_version = current_version + 1

    try:

        extraction = await run_in_threadpool(
            extract_dr_pdf,
            content,
        )

    except DRPDFExtractionError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    document_id = uuid.uuid4()

    document_dir = (

        STORAGE_ROOT

        / str(screen.project_id)

        / "screens"

        / str(screen.id)

        / "documents"

        / "dr"

        / f"v{new_version}"

    )

    document_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_file = (
        document_dir / f"{document_id}.pdf"
    )

    relative_path = stored_file.relative_to(
        PROJECT_ROOT
    )

    original_filename = (
        file.filename or "requirements.pdf"
    ).replace("\\", "/").split("/")[-1]

    document = ScreenDocument(

        id=document_id,

        screen_id=screen.id,

        document_type="dr_pdf",

        original_filename=original_filename,

        stored_path=str(relative_path),

        sha256=file_hash,

        file_size_bytes=len(content),

        version=new_version,

        status=extraction.status,

        extracted_text=(
            extraction.extracted_text or None
        ),

        parse_metadata=extraction.metadata,

        created_at=datetime.now(timezone.utc),

    )

    try:

        await run_in_threadpool(
            stored_file.write_bytes,
            content,
        )

        db.add(document)

        await db.commit()

        await db.refresh(document)

    except Exception:

        await db.rollback()

        stored_file.unlink(
            missing_ok=True
        )

        raise

    return {

        "status": document.status,

        "duplicate": False,

        "message": (
            "DR PDF uploaded and text extraction completed."
            if extraction.status == "text_extracted"
            else "PDF uploaded, but OCR is required."
        ),

        "document": serialize_document(
            document
        ),

        "warnings": extraction.metadata.get(
            "warnings",
            [],
        ),

    }


@router.get(
    "/screens/{screen_id}/documents",
)
async def get_screen_documents(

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

        select(ScreenDocument)

        .where(
            ScreenDocument.screen_id == screen_id
        )

        .order_by(
            ScreenDocument.created_at.desc()
        )

    )

    documents = result.scalars().all()

    return {

        "screen_id": str(screen_id),

        "total_documents": len(documents),

        "documents": [
            serialize_document(doc)
            for doc in documents
        ],

    }


@router.get(
    "/screen-documents/{document_id}/preview",
)
async def preview_dr_document(

    document_id: UUID,

    page: int = Query(
        default=1,
        ge=1,
    ),

    db: AsyncSession = Depends(get_db),

):

    document = await db.get(
        ScreenDocument,
        document_id,
    )

    if not document:

        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    if document.document_type != "dr_pdf":

        raise HTTPException(
            status_code=400,
            detail="This endpoint only previews DR PDFs.",
        )

    metadata = document.parse_metadata or {}

    page_map = metadata.get("page_map", [])

    if page > len(page_map):

        raise HTTPException(
            status_code=404,
            detail="Requested page does not exist.",
        )

    page_info = page_map[page - 1]

    extracted_text = document.extracted_text or ""

    start = page_info["start_char"]

    end = page_info["end_char"]

    page_text = extracted_text[start:end]

    page_references = [

        reference

        for reference in metadata.get(
            "dr_reference_candidates",
            [],
        )

        if reference["source_page"] == page

    ]

    return {

        "document_id": str(document.id),

        "screen_id": str(document.screen_id),

        "filename": document.original_filename,

        "status": document.status,

        "page_number": page,

        "total_pages": metadata.get("page_count", 0),

        "page_text": page_text,

        "dr_reference_candidates": page_references,

        "warnings": metadata.get("warnings", []),

    }