
import asyncio
import json
import re

from pathlib import Path

import httpx
from dotenv import load_dotenv

from app.figma.client import FigmaClient


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")

FRAMES_FILE = (
    PROJECT_DIR / "storage" / "figma" / "figma_frames.json"
)

OUTPUT_DIR = (
    PROJECT_DIR / "storage" / "figma" / "screenshots"
)

MANIFEST_FILE = (
    PROJECT_DIR / "storage" / "figma" / "export_manifest.json"
)


def safe_name(value: str) -> str:
    """Convert frame names into safe filenames."""

    value = value.strip().lower()
    value = re.sub(r"[^\w.-]+", "-", value)
    return value.strip("-") or "unnamed-frame"


def load_frames() -> list[dict]:

    if not FRAMES_FILE.exists():
        raise FileNotFoundError(
            f"Frames JSON not found: {FRAMES_FILE}"
        )

    data = json.loads(
        FRAMES_FILE.read_text(encoding="utf-8")
    )

    frames = data.get("frames", [])

    if not frames:
        raise ValueError("No frames found in Figma JSON")

    return frames


async def export_images():

    figma = FigmaClient()

    figma_url = __import__("os").getenv("FIGMA_FILE_URL")

    if not figma_url:
        raise ValueError("FIGMA_FILE_URL missing in .env")

    file_key = figma.extract_file_key(figma_url)

    frames = load_frames()

    valid_frames = [
        frame for frame in frames if frame.get("id")
    ]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n========== FIGMA IMAGE EXPORT ==========\n")
    print(f"Total frames: {len(valid_frames)}")

    headers = {
        "X-Figma-Token": figma.token
    }

    manifest = []

    # Batch node IDs to reduce Figma API calls.
    batch_size = 50

    async with httpx.AsyncClient(
        timeout=90.0,
        follow_redirects=True
    ) as client:

        for start in range(0, len(valid_frames), batch_size):

            batch = valid_frames[start:start + batch_size]

            node_ids = [
                frame["id"] for frame in batch
            ]

            params = {
                "ids": ",".join(node_ids),
                "format": "png",
                "scale": 1
            }

            print(
                f"\nRequesting images for "
                f"{len(batch)} frames..."
            )

            response = await client.get(
                f"https://api.figma.com/v1/images/{file_key}",
                headers=headers,
                params=params
            )

            if response.status_code == 429:
                retry_after = response.headers.get(
                    "Retry-After", "unknown"
                )

                raise RuntimeError(
                    "Figma API rate limit reached. "
                    f"Retry after: {retry_after} seconds"
                )

            response.raise_for_status()

            image_data = response.json()

            image_urls = image_data.get("images", {})

            for frame in batch:

                node_id = frame["id"]
                frame_name = frame.get("name", "unnamed")
                page_name = frame.get("page", "unknown")

                image_url = image_urls.get(node_id)

                safe_page = safe_name(page_name)
                safe_frame = safe_name(frame_name)
                safe_id = safe_name(node_id)

                page_dir = OUTPUT_DIR / safe_page
                page_dir.mkdir(
                    parents=True,
                    exist_ok=True
                )

                filename = (
                    f"{safe_frame}__{safe_id}.png"
                )

                output_path = page_dir / filename

                record = {
                    "node_id": node_id,
                    "name": frame_name,
                    "page": page_name,
                    "width": frame.get("width"),
                    "height": frame.get("height"),
                    "status": "failed",
                    "file_path": None
                }

                if not image_url:

                    record["error"] = (
                        "Figma could not render this node"
                    )

                    print(f"SKIPPED: {frame_name}")

                    manifest.append(record)
                    continue

                try:

                    image_response = await client.get(
                        image_url
                    )

                    image_response.raise_for_status()

                    if not image_response.content.startswith(
                        b"\x89PNG\r\n\x1a\n"
                    ):
                        raise ValueError(
                            "Downloaded file is not a valid PNG"
                        )

                    output_path.write_bytes(
                        image_response.content
                    )

                    record["status"] = "success"

                    record["file_path"] = str(
                        output_path.relative_to(PROJECT_DIR)
                    )

                    print(f"EXPORTED: {frame_name}")

                except Exception as error:

                    record["error"] = str(error)

                    print(
                        f"FAILED: {frame_name} - {error}"
                    )

                manifest.append(record)

    MANIFEST_FILE.write_text(
        json.dumps(
            {
                "total_frames": len(valid_frames),
                "successful": sum(
                    item["status"] == "success"
                    for item in manifest
                ),
                "failed": sum(
                    item["status"] == "failed"
                    for item in manifest
                ),
                "frames": manifest
            },
            indent=4
        ),
        encoding="utf-8"
    )

    successful = sum(
        item["status"] == "success"
        for item in manifest
    )

    failed = len(manifest) - successful

    print("\n========== EXPORT SUMMARY ==========")
    print(f"Total: {len(manifest)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Manifest: {MANIFEST_FILE}")
    print("\nFigma export completed!")


if __name__ == "__main__":
    asyncio.run(export_images())
