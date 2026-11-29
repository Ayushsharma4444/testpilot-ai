import asyncio
import json

from pathlib import Path

from copilot import CopilotClient
from copilot.session_events import AssistantMessageData


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

# Input files
COMPARISON_REPORT = (
    PROJECT_DIR / "storage/diff/comparison_report.json"
)

FIGMA_MANIFEST = (
    PROJECT_DIR / "storage/figma/export_manifest.json"
)

ACTUAL_MANIFEST = (
    PROJECT_DIR / "storage/actual/capture_manifest.json"
)

# Output
OUTPUT_DIR = (
    PROJECT_DIR / "storage/diff/ai_analysis"
)


def load_json(path: Path) -> dict:

    if not path.exists():
        raise FileNotFoundError(
            f"File not found: {path}"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def resolve_path(path: str) -> Path:

    result = Path(path)

    if not result.is_absolute():
        result = PROJECT_DIR / result

    return result.resolve()


def get_image_pair():

    comparison = load_json(COMPARISON_REPORT)

    figma_data = load_json(FIGMA_MANIFEST)

    actual_data = load_json(ACTUAL_MANIFEST)

    figma_frames = {
        str(frame["node_id"]): frame
        for frame in figma_data.get("frames", [])
        if frame.get("node_id")
    }

    actual_frames = {
        str(frame["frame_id"]): frame
        for frame in actual_data.get("captures", [])
        if frame.get("frame_id")
    }

    # Select one successfully compared frame.
    for item in comparison.get("results", []):

        if item.get("status") != "compared":
            continue

        frame_id = str(item["frame_id"])

        figma_frame = figma_frames.get(frame_id)

        actual_frame = actual_frames.get(frame_id)

        if not figma_frame or not actual_frame:
            continue

        if (
            figma_frame.get("status") != "success"
            or actual_frame.get("status") != "success"
        ):
            continue

        figma_path = resolve_path(
            figma_frame["file_path"]
        )

        actual_path = resolve_path(
            actual_frame["screenshot_path"]
        )

        if figma_path.exists() and actual_path.exists():

            return {
                "frame_id": frame_id,
                "frame_name": item["frame_name"],
                "figma_path": figma_path,
                "actual_path": actual_path,
                "metrics": {
                    "pixel_difference": item[
                        "pixel_difference_percentage"
                    ],
                    "ssim": item["ssim_score"],
                    "regions": item["difference_regions"][:10]
                }
            }

    raise RuntimeError(
        "No valid matching screenshot pair found."
    )


async def analyze_images(pair: dict):

    print("\nConnecting to GitHub Copilot...")

    prompt = f"""
You are TestPilot AI, a professional visual QA analyst.

You have received two screenshots:

1. Figma reference design.
2. Actual website screenshot captured using Playwright.

Compare both screenshots visually.

Project information:

Frame ID: {pair['frame_id']}
Frame Name: {pair['frame_name']}

OpenCV Metrics:

{json.dumps(pair['metrics'], indent=2)}

Your tasks:

1. Identify major layout differences.
2. Identify color differences.
3. Identify typography differences.
4. Identify spacing and alignment differences.
5. Identify missing or additional UI elements.
6. Explain the most significant visual mismatches.

Rules:

- Use the attached images as primary visual evidence.
- Do not invent measurements.
- Do not classify every visual difference as a confirmed software bug.
- Clearly distinguish observations from assumptions.
- Return concise, structured findings.

This is a visual analysis experiment.
The two designs may intentionally be different.
"""

    attachments = [
        {
            "type": "file",
            "path": str(pair["figma_path"]),
            "displayName": "figma_reference.png"
        },
        {
            "type": "file",
            "path": str(pair["actual_path"]),
            "displayName": "actual_website.png"
        }
    ]

    async with CopilotClient(
        mode="coding-agent"
    ) as client:

        async with await client.create_session(
            model="auto"
        ) as session:

            print("Sending two screenshots to Copilot...")

            response = await session.send_and_wait(
                prompt,
                attachments=attachments
            )

            if not response:
                raise RuntimeError(
                    "Copilot returned an empty response."
                )

            if not isinstance(
                response.data,
                AssistantMessageData
            ):
                raise RuntimeError(
                    "Unexpected Copilot response type."
                )

            return response.data.content


async def main():

    print("\n========== TESTPILOT AI VISION TEST ==========")

    pair = get_image_pair()

    print("\nSelected Frame:")
    print("Frame ID:", pair["frame_id"])
    print("Frame Name:", pair["frame_name"])

    print("\nFigma Image:", pair["figma_path"])
    print("Actual Image:", pair["actual_path"])

    try:

        result = await analyze_images(pair)

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        output_file = (
            OUTPUT_DIR / "vision_analysis.txt"
        )

        output_file.write_text(
            result,
            encoding="utf-8"
        )

        print("\n========== AI VISUAL ANALYSIS ==========\n")

        print(result)

        print("\nSaved:", output_file)

    except Exception as error:

        print("\nVISION ANALYSIS FAILED")
        print("Error:", error)

        raise


if __name__ == "__main__":
    asyncio.run(main())