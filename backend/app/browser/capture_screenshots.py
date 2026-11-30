
import asyncio
import json
import os
import re

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from playwright.async_api import async_playwright

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")

FRAMES_FILE = (
    PROJECT_DIR / "storage" / "figma" / "figma_frames.json"
)

ROUTE_MAP_FILE = (
    PROJECT_DIR / "storage" / "actual" / "frame_routes.json"
)

OUTPUT_DIR = (
    PROJECT_DIR / "storage" / "actual" / "screenshots"
)

MANIFEST_FILE = (
    PROJECT_DIR / "storage" / "actual" / "capture_manifest.json"
)


def safe_name(value: str) -> str:

    value = value.strip().lower()
    value = re.sub(r"[^\w.-]+", "-", value)

    return value.strip("-") or "unnamed"


def load_frames() -> list[dict]:

    if not FRAMES_FILE.exists():
        raise FileNotFoundError(
            f"Figma frames file not found: {FRAMES_FILE}"
        )

    data = json.loads(
        FRAMES_FILE.read_text(encoding="utf-8")
    )

    frames = data.get("frames", [])

    if not frames:
        raise ValueError("No Figma frames available")

    return frames


def load_route_map() -> dict:

    if not ROUTE_MAP_FILE.exists():
        return {}

    routes = json.loads(
        ROUTE_MAP_FILE.read_text(encoding="utf-8")
    )

    if not isinstance(routes, dict):
        raise ValueError("Route map must be a JSON object")

    return routes


def resolve_url(frame: dict, routes: dict) -> str:

    default_url = os.getenv("TARGET_WEBSITE_URL", "")

    frame_id = frame.get("id")
    frame_name = frame.get("name")

    url = (
        routes.get(frame_id)
        or routes.get(frame_name)
        or routes.get("default")
        or default_url
    )

    if not url:
        raise ValueError(
            f"No website URL configured for frame: {frame_name}"
        )

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(
            f"Invalid website URL for frame: {frame_name}"
        )

    return url


def get_viewport(frame: dict) -> tuple[int, int]:

    raw_width = frame.get("width")
    raw_height = frame.get("height")

    if raw_width is None or raw_height is None:
        raise ValueError(
            f"Missing dimensions for frame: {frame.get('name')}"
        )

    width = round(float(raw_width))
    height = round(float(raw_height))

    if not (0 < width <= 10000 and 0 < height <= 10000):
        raise ValueError(
            f"Invalid viewport: {width}x{height}"
        )

    return width, height


async def capture_screenshots():

    frames = load_frames()

    # TEMPORARY FILTER: Test only Dashboard #1
    TEST_FRAME_IDS = {"403:14"}

    frames = [
        frame
        for frame in frames
        if str(frame.get("id")) in TEST_FRAME_IDS
    ]

    if not frames:
        raise ValueError("No matching Figma frames found!")

    routes = load_route_map()

    print(f"Selected frames for testing: {len(frames)}")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    settle_ms = int(
        os.getenv("SCREENSHOT_SETTLE_MS", "700")
    )

    if not 0 <= settle_ms <= 10000:
        raise ValueError("SCREENSHOT_SETTLE_MS must be 0-10000")

    manifest = []

    print("\n========== TESTPILOT BROWSER CAPTURE ==========\n")
    print(f"Total Figma frames: {len(frames)}")

    async with async_playwright() as playwright:

        browser = await playwright.chromium.launch(
            headless=True
        )

        try:

            for index, frame in enumerate(frames, start=1):

                frame_name = frame.get("name", "unnamed")
                frame_id = frame.get("id", "")

                print(
                    f"\n[{index}/{len(frames)}] "
                    f"Capturing: {frame_name}"
                )

                record = {
                    "frame_id": frame_id,
                    "frame_name": frame_name,
                    "status": "failed",
                    "viewport": None,
                    "url": None,
                    "screenshot_path": None,
                    "http_status": None,
                    "page_title": None,
                    "console_errors": [],
                    "page_errors": []
                }

                context = None

                try:

                    width, height = get_viewport(frame)
                    url = resolve_url(frame, routes)

                    is_mobile = width <= 600

                    record["viewport"] = {
                        "width": width,
                        "height": height,
                        "device_scale_factor": 1,
                        "is_mobile": is_mobile
                    }

                    record["url"] = url

                    # Match the Figma frame dimensions exactly.
                    context = await browser.new_context(
                        viewport={
                            "width": width,
                            "height": height
                        },
                        device_scale_factor=1,
                        is_mobile=is_mobile,
                        has_touch=is_mobile,
                        reduced_motion="reduce"
                    )

                    page = await context.new_page()

                    page.set_default_timeout(15000)

                    page.on(
                        "console",
                        lambda message, r=record:
                        r["console_errors"].append(message.text)
                        if message.type == "error" else None
                    )

                    page.on(
                        "pageerror",
                        lambda error, r=record:
                        r["page_errors"].append(str(error))
                    )

                    response = await page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=45000
                    )

                    await page.locator("body").wait_for(
                        state="attached",
                        timeout=10000
                    )

                    # Wait for web fonts to finish loading.
                    await page.evaluate("""
                        async () => {
                            await document.fonts.ready;
                            return true;
                        }
                    """)

                    # Small configurable wait for UI rendering.
                    if settle_ms:
                        await page.wait_for_timeout(settle_ms)

                    record["http_status"] = (
                        response.status if response else None
                    )

                    record["page_title"] = await page.title()
                    record["final_url"] = page.url

                    page_folder = (
                        OUTPUT_DIR / safe_name(frame.get("page", "unknown"))
                    )

                    page_folder.mkdir(
                        parents=True,
                        exist_ok=True
                    )

                    filename = (
                        f"{safe_name(frame_name)}"
                        f"__{safe_name(frame_id)}.png"
                    )

                    screenshot_path = page_folder / filename

                    # Capture only the viewport, not full scrollable page.
                    await page.screenshot(
                        path=str(screenshot_path),
                        full_page=False,
                        animations="disabled",
                        caret="hide",
                        scale="css"
                    )

                    record["status"] = "success"

                    record["screenshot_path"] = str(
                        screenshot_path.relative_to(PROJECT_DIR)
                    )

                    print(
                        f"SUCCESS: {width}x{height} "
                        f"-> {filename}"
                    )

                except Exception as error:

                    record["error"] = str(error)

                    print(
                        f"FAILED: {frame_name} - {error}"
                    )

                finally:

                    if context is not None:
                        await context.close()

                    manifest.append(record)

        finally:
            await browser.close()

    successful = sum(
        item["status"] == "success"
        for item in manifest
    )

    failed = len(manifest) - successful

    result = {
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "total_frames": len(manifest),
        "successful": successful,
        "failed": failed,
        "captures": manifest
    }

    MANIFEST_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    MANIFEST_FILE.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    print("\n========== CAPTURE SUMMARY ==========")
    print(f"Total: {len(manifest)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Manifest: {MANIFEST_FILE}")
    print("\nBrowser capture completed!")


if __name__ == "__main__":
    asyncio.run(capture_screenshots())
