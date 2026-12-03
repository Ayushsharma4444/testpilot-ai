from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db

from app.models.project import Project
from app.models.screen import Screen

from app.figma.screen_sync import (
    sync_figma_screens,
    FigmaSyncError,
)
from pathlib import Path
from fastapi.responses import FileResponse
from app.models.screen_document import ScreenDocument
from app.schemas.screen import ScreenConfigurationUpdate

router = APIRouter(
    prefix="/api",
    tags=["Screen Management"],
)

PROJECT_ROOT = Path(__file__).resolve().parents[4]

FIGMA_STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "figma" / "projects"
).resolve()

async def serialize_screens(
    db: AsyncSession,
    screens: list[Screen],
) -> list[dict]:

    if not screens:
        return []

    screen_ids = [
        screen.id
        for screen in screens
    ]

    result = await db.execute(
        select(ScreenDocument)
        .where(
            ScreenDocument.screen_id.in_(screen_ids)
        )
        .order_by(
            ScreenDocument.created_at.desc()
        )
    )

    documents = result.scalars().all()

    latest_documents = {}

    for document in documents:

        key = (
            document.screen_id,
            document.document_type,
        )

        if key not in latest_documents:
            latest_documents[key] = document

    response = []

    for screen in screens:

        dr_document = latest_documents.get(
            (screen.id, "dr_pdf")
        )

        test_document = latest_documents.get(
            (screen.id, "test_cases_xlsx")
        )

        response.append({

            "id": str(screen.id),

            "screen_name": screen.screen_name,

            "figma_page_name": screen.figma_page_name,

            "figma_node_id": screen.figma_node_id,

            "figma_screenshot_path": (
                screen.figma_screenshot_path
            ),

            "app_route": screen.app_route,

            "viewport": {
                "width": screen.viewport_width,
                "height": screen.viewport_height,
            },

            "is_enabled": screen.is_enabled,

            "documents": {

                "dr_pdf": {
                    "id": (
                        str(dr_document.id)
                        if dr_document else None
                    ),
                    "uploaded": dr_document is not None,
                    "filename": (
                        dr_document.original_filename
                        if dr_document else None
                    ),
                    "status": (
                        dr_document.status
                        if dr_document else "not_uploaded"
                    ),
                },

                "test_cases_xlsx": {
                    "id": (
                        str(test_document.id)
                        if test_document else None
                    ),
                    "uploaded": test_document is not None,
                    "filename": (
                        test_document.original_filename
                        if test_document else None
                    ),
                    "status": (
                        test_document.status
                        if test_document else "not_uploaded"
                    ),
                },
            },

            "configuration_complete": bool(
                screen.app_route
                and dr_document
                and test_document
                and dr_document.status == "processed"
                and test_document.status == "processed"
            ),

        })

    return response


class FigmaSyncRequest(BaseModel):
    figma_url: HttpUrl


def serialize_screen(screen: Screen) -> dict:

    return {
        "id": str(screen.id),
        "screen_name": screen.screen_name,
        "figma_page_name": screen.figma_page_name,
        "figma_node_id": screen.figma_node_id,
        "app_route": screen.app_route,
        "figma_screenshot_path": screen.figma_screenshot_path,
        "viewport_width": screen.viewport_width,
        "viewport_height": screen.viewport_height,
        "is_enabled": screen.is_enabled,
    }


