import asyncio
import json
import os
import re

from pathlib import Path
from urllib.parse import urljoin, urlparse

import cv2
import numpy as np

from skimage.metrics import structural_similarity

from playwright.async_api import async_playwright

from copilot import CopilotClient


BACKEND_DIR = Path(__file__).resolve().parents[2]

PROJECT_ROOT = BACKEND_DIR.parent

FIGMA_STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "figma" / "projects"
).resolve()

ACTUAL_STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "actual" / "screen-qa"
).resolve()

DIFF_STORAGE_ROOT = (
    PROJECT_ROOT / "storage" / "diff" / "screen-qa"
).resolve()


class VisualQAError(Exception):
    pass


def safe_relative_path(path: str) -> Path:

    candidate = (
        PROJECT_ROOT / path
    ).resolve()

    if not candidate.is_relative_to(
        FIGMA_STORAGE_ROOT
    ):

        raise VisualQAError(
            "Figma image path is outside permitted storage."
        )

    if not candidate.is_file():

        raise VisualQAError(
            "Figma reference screenshot does not exist."
        )

    return candidate


def build_screen_url(
    base_url: str,
    route: str,
) -> str:

    parsed = urlparse(base_url)

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
        or parsed.username
        or parsed.password
    ):

        raise VisualQAError(
            "Invalid project application URL."
        )

    if (
        not route.startswith("/")
        or route.startswith("//")
        or "://" in route
    ):

        raise VisualQAError(
            "Invalid application route."
        )

    return urljoin(
        base_url.rstrip("/") + "/",
        route.lstrip("/"),
    )


async def capture_actual_screen(
    url: str,
    width: int,
    height: int,
    output_path: Path,
) -> None:

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    async with async_playwright() as playwright:

        browser = await playwright.chromium.launch(
            headless=True,
        )

        try:

            context = await browser.new_context(

                viewport={
                    "width": width,
                    "height": height,
                },

                device_scale_factor=1,

            )

            page = await context.new_page()

            await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=30000,
            )

            # Network idle is best-effort because some applications
            # maintain persistent network connections.
            try:

                await page.wait_for_load_state(
                    "networkidle",
                    timeout=4000,
                )

            except Exception:

                pass

            await page.screenshot(

                path=str(output_path),

                full_page=True,

                animations="disabled",

                caret="hide",

                timeout=30000,

            )

            await context.close()

        finally:

            await browser.close()


