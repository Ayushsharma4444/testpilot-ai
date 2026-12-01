import asyncio
import json

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, urljoin

from playwright.async_api import async_playwright

from app.browser.capture_screenshots import (
    load_frames,
    load_route_map,
    resolve_url,
    get_viewport,
)


# --------------------------------------------------
# PATHS
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

CONFIG_FILE = (
    PROJECT_DIR
    / "storage/actual/functional_test_cases.json"
)

OUTPUT_DIR = (
    PROJECT_DIR
    / "storage/actual/functional"
)

SCREENSHOT_DIR = OUTPUT_DIR / "screenshots"

REPORT_FILE = OUTPUT_DIR / "functional_test_report.json"


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

def load_config():

    if not CONFIG_FILE.exists():
        raise FileNotFoundError(CONFIG_FILE)

    return json.loads(
        CONFIG_FILE.read_text(encoding="utf-8")
    )


def load_target(config):

    frames = load_frames()

    frame_id = str(config["frame_id"])

    frame = next(
        (
            item
            for item in frames
            if str(item.get("id")) == frame_id
        ),
        None,
    )

    if frame is None:
        raise ValueError(
            f"Figma frame not found: {frame_id}"
        )

    routes = load_route_map()

    url = resolve_url(frame, routes)

    width, height = get_viewport(frame)

    return frame, url, width, height


# --------------------------------------------------
# RESULT HELPER
# --------------------------------------------------