@router.post("/projects/{project_id}/screens/sync")
async def sync_project_screens(
    project_id: UUID,
    payload: FigmaSyncRequest,
    db: AsyncSession = Depends(get_db),
):

    project = await db.get(Project, project_id)

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found.",
        )

    try:

        sync_result = await sync_figma_screens(
            figma_url=str(payload.figma_url),
            project_id=str(project_id),
        )

    except FigmaSyncError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Unable to sync Figma file.",
        )

    existing_result = await db.execute(
        select(Screen).where(
            Screen.project_id == project_id
        )
    )

    existing_screens = {
        screen.figma_node_id: screen
        for screen in existing_result.scalars().all()
    }

    created_count = 0
    updated_count = 0

    synced_screen_ids = []

    now = datetime.now(timezone.utc)

    for frame in sync_result["frames"]:

        node_id = frame["figma_node_id"]

        screen = existing_screens.get(node_id)

        if screen:

            # Preserve route and enabled status.
            screen.screen_name = frame["screen_name"]

            screen.figma_page_name = (
                frame["figma_page_name"]
            )

            screen.viewport_width = frame["width"]
            screen.viewport_height = frame["height"]

            if frame["figma_screenshot_path"]:
                screen.figma_screenshot_path = (
                    frame["figma_screenshot_path"]
                )

            screen.screen_metadata = {
                **(screen.screen_metadata or {}),
                "node_type": frame["node_type"],
                "bounds": frame["bounds"],
                "last_synced_at": now.isoformat(),
            }

            updated_count += 1

        else:

            screen = Screen(
                project_id=project_id,
                screen_name=frame["screen_name"],
                figma_page_name=frame["figma_page_name"],
                figma_node_id=node_id,
                viewport_width=frame["width"],
                viewport_height=frame["height"],
                figma_screenshot_path=(
                    frame["figma_screenshot_path"]
                ),
                is_enabled=True,
                screen_metadata={
                    "node_type": frame["node_type"],
                    "bounds": frame["bounds"],
                    "last_synced_at": now.isoformat(),
                },
            )

            db.add(screen)

            created_count += 1

        synced_screen_ids.append(str(screen.id))

    project.figma_file_url = str(payload.figma_url)
    project.figma_file_key = sync_result["file_key"]
    project.figma_version = sync_result["version"]
    project.figma_last_synced_at = now

    await db.commit()

    result = await db.execute(
        select(Screen)
        .where(Screen.project_id == project_id)
        .order_by(Screen.screen_name)
    )

    screens = result.scalars().all()

    return {
        "status": "completed",
        "project_id": str(project_id),
        "figma_file_name": sync_result["file_name"],
        "figma_version": sync_result["version"],
        "total_screens_found": len(sync_result["frames"]),
        "created": created_count,
        "updated": updated_count,
        "warnings": sync_result["warnings"],
        "screens": [
            serialize_screen(screen)
            for screen in screens
        ],
    }


@router.get("/projects/{project_id}/screens")
async def get_project_screens(

    project_id: UUID,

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

    result = await db.execute(

        select(Screen)
        .where(
            Screen.project_id == project_id
        )
        .order_by(Screen.screen_name)

    )

    screens = result.scalars().all()

    screen_data = await serialize_screens(
        db,
        screens,
    )

    return {

        "project_id": str(project_id),

        "total_screens": len(screens),

        "configured_screens": sum(
            item["configuration_complete"]
            for item in screen_data
        ),

        "screens": screen_data,
    }

@router.patch("/screens/{screen_id}/configuration")
async def update_screen_configuration(

    screen_id: UUID,

    payload: ScreenConfigurationUpdate,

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

    fields = payload.model_fields_set

    if "screen_name" in fields:

        if payload.screen_name is not None:

            screen.screen_name = (
                payload.screen_name.strip()
            )

    if "app_route" in fields:

        screen.app_route = payload.app_route

    if "is_enabled" in fields:

        if payload.is_enabled is not None:

            screen.is_enabled = payload.is_enabled

    if "viewport_width" in fields:

        screen.viewport_width = (
            payload.viewport_width
        )

    if "viewport_height" in fields:

        screen.viewport_height = (
            payload.viewport_height
        )

    await db.commit()

    await db.refresh(screen)

    return {

        "status": "updated",

        "screen_id": str(screen.id),

        "screen_name": screen.screen_name,

        "app_route": screen.app_route,

        "viewport_width": screen.viewport_width,

        "viewport_height": screen.viewport_height,

        "is_enabled": screen.is_enabled,

    }


@router.get("/screens/{screen_id}")
async def get_screen_details(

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

    screen_data = await serialize_screens(
        db,
        [screen],
    )

    return screen_data[0]


@router.get("/screens/{screen_id}/figma-screenshot")
async def get_figma_screenshot(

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

    if not screen.figma_screenshot_path:

        raise HTTPException(
            status_code=404,
            detail="Figma screenshot is unavailable.",
        )

    file_path = (
        PROJECT_ROOT / screen.figma_screenshot_path
    ).resolve()

    # Prevent access outside Figma project storage.
    if not file_path.is_relative_to(
        FIGMA_STORAGE_ROOT
    ):

        raise HTTPException(
            status_code=403,
            detail="Invalid screenshot path.",
        )

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Screenshot file not found.",
        )

    return FileResponse(
        path=file_path,
        media_type="image/png",
        filename=f"{screen.screen_name}.png",
    )