def compare_screen_images(
    figma_path: Path,
    actual_path: Path,
    diff_dir: Path,
) -> dict:

    reference = cv2.imread(
        str(figma_path),
        cv2.IMREAD_COLOR,
    )

    actual = cv2.imread(
        str(actual_path),
        cv2.IMREAD_COLOR,
    )

    if reference is None or actual is None:

        raise VisualQAError(
            "Unable to read Figma or actual screenshot."
        )

    reference_height, reference_width = (
        reference.shape[:2]
    )

    actual_height, actual_width = (
        actual.shape[:2]
    )

    reference_ratio = (
        reference_width / reference_height
    )

    actual_ratio = (
        actual_width / actual_height
    )

    ratio_difference = abs(
        reference_ratio - actual_ratio
    ) / reference_ratio

    diff_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Do not stretch screenshots with materially different
    # aspect ratios. Such comparisons need manual review.
    if ratio_difference > 0.02:

        return {

            "status": "needs_review",

            "reason": "aspect_ratio_mismatch",

            "figma_dimensions": {
                "width": reference_width,
                "height": reference_height,
            },

            "actual_dimensions": {
                "width": actual_width,
                "height": actual_height,
            },

            "aspect_ratio_difference": round(
                ratio_difference,
                4,
            ),

        }

    if (
        reference_width != actual_width
        or reference_height != actual_height
    ):

        reference = cv2.resize(
            reference,
            (actual_width, actual_height),
            interpolation=cv2.INTER_AREA,
        )

    pixel_diff = cv2.absdiff(
        reference,
        actual,
    )

    # Ignore tiny anti-aliasing differences.
    different_mask = np.any(
        pixel_diff > 25,
        axis=2,
    )

    total_pixels = (
        actual_width * actual_height
    )

    different_pixels = int(
        np.count_nonzero(different_mask)
    )

    pixel_difference_percentage = (
        different_pixels / total_pixels
    ) * 100

    reference_gray = cv2.cvtColor(
        reference,
        cv2.COLOR_BGR2GRAY,
    )

    actual_gray = cv2.cvtColor(
        actual,
        cv2.COLOR_BGR2GRAY,
    )

    ssim_score, ssim_map = structural_similarity(
        reference_gray,
        actual_gray,
        data_range=255,
        full=True,
    )

    heatmap = (
        (1 - ssim_map) * 255
    ).clip(
        0,
        255,
    ).astype(
        np.uint8
    )

    heatmap_color = cv2.applyColorMap(
        heatmap,
        cv2.COLORMAP_JET,
    )

    overlay = cv2.addWeighted(
        reference,
        0.5,
        actual,
        0.5,
        0,
    )

    side_by_side = np.hstack(
        [reference, actual]
    )

    heatmap_path = diff_dir / "heatmap.png"

    overlay_path = diff_dir / "overlay.png"

    comparison_path = diff_dir / "comparison.png"

    cv2.imwrite(
        str(heatmap_path),
        heatmap_color,
    )

    cv2.imwrite(
        str(overlay_path),
        overlay,
    )

    cv2.imwrite(
        str(comparison_path),
        side_by_side,
    )

    return {

        "status": "compared",

        "figma_dimensions": {
            "width": reference_width,
            "height": reference_height,
        },

        "actual_dimensions": {
            "width": actual_width,
            "height": actual_height,
        },

        "pixel_difference_percentage": round(
            pixel_difference_percentage,
            2,
        ),

        "different_pixels": different_pixels,

        "total_pixels": total_pixels,

        "ssim_score": round(
            float(ssim_score),
            4,
        ),

        "ssim_percentage": round(
            float(ssim_score) * 100,
            2,
        ),

        "files": {

            "heatmap": str(
                heatmap_path.relative_to(PROJECT_ROOT)
            ),

            "overlay": str(
                overlay_path.relative_to(PROJECT_ROOT)
            ),

            "comparison": str(
                comparison_path.relative_to(PROJECT_ROOT)
            ),

        },

    }


def extract_json(content: str) -> dict:

    content = content.strip()

    content = re.sub(
        r"^```(?:json)?\s*",
        "",
        content,
        flags=re.IGNORECASE,
    )

    content = re.sub(
        r"\s*```$",
        "",
        content,
    )

    start = content.find("{")

    if start == -1:

        raise VisualQAError(
            "AI response did not contain JSON."
        )

    parsed, _ = json.JSONDecoder().raw_decode(
        content[start:]
    )

    return parsed


