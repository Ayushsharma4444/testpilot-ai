import asyncio
import json

from pathlib import Path

from copilot import CopilotClient
from copilot.session_events import AssistantMessageData

from app.agents.test_copilot_vision import BACKEND_DIR, PROJECT_DIR, get_image_pair
from app.schemas.visual_analysis import VisualQAAnalysis


async def analyze_structured():

    # Select one representative screenshot pair.
    pair = get_image_pair()

    figma_path = Path(pair["figma_path"]).resolve()
    actual_path = Path(pair["actual_path"]).resolve()

    metrics = pair.get("metrics", {})

    prompt = f"""
You are TestPilot AI, an expert visual QA engineer.

Analyze the two attached screenshots.

Image 1: Figma reference design.
Image 2: Actual website screenshot.

Comparison metrics:
{json.dumps(metrics, indent=2)}

Your task:

1. Determine whether both screenshots represent the same page.
2. Identify the page type in each screenshot.
3. Classify the result as:
   - match
   - page_mismatch
   - uncertain

IMPORTANT RULES:

- If the screenshots represent completely different pages or applications,
  classify the result as page_mismatch.
- Do not report every visual difference as an individual UI bug.
- When page_mismatch is detected, use an empty findings list.
- If the pages match, identify specific visual defects.
- Do not invent missing elements or measurements.
- Only provide bounding boxes when their locations can be estimated
  reliably from the screenshots.
- Use a confidence score between 0 and 1.
- Set requires_human_review to true when the result is uncertain.

Return only data matching the requested structured schema.
"""

    async with CopilotClient(mode="coding-agent") as client:

        async with await client.create_session(
            model="auto"
        ) as session:

            response = await session.send_and_wait(
                prompt,
                attachments=[
                    {
                        "type": "file",
                        "path": str(figma_path),
                        "displayName": "figma_reference.png",
                    },
                    {
                        "type": "file",
                        "path": str(actual_path),
                        "displayName": "actual_website.png",
                    },
                ],
                response_schema=VisualQAAnalysis,
            )

    if response is None or not isinstance(
        response.data, AssistantMessageData
    ):
        raise RuntimeError("Copilot did not return a valid structured response.")

    result = VisualQAAnalysis.model_validate_json(
        response.data.content
    )

    # Save structured result.
    BACKEND_DIR = Path(__file__).resolve().parents[2]
    PROJECT_DIR = BACKEND_DIR.parent
    STORAGE_DIR = PROJECT_DIR / "storage"
    output_dir = STORAGE_DIR / "diff" / "ai_analysis"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "structured_vision_analysis.json"

    output_data = {
        "project": "TestPilot AI",
        "frame_id": pair["frame_id"],
        "frame_name": pair["frame_name"],
        "screenshots": {
            "figma": str(figma_path),
            "actual": str(actual_path),
        },
        "metrics": metrics,
        "analysis": result.model_dump(mode="json"),
    }

    output_path.write_text(
        json.dumps(output_data, indent=4),
        encoding="utf-8",
    )

    print("\nSTRUCTURED VISUAL QA RESULT")
    print(json.dumps(output_data, indent=4))

    print(f"\nReport saved: {output_path}")


if __name__ == "__main__":
    asyncio.run(analyze_structured())