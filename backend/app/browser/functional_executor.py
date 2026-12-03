import re

from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

from playwright.async_api import (
    async_playwright,
    TimeoutError as PlaywrightTimeoutError,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

SCREENSHOT_ROOT = (
    PROJECT_ROOT
    / "storage"
    / "actual"
    / "functional"
)


class FunctionalExecutionError(Exception):
    pass


class NeedsInputError(Exception):
    pass


class ManualReviewError(Exception):
    pass


def same_origin(
    first_url: str,
    second_url: str,
) -> bool:

    first = urlparse(first_url)
    second = urlparse(second_url)

    return (
        first.scheme == second.scheme
        and first.netloc == second.netloc
    )


def build_locator(
    page,
    locator_spec: dict,
):

    strategy = locator_spec["strategy"]

    value = locator_spec["value"]

    exact = locator_spec.get(
        "exact",
        True,
    )

    if strategy == "role":

        role = locator_spec.get("role")

        if not role:

            raise FunctionalExecutionError(
                "Role locator requires a role value."
            )

        return page.get_by_role(
            role,
            name=value,
            exact=exact,
        )

    if strategy == "label":

        return page.get_by_label(
            value,
            exact=exact,
        )

    if strategy == "placeholder":

        return page.get_by_placeholder(
            value,
            exact=exact,
        )

    if strategy == "text":

        return page.get_by_text(
            value,
            exact=exact,
        )

    if strategy == "test_id":

        return page.get_by_test_id(
            value,
        )

    raise FunctionalExecutionError(
        f"Unsupported locator strategy: {strategy}"
    )


def resolve_action_value(
    action: dict,
    runtime_data: dict,
) -> str:

    data_key = action.get("data_key")

    if data_key:

        if data_key not in runtime_data:

            raise NeedsInputError(
                f"Required test data is missing: {data_key}"
            )

        return runtime_data[data_key]

    value = action.get("value")

    if value is None:

        raise NeedsInputError(
            "Required action value is missing."
        )

    return str(value)


async def execute_action(
    page,
    action: dict,
    base_url: str,
    screen_route: str,
    runtime_data: dict,
) -> str:

    action_type = action["action"]

    timeout = action.get(
        "timeout_ms",
        5000,
    )

    if action_type == "manual_review":

        raise ManualReviewError(
            action.get(
                "note",
                "Manual review required.",
            )
        )

    if action_type == "navigate":

        route = action["route"]

        if (
            not route.startswith("/")
            or route.startswith("//")
            or "://" in route
        ):

            raise FunctionalExecutionError(
                "Only relative application routes are allowed."
            )

        if route != screen_route:

            raise FunctionalExecutionError(
                "Execution plan contains a route different "
                "from the configured screen route."
            )

        target_url = urljoin(
            base_url.rstrip("/") + "/",
            route.lstrip("/"),
        )

        if not same_origin(
            target_url,
            base_url,
        ):

            raise FunctionalExecutionError(
                "Navigation outside the configured application is blocked."
            )

        await page.goto(
            target_url,
            wait_until="domcontentloaded",
            timeout=timeout,
        )

        return "Navigation completed."

    locator_spec = action.get("locator")

    locator = None

    if locator_spec:

        locator = build_locator(
            page,
            locator_spec,
        )

    if action_type == "click":

        await locator.click(
            timeout=timeout,
        )

        return "Click action completed."

    if action_type == "fill":

        value = resolve_action_value(
            action,
            runtime_data,
        )

        await locator.fill(
            value,
            timeout=timeout,
        )

        return "Input value entered."

    if action_type == "select_option":

        value = resolve_action_value(
            action,
            runtime_data,
        )

        await locator.select_option(
            value,
            timeout=timeout,
        )

        return "Selection completed."

    if action_type == "check":

        await locator.check(
            timeout=timeout,
        )

        return "Checkbox checked."

    if action_type == "uncheck":

        await locator.uncheck(
            timeout=timeout,
        )

        return "Checkbox unchecked."

    if action_type == "press":

        await locator.press(
            action["key"],
            timeout=timeout,
        )

        return "Keyboard action completed."

    if action_type == "assert_visible":

        await locator.wait_for(
            state="visible",
            timeout=timeout,
        )

        return "Element visibility assertion passed."

    if action_type == "assert_hidden":

        await locator.wait_for(
            state="hidden",
            timeout=timeout,
        )

        return "Element hidden assertion passed."

    if action_type == "assert_text":

        expected = action.get("expected")

        if expected is None:

            raise FunctionalExecutionError(
                "assert_text requires an expected value."
            )

        actual = await locator.inner_text(
            timeout=timeout,
        )

        if expected.casefold() not in actual.casefold():

            raise FunctionalExecutionError(
                "Expected text was not found in the element."
            )

        return "Text assertion passed."

    if action_type == "assert_url":

        expected = action.get("expected")

        if not expected:

            raise FunctionalExecutionError(
                "assert_url requires an expected route."
            )

        actual_path = urlparse(
            page.url
        ).path.rstrip("/") or "/"

        expected_path = expected.rstrip("/") or "/"

        if actual_path != expected_path:

            raise FunctionalExecutionError(
                f"URL assertion failed. Expected route: {expected_path}; "
                f"Actual route: {actual_path}"
            )

        return "URL assertion passed."

    if action_type == "assert_value":

        expected = action.get("expected")

        if expected is None:

            raise FunctionalExecutionError(
                "assert_value requires an expected value."
            )

        actual = await locator.input_value(
            timeout=timeout,
        )

        if actual != expected:

            raise FunctionalExecutionError(
                "Input value did not match expected value."
            )

        return "Input value assertion passed."

    if action_type == "assert_checked":

        expected = action.get(
            "expected",
            "true",
        )

        expected_checked = (
            str(expected).lower() == "true"
        )

        actual_checked = await locator.is_checked(
            timeout=timeout,
        )

        if actual_checked != expected_checked:

            raise FunctionalExecutionError(
                "Checkbox state did not match expected state."
            )

        return "Checkbox assertion passed."

    if action_type == "wait_for":

        if locator is None:

            raise FunctionalExecutionError(
                "wait_for requires a locator."
            )

        await locator.wait_for(
            state="visible",
            timeout=timeout,
        )

        return "Wait completed."

    raise FunctionalExecutionError(
        f"Unsupported action: {action_type}"
    )


def safe_filename(value: str) -> str:

    return re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        value,
    )[:100]