async def analyze_visual_pair(
    figma_path: Path,
    actual_path: Path,
    metrics: dict,
) -> dict:

    client = CopilotClient(
        mode="coding-agent",
    )

    await client.start()

    session = None

    try:

        session = await client.create_session(
            model=os.getenv(
                "COPILOT_MODEL",
                "auto",
            ),
        )

        prompt = f"""
You are the Visual QA analyst of TestPilot AI.

Two screenshots are attached:

1. Figma reference design.
2. Actual application screenshot.

VISUAL COMPARISON METRICS:

{json.dumps(metrics, indent=2)}

Analyze the screenshots carefully.

RULES:

- Identify meaningful visual differences.
- Do not report different live data values as bugs automatically.
- Separate observations from actual visual defect candidates.
- Do not invent expected behaviour.
- Consider layout, spacing, typography, alignment,
  colors, visibility and missing elements.
- A pixel difference alone does not prove a bug.
- Use only the provided Figma image as visual reference.
- Do not mark a finding as human-confirmed.
- If screenshots cannot be compared reliably,
  use verdict needs_review.

Return ONLY JSON:

{{
  "verdict": "match",
  "summary": "Short visual analysis summary",
  "confidence": 0.95,
  "findings": [
    {{
      "title": "Chart component mismatch",
      "description": "The displayed chart differs from the design.",
      "severity": "medium",
      "expected": "Reference design chart",
      "actual": "Different chart component",
      "confidence": 0.95
    }}
  ],
  "observations": []
}}

Allowed verdicts:
match, mismatch, needs_review

Allowed severity:
critical, high, medium, low
"""

        attachments = [

            {
                "type": "file",
                "path": str(figma_path.resolve()),
            },

            {
                "type": "file",
                "path": str(actual_path.resolve()),
            },

        ]

        response = await asyncio.wait_for(

            session.send_and_wait(
                prompt,
                attachments=attachments,
            ),

            timeout=240,

        )

        if response is None:

            raise VisualQAError(
                "Copilot did not return a visual analysis."
            )

        parsed = extract_json(
            response.data.content
        )

        if parsed.get("verdict") not in {
            "match",
            "mismatch",
            "needs_review",
        }:

            raise VisualQAError(
                "Invalid visual verdict."
            )

        if not isinstance(
            parsed.get("findings"),
            list,
        ):

            raise VisualQAError(
                "Visual findings must be a list."
            )

        if not isinstance(
            parsed.get("observations", []),
            list,
        ):

            raise VisualQAError(
                "Visual observations must be a list."
            )

        parsed["findings"] = [

            item

            for item in parsed["findings"]

            if isinstance(item, dict)

            and item.get("severity") in {
                "critical",
                "high",
                "medium",
                "low",
            }

        ]

        return parsed

    finally:

        if session:

            await session.disconnect()

        await client.stop()


async def run_screen_visual_qa(
    *,
    execution_id: str,
    figma_screenshot_path: str,
    base_url: str,
    app_route: str,
    viewport: dict,
) -> dict:

    figma_path = safe_relative_path(
        figma_screenshot_path
    )

    actual_path = (
        ACTUAL_STORAGE_ROOT
        / execution_id
        / "actual.png"
    ).resolve()

    if not actual_path.is_relative_to(
        ACTUAL_STORAGE_ROOT
    ):

        raise VisualQAError(
            "Invalid actual screenshot destination."
        )

    screen_url = build_screen_url(
        base_url,
        app_route,
    )

    await capture_actual_screen(

        url=screen_url,

        width=viewport["width"],

        height=viewport["height"],

        output_path=actual_path,

    )

    diff_dir = (
        DIFF_STORAGE_ROOT / execution_id
    ).resolve()

    metrics = compare_screen_images(
        figma_path,
        actual_path,
        diff_dir,
    )

    base_result = {

        "actual_screenshot_path": str(
            actual_path.relative_to(PROJECT_ROOT)
        ),

        "figma_screenshot_path": (
            figma_screenshot_path
        ),

        "metrics": metrics,

    }

    if metrics["status"] != "compared":

        return {

            **base_result,

            "status": "needs_review",

            "verdict": "needs_review",

            "summary": (
                "Screenshot dimensions or aspect ratio "
                "do not permit a reliable comparison."
            ),

            "findings": [],

            "observations": [],

            "error": metrics.get("reason"),

        }

    try:

        vision_result = await analyze_visual_pair(

            figma_path=figma_path,

            actual_path=actual_path,

            metrics=metrics,

        )

        comparison_status = "completed"

    except Exception as exc:

        # Preserve screenshot and computer-vision metrics
        # even if Copilot analysis is unavailable.

        vision_result = {

            "verdict": "needs_review",

            "summary": (
                "Image comparison completed, but AI analysis "
                "could not be completed."
            ),

            "confidence": 0,

            "findings": [],

            "observations": [],

        }

        comparison_status = "needs_review"

        base_result["ai_error"] = str(exc)[:1000]

    diff_files = metrics.get(
        "files",
        {},
    )

    return {

        **base_result,

        "status": comparison_status,

        "verdict": vision_result["verdict"],

        "summary": vision_result["summary"],

        "confidence": vision_result.get(
            "confidence",
            0,
        ),

        "findings": vision_result["findings"],

        "observations": vision_result.get(
            "observations",
            [],
        ),

        "diff_image_path": diff_files.get("heatmap"),

        "comparison_image_path": diff_files.get("comparison"),

    }