def make_result(
    test_id,
    test_type,
    status,
    message,
    details=None,
):

    return {
        "test_id": test_id,
        "test_type": test_type,
        "status": status,
        "message": message,
        "details": details or {},
        "executed_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }


# --------------------------------------------------
# FUNCTIONAL CHECKS
# --------------------------------------------------

async def run_check(
    check,
    page,
    navigation_response,
):

    test_id = check["id"]
    test_type = check["type"]

    # ----------------------------------------------
    # 1. PAGE LOAD
    # ----------------------------------------------

    if test_type == "page_load":

        status_code = (
            navigation_response.status
            if navigation_response
            else None
        )

        if status_code is not None and 200 <= status_code < 400:

            return make_result(
                test_id,
                test_type,
                "passed",
                "Website loaded successfully.",
                {
                    "http_status": status_code,
                    "url": page.url,
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Website failed to load successfully.",
            {
                "http_status": status_code,
                "url": page.url,
            },
        )

    # ----------------------------------------------
    # 2. BODY RENDERED
    # ----------------------------------------------

    if test_type == "body_rendered":

        body = page.locator("body")

        visible = await body.is_visible()

        text = await body.inner_text()

        if visible and text.strip():

            return make_result(
                test_id,
                test_type,
                "passed",
                "Page body contains rendered content.",
                {
                    "text_length": len(text),
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Page body is empty or not visible.",
        )

    # ----------------------------------------------
    # 3. PAGE TITLE
    # ----------------------------------------------

    if test_type == "title_present":

        title = await page.title()

        if title.strip():

            return make_result(
                test_id,
                test_type,
                "passed",
                "Page title exists.",
                {
                    "title": title,
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Page title is empty.",
        )

    # ----------------------------------------------
    # 4. DOCUMENT READY
    # ----------------------------------------------

    if test_type == "document_ready":

        state = await page.evaluate(
            "() => document.readyState"
        )

        if state == "complete":

            return make_result(
                test_id,
                test_type,
                "passed",
                "Document reached complete state.",
                {
                    "ready_state": state,
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Document did not reach complete state.",
            {
                "ready_state": state,
            },
        )

    # ----------------------------------------------
    # 5. HORIZONTAL OVERFLOW
    # ----------------------------------------------

    if test_type == "horizontal_overflow":

        metrics = await page.evaluate("""
            () => {
                const root = document.documentElement;

                const width = Math.max(
                    root.scrollWidth,
                    document.body.scrollWidth
                );

                return {
                    scroll_width: width,
                    viewport_width: root.clientWidth,
                    overflow: Math.max(
                        0,
                        width - root.clientWidth
                    )
                };
            }
        """)

        overflow = metrics["overflow"]

        tolerance = check.get(
            "tolerance_px",
            3,
        )

        if overflow <= tolerance:

            return make_result(
                test_id,
                test_type,
                "passed",
                "No significant horizontal overflow.",
                metrics,
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Horizontal scrolling detected.",
            metrics,
        )

    # ----------------------------------------------
    # 6. INVALID LINKS
    # ----------------------------------------------

    if test_type == "invalid_links":

        links = await page.locator(
            "a"
        ).evaluate_all("""
            elements => elements.map(a => ({
                text: (a.innerText || "").trim(),
                href: a.getAttribute("href")
            }))
        """)

        invalid_links = []

        for link in links:

            href = link.get("href")

            if not href or not href.strip():

                invalid_links.append(link)
                continue

            parsed = urlparse(
                urljoin(page.url, href)
            )

            if parsed.scheme not in (
                "http",
                "https",
                "mailto",
                "tel",
            ):

                if parsed.scheme != "" or href.startswith("javascript:"):
                    invalid_links.append(link)

        if not invalid_links:

            return make_result(
                test_id,
                test_type,
                "passed",
                "No invalid anchor href values found.",
                {
                    "total_links": len(links),
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Invalid anchor links detected.",
            {
                "total_links": len(links),
                "invalid_links": invalid_links,
            },
        )

    # ----------------------------------------------
    # 7. BROKEN IMAGES
    # ----------------------------------------------

    if test_type == "broken_images":

        images = await page.locator(
            "img"
        ).evaluate_all("""
            elements => elements.map(img => {

                const rect = img.getBoundingClientRect();

                const style = getComputedStyle(img);

                const visible =
                    rect.width > 0 &&
                    rect.height > 0 &&
                    style.display !== "none" &&
                    style.visibility !== "hidden";

                return {
                    src: img.currentSrc || img.src,
                    complete: img.complete,
                    natural_width: img.naturalWidth,
                    visible
                };
            })
        """)

        broken = [
            image
            for image in images
            if image["visible"]
            and image["complete"]
            and image["natural_width"] == 0
        ]

        if not broken:

            return make_result(
                test_id,
                test_type,
                "passed",
                "No broken loaded images detected.",
                {
                    "total_images": len(images),
                },
            )

        return make_result(
            test_id,
            test_type,
            "failed",
            "Broken images detected.",
            {
                "total_images": len(images),
                "broken_images": broken,
            },
        )

    return make_result(
        test_id,
        test_type,
        "skipped",
        f"Unsupported check type: {test_type}",
    )


# --------------------------------------------------
# PAGE INVENTORY
# --------------------------------------------------

async def collect_page_inventory(page, limit):

    return await page.evaluate(
        """
        (limit) => {

            const buttons = [
                ...document.querySelectorAll("button")
            ].slice(0, limit).map(button => ({
                text: (button.innerText || "").trim(),
                aria_label: button.getAttribute("aria-label"),
                title: button.title,
                disabled: button.disabled
            }));

            const links = [
                ...document.querySelectorAll("a")
            ].slice(0, limit).map(link => ({
                text: (link.innerText || "").trim(),
                href: link.getAttribute("href"),
                target: link.target
            }));

            const inputs = [
                ...document.querySelectorAll("input, select, textarea")
            ].slice(0, limit).map(element => ({
                tag: element.tagName.toLowerCase(),
                type: element.type || "",
                name: element.name || "",
                id: element.id || "",
                placeholder: element.placeholder || "",
                aria_label: element.getAttribute("aria-label")
            }));

            const forms = [
                ...document.querySelectorAll("form")
            ].map(form => ({
                action: form.action,
                method: form.method,
                fields: form.querySelectorAll(
                    "input, select, textarea"
                ).length
            }));

            return {
                buttons,
                links,
                inputs,
                forms
            };
        }
        """,
        limit,
    )


# --------------------------------------------------
# SCENARIO STEP EXECUTOR
# --------------------------------------------------

async def execute_scenario_step(page, step):

    action = step["action"]

    selector = step.get("selector")

    timeout = step.get("timeout_ms", 10000)

    # URL assertion does not need a selector.
    if action == "assert_url_contains":

        expected = step["expected"]

        actual = page.url

        passed = expected in actual

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "expected": expected,
            "actual": actual,
        }

    if not selector:

        raise ValueError(
            f"Selector is required for action: {action}"
        )

    locator = page.locator(selector).first


        # ----------------------------------------------
    # ASSERT INPUT VALUE
    # ----------------------------------------------

    if action == "assert_value":

        actual = await locator.input_value(
            timeout=timeout
        )

        expected = str(step["expected"])

        passed = actual == expected

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "selector": selector,
            "expected": expected,
            "actual": actual,
        }

  

   
    # ----------------------------------------------
    # ASSERT CHECKED
    # ----------------------------------------------

    if action == "assert_checked":

        passed = await locator.is_checked(
            timeout=timeout
        )

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "selector": selector,
        }

    # ----------------------------------------------
    # ASSERT UNCHECKED
    # ----------------------------------------------

    if action == "assert_unchecked":

        passed = not await locator.is_checked(
            timeout=timeout
        )

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "selector": selector,
        }

    if action == "assert_visible":

        passed = (
            await locator.count() > 0
            and await locator.is_visible()
        )

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "selector": selector,
        }

    if action == "assert_hidden":

        count = await page.locator(selector).count()

        passed = (
            count == 0
            or not await page.locator(selector).first.is_visible()
        )

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "selector": selector,
        }

    if action == "assert_text":

        actual = await locator.inner_text(
            timeout=timeout
        )

        expected = step["expected"]

        passed = (
            expected.lower() in actual.lower()
        )

        return {
            "action": action,
            "status": "passed" if passed else "failed",
            "expected": expected,
            "actual": actual,
        }

    if action == "click":

        await locator.click(
            timeout=timeout
        )

        return {
            "action": action,
            "status": "passed",
            "selector": selector,
        }

    if action == "fill":

        value = step["value"]

        await locator.fill(
            value,
            timeout=timeout,
        )

        return {
            "action": action,
            "status": "passed",
            "selector": selector,
        }

    if action == "select_option":

        value = step["value"]

        await locator.select_option(
            value,
            timeout=timeout,
        )

        return {
            "action": action,
            "status": "passed",
            "selector": selector,
        }

    if action == "check":

        await locator.check(
            timeout=timeout
        )

        return {
            "action": action,
            "status": "passed",
            "selector": selector,
        }

    if action == "uncheck":

        await locator.uncheck(
            timeout=timeout
        )

        return {
            "action": action,
            "status": "passed",
            "selector": selector,
        }

    raise ValueError(
        f"Unsupported scenario action: {action}"
    )