async def execute_screen_functional_tests(
    *,
    execution_id: str,
    base_url: str,
    screen_route: str,
    viewport: dict,
    test_cases: list[dict],
    runtime_data: dict[str, str],
) -> dict:

    parsed_base = urlparse(base_url)

    if (
        parsed_base.scheme not in {"http", "https"}
        or not parsed_base.netloc
        or parsed_base.username
        or parsed_base.password
    ):

        raise FunctionalExecutionError(
            "Invalid application base URL."
        )

    if (
        not screen_route.startswith("/")
        or screen_route.startswith("//")
    ):

        raise FunctionalExecutionError(
            "Invalid screen route."
        )

    if len(runtime_data) > 100:

        raise FunctionalExecutionError(
            "Too many runtime test data fields."
        )

    results = []

    case_results = []

    browser = None

    execution_dir = (
        SCREENSHOT_ROOT / execution_id
    )

    execution_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    total_steps = sum(
        len(case["steps"])
        for case in test_cases
    )

    try:

        async with async_playwright() as playwright:

            browser = await playwright.chromium.launch(
                headless=True,
            )

            for case in test_cases:

                case_statuses = []

                blocked = False

                case_folder = (
                    execution_dir
                    / safe_filename(
                        case["traceability_id"]
                    )
                )

                case_folder.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                context = await browser.new_context(

                    viewport={

                        "width": viewport["width"],

                        "height": viewport["height"],

                    }

                )

                page = await context.new_page()

                page.set_default_timeout(7000)

                try:

                    initial_url = urljoin(
                        base_url.rstrip("/") + "/",
                        screen_route.lstrip("/"),
                    )

                    await page.goto(
                        initial_url,
                        wait_until="domcontentloaded",
                        timeout=30000,
                    )

                    for step in case["steps"]:

                        started = datetime.now(
                            timezone.utc
                        )

                        step_plan = step.get("plan")

                        result = {

                            "test_case_id": case["id"],

                            "test_step_id": step["id"],

                            "plan_id": (
                                step_plan["id"]
                                if step_plan
                                else None
                            ),

                            "expected_result": (
                                step["expected_result"]
                            ),

                            "status": "needs_review",

                            "actual_result": None,

                            "action_results": [],

                            "error_message": None,

                            "screenshot_path": None,

                            "started_at": started,

                        }

                        if blocked:

                            result["status"] = "skipped"

                            result["actual_result"] = (
                                "Skipped because a previous step did not pass."
                            )

                        elif not step_plan:

                            result["status"] = "needs_review"

                            result["error_message"] = (
                                "No execution plan found for this step."
                            )

                            blocked = True

                        elif (
                            step_plan["status"] != "approved"
                            or not step_plan["approved"]
                        ):

                            result["status"] = "needs_review"

                            result["error_message"] = (
                                "Execution plan has not been approved."
                            )

                            blocked = True

                        else:

                            try:

                                action_messages = []

                                for action in step_plan["actions"]:

                                    message = await execute_action(

                                        page=page,

                                        action=action,

                                        base_url=base_url,

                                        screen_route=screen_route,

                                        runtime_data=runtime_data,

                                    )

                                    # Prevent app actions from navigating
                                    # outside the configured origin.
                                    if not same_origin(
                                        page.url,
                                        base_url,
                                    ):

                                        raise FunctionalExecutionError(
                                            "Application navigated outside "
                                            "the configured origin."
                                        )

                                    action_messages.append({

                                        "action": action["action"],

                                        "status": "passed",

                                        "message": message,

                                    })

                                result["status"] = "passed"

                                result["action_results"] = (
                                    action_messages
                                )

                                result["actual_result"] = (
                                    "All planned actions completed "
                                    "and assertions passed."
                                )

                            except NeedsInputError as exc:

                                result["status"] = "needs_input"

                                result["error_message"] = str(exc)

                                blocked = True

                            except ManualReviewError as exc:

                                result["status"] = "needs_review"

                                result["error_message"] = str(exc)

                                blocked = True

                            except Exception as exc:

                                result["status"] = "failed"

                                result["error_message"] = (
                                    f"{type(exc).__name__}: {str(exc)[:1000]}"
                                )

                                try:

                                    screenshot_path = (

                                        case_folder
                                        / f"step-{step['step_no']}.png"

                                    )

                                    await page.screenshot(

                                        path=str(screenshot_path),

                                        full_page=False,

                                    )

                                    relative_path = (
                                        screenshot_path.relative_to(
                                            PROJECT_ROOT
                                        )
                                    )

                                    result["screenshot_path"] = str(
                                        relative_path
                                    )

                                except Exception:

                                    pass

                                result["actual_result"] = (
                                    "Execution failed. "
                                    "See error details and screenshot."
                                )

                                blocked = True

                        completed = datetime.now(
                            timezone.utc
                        )

                        result["completed_at"] = completed

                        result["duration_ms"] = int(
                            (
                                completed - started
                            ).total_seconds() * 1000
                        )

                        case_statuses.append(
                            result["status"]
                        )

                        results.append(result)

                finally:

                    await context.close()

                if "failed" in case_statuses:

                    case_status = "failed"

                elif "needs_input" in case_statuses:

                    case_status = "needs_input"

                elif "needs_review" in case_statuses:

                    case_status = "needs_review"

                elif "skipped" in case_statuses:

                    case_status = "skipped"

                else:

                    case_status = "passed"

                case_results.append({

                    "test_case_id": case["id"],

                    "traceability_id": (
                        case["traceability_id"]
                    ),

                    "scenario": case["scenario"],

                    "status": case_status,

                    "total_steps": len(
                        case["steps"]
                    ),

                })

    finally:

        if browser:

            await browser.close()

    counts = {

        "total_steps": len(results),

        "passed_steps": sum(
            item["status"] == "passed"
            for item in results
        ),

        "failed_steps": sum(
            item["status"] == "failed"
            for item in results
        ),

        "needs_review_steps": sum(
            item["status"] in {
                "needs_review",
                "needs_input",
            }
            for item in results
        ),

        "skipped_steps": sum(
            item["status"] == "skipped"
            for item in results
        ),

        "total_test_cases": len(case_results),

        "passed_test_cases": sum(
            item["status"] == "passed"
            for item in case_results
        ),

        "failed_test_cases": sum(
            item["status"] == "failed"
            for item in case_results
        ),

        "needs_review_test_cases": sum(
            item["status"] in {
                "needs_review",
                "needs_input",
                "skipped",
            }
            for item in case_results
        ),

    }

    if counts["failed_test_cases"]:

        functional_status = "failed"

    elif counts["needs_review_test_cases"]:

        functional_status = "completed_with_review"

    else:

        functional_status = "passed"

    return {

        "functional_status": functional_status,

        "counts": counts,

        "test_case_results": case_results,

        "step_results": results,

    }