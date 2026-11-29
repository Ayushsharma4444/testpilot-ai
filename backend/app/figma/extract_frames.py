import asyncio
import json
import os

from pathlib import Path

from dotenv import load_dotenv

from app.figma.client import FigmaClient


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")


def extract_frames(document: dict) -> list[dict]:

    frames = []

    def traverse(node: dict, page_name: str = "Unknown"):

        node_type = node.get("type")
        current_page = page_name

        if node_type == "CANVAS":
            current_page = node.get("name", "Unknown")

        # Extract screen frames
        if node_type == "FRAME":

            bounds = node.get("absoluteBoundingBox") or {}

            size = node.get("size") or {}

            width = bounds.get("width", size.get("x"))
            height = bounds.get("height", size.get("y"))

            if width is not None and height is not None:

                frames.append({
                    "id": node.get("id"),
                    "name": node.get("name"),
                    "type": node_type,
                    "page": current_page,
                    "width": width,
                    "height": height,
                    "x": bounds.get("x"),
                    "y": bounds.get("y")
                })

        # Traverse child nodes
        for child in node.get("children", []):
            traverse(child, current_page)

    traverse(document)

    return frames


async def main():

    figma_url = os.getenv("FIGMA_FILE_URL")

    if not figma_url:
        raise ValueError(
            "FIGMA_FILE_URL missing in backend/.env"
        )

    client = FigmaClient()

    print("\nConnecting to Figma...\n")

    file_data = await client.get_file(
        figma_url=figma_url,
        depth=3
    )

    file_name = file_data.get("name", "Unknown")

    document = file_data["document"]

    frames = extract_frames(document)

    print("========== FIGMA FILE ==========")

    print(f"File Name: {file_name}")
    print(f"File Version: {file_data.get('version')}")
    print(f"Total Frames Found: {len(frames)}")

    for index, frame in enumerate(frames, start=1):

        print(f"\nFrame {index}")
        print(f"Name: {frame['name']}")
        print(f"Node ID: {frame['id']}")
        print(f"Page: {frame['page']}")
        print(
            f"Resolution: "
            f"{frame['width']} x {frame['height']}"
        )

    # Save extracted data
    output_dir = PROJECT_DIR / "storage" / "figma"

    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "figma_frames.json"

    result = {
        "file_name": file_name,
        "file_version": file_data.get("version"),
        "total_frames": len(frames),
        "frames": frames
    }

    output_file.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    print("\n================================")
    print(f"Saved: {output_file}")
    print("Figma extraction completed!")


if __name__ == "__main__":
    asyncio.run(main())