# --------------------------------------------------
# RUN SCENARIOS
# --------------------------------------------------

async def run_scenario(page, scenario, base_url):

    scenario_id = scenario["id"]

    print(
        f"\nRunning scenario: {scenario_id}"
    )

    result = {
        "scenario_id": scenario_id,
        "status": "passed",
        "steps": [],
    }

    try:

        # Start every scenario from a fresh page.
        await page.goto(
            base_url,
            wait_until="domcontentloaded",
            timeout=45000,
        )

        for step in scenario.get("steps", []):

            try:

                step_result = await execute_scenario_step(
                    page,
                    step,
                )

                result["steps"].append(step_result)

                if step_result["status"] == "failed":

                    result["status"] = "failed"
                    break

            except Exception as error:

                result["status"] = "failed"

                result["steps"].append({
                    "action": step.get("action"),
                    "status": "failed",
                    "error": str(error),
                })

                break

    except Exception as error:

        result["status"] = "failed"
        result["error"] = str(error)

    print(
        f"Scenario status: {result['status']}"
    )

    return result


# --------------------------------------------------
# MAIN
# --------------------------------------------------

async def run_functional_tests():

    config = load_config()

    frame, url, width, height = load_target(config)

    frame_id = str(frame["id"])

    settle_ms = config.get(
        "settle_ms",
        1000,
    )

    max_elements = config.get(
        "max_elements",
        100,
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    SCREENSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        "\n========== TESTPILOT FUNCTIONAL ENGINE ==========\n"
    )

    print("Frame:", frame.get("name"))
    print("Frame ID:", frame_id)
    print("URL:", url)
    print("Viewport:", f"{width}x{height}")

    tests = []

    console_errors = []
    page_errors = []
    request_failures = []
    http_errors = []

    navigation_response = None

    async with async_playwright() as playwright:

        browser = await playwright.chromium.launch(
            headless=True
        )

        context = await browser.new_context(
            viewport={
                "width": width,
                "height": height,
            },
            device_scale_factor=1,
        )

        page = await context.new_page()

        page.set_default_timeout(15000)

        # Capture JavaScript console errors.
        page.on(
            "console",
            lambda message:
            console_errors.append(message.text)
            if message.type == "error" else None,
        )

        # Capture uncaught JavaScript errors.
        page.on(
            "pageerror",
            lambda error:
            page_errors.append(str(error)),
        )

        # Capture network request failures.
        page.on(
            "requestfailed",
            lambda request:
            request_failures.append({
                "url": request.url,
                "failure": request.failure,
            }),
        )

        # HTTP 4xx/5xx are recorded separately.
        # Playwright does not treat HTTP 404/503 as
        # requestfailed events.
        page.on(
            "response",
            lambda response:
            http_errors.append({
                "url": response.url,
                "status": response.status,
            })
            if response.status >= 400 else None,
        )

        try:

            navigation_response = await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=config.get(
                    "navigation_timeout_ms",
                    45000,
                ),
            )

            await page.locator("body").wait_for(
                state="attached",
                timeout=10000,
            )

            await page.evaluate("""
                async () => {
                    await document.fonts.ready;
                }
            """)

            if settle_ms:
                await page.wait_for_timeout(settle_ms)

        except Exception as error:

            print(
                "Navigation failed:",
                error,
            )

        # Run configured smoke checks.
        if navigation_response is None:

            tests.append(
                make_result(
                    "page-load",
                    "page_load",
                    "failed",
                    "Page navigation did not return a response.",
                    {
                        "url": page.url,
                    },
                )
            )

        else:

            for check in config.get("checks", []):

                print(
                    f"Running check: {check['id']}"
                )

                try:

                    result = await run_check(
                        check,
                        page,
                        navigation_response,
                    )

                    tests.append(result)

                    print(
                        result["status"].upper(),
                        "-",
                        result["message"],
                    )

                except Exception as error:

                    tests.append(
                        make_result(
                            check["id"],
                            check["type"],
                            "failed",
                            str(error),
                        )
                    )

        # Collect page elements before scenarios.
        try:

            inventory = await collect_page_inventory(
                page,
                max_elements,
            )

        except Exception as error:

            inventory = {
                "error": str(error),
            }

        # Initial page screenshot.
        screenshot_path = (
            SCREENSHOT_DIR
            / f"functional_{frame_id.replace(':', '-')}.png"
        )

        if navigation_response is not None:

            await page.screenshot(
                path=str(screenshot_path),
                full_page=False,
                animations="disabled",
                caret="hide",
                scale="css",
            )

        else:

            screenshot_path = None

        # Execute explicitly configured scenarios.
        scenarios = []

        for scenario in config.get("scenarios", []):

            result = await run_scenario(
                page,
                scenario,
                url,
            )

            scenarios.append(result)

        await context.close()

        await browser.close()

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    passed = sum(
        item["status"] == "passed"
        for item in tests
    )

    failed = sum(
        item["status"] == "failed"
        for item in tests
    )

    skipped = sum(
        item["status"] == "skipped"
        for item in tests
    )

    scenario_passed = sum(
        item["status"] == "passed"
        for item in scenarios
    )

    scenario_failed = sum(
        item["status"] == "failed"
        for item in scenarios
    )

    if failed or scenario_failed:

        overall_status = "failed"

    elif console_errors or page_errors or request_failures or http_errors:

        overall_status = "warning"

    else:

        overall_status = "passed"

    report = {
        "project": "TestPilot AI",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "target": {
            "frame_id": frame_id,
            "frame_name": frame.get("name"),
            "url": url,
            "final_url": page.url,
            "viewport": {
                "width": width,
                "height": height,
            },
            "screenshot": (
                str(screenshot_path)
                if screenshot_path else None
            ),
        },

        "summary": {
            "overall_status": overall_status,
            "total_checks": len(tests),
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "scenario_total": len(scenarios),
            "scenario_passed": scenario_passed,
            "scenario_failed": scenario_failed,
        },

        "tests": tests,

        "scenarios": scenarios,

        "page_inventory": inventory,

        "diagnostics": {
            "console_errors": console_errors,
            "page_errors": page_errors,
            "request_failures": request_failures,
            "http_errors": http_errors,
        },
    }

    REPORT_FILE.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print(
        "\n========== FUNCTIONAL TEST SUMMARY ==========\n"
    )

    print("Overall Status:", overall_status)
    print("Total Checks:", len(tests))
    print("Passed:", passed)
    print("Failed:", failed)
    print("Skipped:", skipped)

    print("Scenarios:", len(scenarios))
    print("Scenario Passed:", scenario_passed)
    print("Scenario Failed:", scenario_failed)

    print("\nReport:", REPORT_FILE)

    print("\nFunctional testing completed!")


if __name__ == "__main__":
    asyncio.run(run_functional_tests())