import asyncio
import json
import os
import re

from copilot import CopilotClient

from pydantic import ValidationError

from app.schemas.test_design import (
    TestSuggestionBatch,
    TestCaseExecutionPlan,
    TestCaseExecutionPlanBatch,
)


PROMPT_VERSION = "1.0"


class TestDesignError(Exception):
    pass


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

    if start < 0:

        raise TestDesignError(
            "AI response does not contain JSON."
        )

    try:

        result, _ = json.JSONDecoder().raw_decode(
            content[start:]
        )

        return result

    except json.JSONDecodeError as exc:

        raise TestDesignError(
            "AI returned invalid JSON."
        ) from exc


async def copilot_json_request(
    prompt: str,
) -> dict:

    client = CopilotClient(
        mode="coding-agent"
    )

    timeout = int(
        os.getenv(
            "COPILOT_ANALYSIS_TIMEOUT_SECONDS",
            "240",
        )
    )

    model = os.getenv(
        "COPILOT_MODEL",
        "auto",
    )

    session = None

    await client.start()

    try:

        session = await client.create_session(
            model=model,
        )

        response = await asyncio.wait_for(
            session.send_and_wait(prompt),
            timeout=timeout,
        )

        if response is None:

            raise TestDesignError(
                "Copilot returned an empty response."
            )

        content = response.data.content

        if not content:

            raise TestDesignError(
                "Copilot response content is empty."
            )

        return extract_json(content)

    finally:

        if session:

            await session.disconnect()

        await client.stop()


async def generate_test_suggestions(
    missing_requirements: list[dict],
    existing_test_cases: list[dict],
) -> TestSuggestionBatch:

    prompt = f"""
You are the TestPilot AI Test Design Agent.

Generate additional functional test scenarios for uncovered
software requirements.

REQUIREMENTS:

{json.dumps(missing_requirements, indent=2)}

EXISTING TEST CASES:

{json.dumps(existing_test_cases, indent=2)}

RULES:

1. Generate test cases only for the supplied requirements.

2. Do not change or invent DR IDs.

3. Generate positive, negative and boundary cases only
   when supported by the requirement.

4. Do not invent business rules, credentials, API endpoints,
   account limits or numerical thresholds.

5. Do not duplicate existing test cases.

6. Each test case must map to exactly one supplied DR ID.

7. Every step must have a clear expected result.

8. Steps must be written as concise natural language.

9. Do not return Playwright code.

10. Maximum two additional scenarios per requirement.

11. If requirement is ambiguous, state the ambiguity
    in rationale and avoid inventing behaviour.

Return JSON only:

{{
    "suggestions": [
        {{
            "dr_no": "DR003",
            "scenario": "Account Lockout After Failed Attempts",
            "rationale": "The requirement is not covered by the current suite.",
            "steps": [
                {{
                    "step_no": 1,
                    "test_step": "Open login page",
                    "expected_result": "Login page is displayed"
                }}
            ],
            "confidence": 0.95
        }}
    ]
}}
"""

    try:

        result = await copilot_json_request(
            prompt
        )

        return TestSuggestionBatch.model_validate(
            result
        )

    except ValidationError as exc:

        raise TestDesignError(
            f"Test suggestion validation failed: {exc}"
        ) from exc


async def generate_execution_plan(
    screen_route: str,
    test_case: dict,
    requirement: dict | None,
) -> TestCaseExecutionPlan:

    prompt = f"""
You are TestPilot AI's deterministic Playwright planning agent.

Convert the supplied natural-language test steps into
a structured, allowlisted Playwright action plan.

SCREEN ROUTE:
{screen_route}

TEST CASE:
{json.dumps(test_case, indent=2)}

RELATED REQUIREMENT:
{json.dumps(requirement, indent=2)}

ALLOWED ACTIONS ONLY:

navigate
click
fill
select_option
check
uncheck
press
assert_visible
assert_hidden
assert_text
assert_url
assert_value
assert_checked
wait_for
manual_review

ALLOWED LOCATOR STRATEGIES ONLY:

role
label
placeholder
text
test_id

RULES:

1. Never generate Python or JavaScript code.
2. Never use eval, shell commands or arbitrary scripts.
3. Never invent CSS selectors, XPath or element IDs.
4. Prefer accessible role, label and placeholder locators.
5. If an element cannot be identified reliably,
   use manual_review.
6. Never invent usernames, passwords, OTPs or credentials.
7. For missing input values, use data_key.
8. Explicit quoted test data may be used as value.
9. Use the supplied screen route for explicit navigation
   to this screen.
10. Do not navigate to external domains.
11. Convert expected_result into appropriate assertions.
12. One test step may require multiple actions.
13. Preserve original step order.
14. If behaviour is ambiguous, mark needs_review=true.
15. Do not claim an action is executable when its locator
    cannot be established.

INPUT VALUE EXAMPLE:

For:
"Enter valid email"

Use:
{{
    "action": "fill",
    "locator": {{
        "strategy": "label",
        "value": "Email"
    }},
    "data_key": "valid_email"
}}

For:
"Enter test@example.com"

Use:
{{
    "action": "fill",
    "locator": {{
        "strategy": "label",
        "value": "Email"
    }},
    "value": "test@example.com"
}}

Return JSON only:

{{
    "steps": [
        {{
            "step_no": 1,
            "actions": [
                {{
                    "action": "navigate",
                    "route": "/login"
                }}
            ],
            "confidence": 0.95,
            "needs_review": false,
            "needs_input": [],
            "warnings": []
        }}
    ]
}}
"""

    try:

        result = await copilot_json_request(
            prompt
        )

        plan = TestCaseExecutionPlan.model_validate(
            result
        )

        expected_step_numbers = {
            step["step_no"]
            for step in test_case["steps"]
        }

        received_step_numbers = {
            step.step_no
            for step in plan.steps
        }

        if expected_step_numbers != received_step_numbers:

            raise TestDesignError(
                "Generated plan does not match the original test steps."
            )

        # Validate the navigation route again at the
        # application boundary.
        for planned_step in plan.steps:

            for action in planned_step.actions:

                if action.action == "navigate":

                    if action.route != screen_route:

                        raise TestDesignError(
                            "Unexpected navigation route in generated plan."
                        )

        return plan

    except ValidationError as exc:

        raise TestDesignError(
            f"Execution plan validation failed: {exc}"
        ) from exc


