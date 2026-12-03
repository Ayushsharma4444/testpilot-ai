import os
import re

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")

FIGMA_API_BASE = "https://api.figma.com/v1"


class FigmaSyncError(Exception):
    pass


def get_figma_token() -> str:
    token = os.getenv("FIGMA_ACCESS_TOKEN")

    if not token:
        raise FigmaSyncError(
            "FIGMA_ACCESS_TOKEN is missing from backend/.env"
        )

    return token


def extract_figma_file_key(figma_url: str) -> str:
    parsed = urlparse(figma_url)

    if parsed.hostname not in {
        "figma.com",
        "www.figma.com",
    }:
        raise FigmaSyncError("Invalid Figma URL.")

    parts = parsed.path.strip("/").split("/")

    allowed_types = {
        "design",
        "file",
        "proto",
        "board",
    }

    if len(parts) < 2 or parts[0] not in allowed_types:
        raise FigmaSyncError(
            "Unable to extract Figma file key from URL."
        )

    file_key = parts[1]

    if not re.fullmatch(r"[a-zA-Z0-9]+", file_key):
        raise FigmaSyncError("Invalid Figma file key.")

    return file_key


async def fetch_figma_file(
    client: httpx.AsyncClient,
    file_key: str,
) -> dict:

    response = await client.get(
        f"{FIGMA_API_BASE}/files/{file_key}",
        params={
            "depth": 2,
        },
    )

    if response.status_code == 403:
        raise FigmaSyncError(
            "Figma access denied. Check token permissions."
        )

    if response.status_code == 404:
        raise FigmaSyncError(
            "Figma file not found."
        )

    if response.status_code == 429:
        raise FigmaSyncError(
            "Figma API rate limit reached. Try again later."
        )

    response.raise_for_status()

    return response.json()


def extract_top_level_frames(
    document: dict,
) -> list[dict]:

    frames = []

    pages = document.get("children", [])

    for page in pages:

        page_name = page.get("name", "Unnamed Page")

        for node in page.get("children", []):

            node_type = node.get("type")

            # Screen-level design frames only.
            if node_type != "FRAME":
                continue

            if node.get("visible") is False:
                continue

            bounds = node.get("absoluteBoundingBox") or {}

            width = bounds.get("width", 0)
            height = bounds.get("height", 0)

            if width <= 0 or height <= 0:
                continue

            frames.append({
                "figma_node_id": node["id"],
                "screen_name": node.get(
                    "name",
                    "Unnamed Screen",
                ),
                "figma_page_name": page_name,
                "width": round(width),
                "height": round(height),
                "node_type": node_type,
                "bounds": bounds,
            })

    return frames


async def export_frame_screenshots(
    client: httpx.AsyncClient,
    file_key: str,
    frames: list[dict],
    project_id: str,
) -> tuple[dict[str, str], list[str]]:

    screenshot_paths = {}
    warnings = []

    storage_dir = (
        PROJECT_ROOT
        / "storage"
        / "figma"
        / "projects"
        / project_id
        / "screens"
    )

    storage_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    frame_ids = [
        frame["figma_node_id"]
        for frame in frames
    ]

    # Export in batches to avoid oversized API requests.
    batch_size = 20

    for start in range(0, len(frame_ids), batch_size):

        batch = frame_ids[start:start + batch_size]

        response = await client.get(
            f"{FIGMA_API_BASE}/images/{file_key}",
            params={
                "ids": ",".join(batch),
                "format": "png",
                "scale": 2,
            },
        )

        if response.is_error:
            warnings.append(
                f"Screenshot export failed for batch {start // batch_size + 1}."
            )
            continue

        image_data = response.json()
        image_urls = image_data.get("images", {})

        for node_id in batch:

            image_url = image_urls.get(node_id)

            if not image_url:
                warnings.append(
                    f"Screenshot unavailable for frame {node_id}."
                )
                continue

            try:
                image_response = await client.get(
                    image_url,
                    follow_redirects=True,
                )

                image_response.raise_for_status()

                safe_node_id = node_id.replace(":", "-")

                filename = f"{safe_node_id}.png"

                file_path = storage_dir / filename

                file_path.write_bytes(
                    image_response.content
                )

                relative_path = file_path.relative_to(
                    PROJECT_ROOT
                )

                screenshot_paths[node_id] = str(
                    relative_path
                )

            except httpx.HTTPError:
                warnings.append(
                    f"Unable to download screenshot for {node_id}."
                )

    return screenshot_paths, warnings


async def sync_figma_screens(
    figma_url: str,
    project_id: str,
) -> dict:

    token = get_figma_token()

    file_key = extract_figma_file_key(figma_url)

    headers = {
        "X-Figma-Token": token,
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(
        headers=headers,
        timeout=120,
    ) as client:

        figma_data = await fetch_figma_file(
            client,
            file_key,
        )

        document = figma_data.get("document")

        if not document:
            raise FigmaSyncError(
                "Figma document structure not found."
            )

        frames = extract_top_level_frames(document)

        if not frames:
            raise FigmaSyncError(
                "No eligible top-level FRAME nodes found."
            )

        screenshot_paths, warnings = (
            await export_frame_screenshots(
                client=client,
                file_key=file_key,
                frames=frames,
                project_id=project_id,
            )
        )

    for frame in frames:

        frame["figma_screenshot_path"] = (
            screenshot_paths.get(
                frame["figma_node_id"]
            )
        )

        frame["screenshot_available"] = (
            frame["figma_node_id"] in screenshot_paths
        )

    return {
        "file_key": file_key,
        "file_name": figma_data.get(
            "name",
            "Unnamed Figma File",
        ),
        "version": figma_data.get("version"),
        "last_modified": figma_data.get("lastModified"),
        "synced_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "frames": frames,
        "warnings": warnings,
    }