import asyncio
import json

from pathlib import Path

from copilot import CopilotClient
from copilot.session_events import AssistantMessageData

from app.agents.test_copilot_vision import BACKEND_DIR, PROJECT_DIR, get_image_pair
from app.schemas.visual_analysis import VisualQAAnalysis

import os

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")

COPILOT_ANALYSIS_TIMEOUT = float(
    os.getenv("COPILOT_ANALYSIS_TIMEOUT_SECONDS", "240")
)

async def analyze_structured():

    # Select one representative screenshot pair.
    pair = get_image_pair()

    figma_path = Path(pair["figma_path"]).resolve()
    actual_path = Path(pair["actual_path"]).resolve()

    metrics = pair.get("metrics", {})

    prompt = prompt = f"""
You are TestPilot AI, an expert visual regression
and software QA engineer.

Analyze the two attached screenshots.

IMAGE 1:
Figma reference design.

IMAGE 2:
Actual deployed website screenshot.

OpenCV comparison metrics:

{json.dumps(metrics, indent=2)}

YOUR RESPONSIBILITIES:

1. Identify whether both screenshots represent
   the same application and page.

2. Identify actual UI design defects.

3. Distinguish visual defects from dynamic content.

4. Generate structured findings.

PAGE MATCHING RULES:

- Same application and same page purpose means MATCH.
- Different applications or unrelated page purposes
  mean PAGE_MISMATCH.
- Different dates or numerical values alone do not
  indicate a page mismatch.

DYNAMIC CONTENT RULES:

Dashboard data may change over time.

Examples:
- Dates
- Sales numbers
- Revenue
- Orders
- User counts
- Chart values
- Timestamps

Do not classify these differences as confirmed
visual bugs unless the expected content is specified.

For dynamic differences:

finding_type = dynamic_content
is_bug = false
severity = info

VISUAL BUG DETECTION:

Identify:

- Incorrect spacing
- Incorrect alignment
- Wrong typography
- Color mismatch
- Missing UI elements
- Extra UI elements
- Incorrect component dimensions
- Broken chart layouts
- Incorrect borders and shadows
- Responsive layout defects

CLASSIFICATION:

visual_defect:
A difference in actual visual implementation.

content_mismatch:
Static content differs from the reference.

dynamic_content:
Data changes naturally between screenshots.

observation:
A difference that needs additional investigation.

BUG VALIDATION:

- Do not invent defects.
- Do not report tiny rendering differences as bugs.
- Do not consider every OpenCV difference region a bug.
- Group related issues where appropriate.
- Keep confidence between 0 and 1.
- Use lowercase category and severity values.

BOUNDING BOX:

Use coordinates relative to the original screenshot.

Only provide a bounding box when you can reliably
identify the defect location.

EXPECTED AND ACTUAL:

For every finding, provide explicit expected and
actual observations.

RECOMMENDATION:

Provide an actionable recommendation.

PAGE MISMATCH:

If the screenshots represent different applications,
return page_mismatch and an empty findings list.

HUMAN REVIEW:

Set requires_human_review to true when the finding
cannot be confidently validated.

STRICT STRUCTURED OUTPUT RULES:

- Every schema field is mandatory.
- Never omit any field.
- If bounding_box cannot be identified reliably,
  return bounding_box as null.
- If there are no findings, return findings as [].
- Always provide requires_human_review as true or false.
- Do not return additional properties.

Return structured data matching the supplied schema.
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
                timeout=COPILOT_ANALYSIS_TIMEOUT,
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