async def generate_batch_execution_plan(
    screen_route: str,
    test_cases: list[dict],
    requirement: dict | None,
) -> TestCaseExecutionPlanBatch:

    prompt = f"""
You are TestPilot AI's deterministic Playwright planning agent.

Convert the supplied natural-language test steps into
a structured, allowlisted Playwright action plan.

SCREEN ROUTE:
{screen_route}

TEST CASES:
{json.dumps(test_cases, indent=2)}

RELATED REQUIREMENT:
{json.dumps(requirement, indent=2)}

ALLOWED ACTIONS ONLY:

navigate
click
fill
select_option
check
uncheck
press
assert_visible
assert_hidden
assert_text
assert_url
assert_value
assert_checked
wait_for
manual_review

ALLOWED LOCATOR STRATEGIES ONLY:

role
label
placeholder
text
test_id

RULES:

1. Never generate Python or JavaScript code.
2. Never use eval, shell commands or arbitrary scripts.
3. Never invent CSS selectors, XPath or element IDs.
4. Prefer accessible role, label and placeholder locators.
5. If an element cannot be identified reliably,
   use manual_review.
6. Never invent usernames, passwords, OTPs or credentials.
7. For missing input values, use data_key.
8. Explicit quoted test data may be used as value.
9. Use the supplied screen route for explicit navigation
   to this screen.
10. Do not navigate to external domains.
11. Convert expected_result into appropriate assertions.
12. One test step may require multiple actions.
13. Preserve original step order.
14. If behaviour is ambiguous, mark needs_review=true.
15. Do not claim an action is executable when its locator
    cannot be established.

INPUT VALUE EXAMPLE:

For:
"Enter valid email"

Use:
{{
    "action": "fill",
    "locator": {{
        "strategy": "label",
        "value": "Email"
    }},
    "data_key": "valid_email"
}}

For:
"Enter test@example.com"

Use:
{{
    "action": "fill",
    "locator": {{
        "strategy": "label",
        "value": "Email"
    }},
    "value": "test@example.com"
}}

Return JSON only:

{{
  "plans": [
    {{
      "traceability_id": "MOS-MAI-001",
      "steps": [
        {{
          "step_no": 1,
          "actions": [
            {{
              "action": "navigate",
              "route": "/"
            }}
          ],
          "confidence": 0.95,
          "needs_review": false,
          "needs_input": [],
          "warnings": []
        }}
      ]
    }}
  ]
}}
"""

    try:

        result = await copilot_json_request(prompt)

        batch_plan = TestCaseExecutionPlanBatch.model_validate(result)

        plans_by_traceability = {
            plan.traceability_id: plan
            for plan in batch_plan.plans
        }

        expected_traceability_ids = {
            test_case["traceability_id"]
            for test_case in test_cases
        }

        if set(plans_by_traceability) != expected_traceability_ids:
            raise TestDesignError(
                "Generated plans do not match the supplied test cases."
            )

        for test_case in test_cases:

            plan = plans_by_traceability[test_case["traceability_id"]]

            expected_step_numbers = {
                step["step_no"]
                for step in test_case["steps"]
            }

            received_step_numbers = {
                step.step_no
                for step in plan.steps
            }

            if expected_step_numbers != received_step_numbers:
                raise TestDesignError(
                    "Generated plan does not match the original test steps."
                )

            # Validate the navigation route again at the
            # application boundary.
            for planned_step in plan.steps:

                for action in planned_step.actions:

                    if action.action == "navigate":

                        if action.route != screen_route:

                            raise TestDesignError(
                                "Unexpected navigation route in generated plan."
                            )

        return batch_plan

    except ValidationError as exc:

        raise TestDesignError(
            f"Execution plan validation failed: {exc}"
        ) from exc