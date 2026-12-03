from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    model_validator,
)


class SuggestedStep(BaseModel):

    step_no: int = Field(
        ge=1,
    )

    test_step: str = Field(
        min_length=3,
    )

    expected_result: str = Field(
        min_length=3,
    )


class GeneratedTestSuggestion(BaseModel):

    dr_no: str

    scenario: str = Field(
        min_length=3,
    )

    rationale: str = Field(
        min_length=5,
    )

    steps: list[SuggestedStep] = Field(
        min_length=1,
        max_length=12,
    )

    confidence: float = Field(
        ge=0,
        le=1,
    )


class TestSuggestionBatch(BaseModel):

    suggestions: list[GeneratedTestSuggestion]


LocatorStrategy = Literal[
    "role",
    "label",
    "placeholder",
    "text",
    "test_id",
]


class LocatorSpec(BaseModel):

    strategy: LocatorStrategy

    value: str = Field(
        min_length=1,
        max_length=300,
    )

    exact: bool = True

    role: str | None = None


ActionType = Literal[
    "navigate",
    "click",
    "fill",
    "select_option",
    "check",
    "uncheck",
    "press",
    "assert_visible",
    "assert_hidden",
    "assert_text",
    "assert_url",
    "assert_value",
    "assert_checked",
    "wait_for",
    "manual_review",
]


class PlannedAction(BaseModel):

    action: ActionType

    locator: LocatorSpec | None = None

    value: str | None = None

    data_key: str | None = None

    expected: str | None = None

    route: str | None = None

    key: str | None = None

    timeout_ms: int = Field(
        default=5000,
        ge=100,
        le=30000,
    )

    note: str | None = None

    @model_validator(mode="after")
    def validate_action(self):

        locator_required = {
            "click",
            "fill",
            "select_option",
            "check",
            "uncheck",
            "press",
            "assert_visible",
            "assert_hidden",
            "assert_text",
            "assert_value",
            "assert_checked",
        }

        if self.action in locator_required:

            if not self.locator:

                raise ValueError(
                    f"{self.action} requires a locator."
                )

        if self.action in {"fill", "select_option"}:

            if not self.value and not self.data_key:

                raise ValueError(
                    "Input actions require value or data_key."
                )

        if self.action == "navigate":

            if not self.route:

                raise ValueError(
                    "Navigate requires a route."
                )

            if (
                not self.route.startswith("/")
                or self.route.startswith("//")
                or "://" in self.route
            ):

                raise ValueError(
                    "Only relative application routes are allowed."
                )

        if self.action == "press" and not self.key:

            raise ValueError(
                "Press action requires a keyboard key."
            )

        return self


class PlannedTestStep(BaseModel):

    step_no: int = Field(
        ge=1,
    )

    actions: list[PlannedAction] = Field(
        min_length=1,
        max_length=8,
    )

    confidence: float = Field(
        ge=0,
        le=1,
    )

    needs_review: bool = False

    needs_input: list[str] = Field(
        default_factory=list,
    )

    warnings: list[str] = Field(
        default_factory=list,
    )


class TestCaseExecutionPlan(BaseModel):

    steps: list[PlannedTestStep]


class BatchedTestCaseExecutionPlan(BaseModel):

    traceability_id: str = Field(
        min_length=1,
        max_length=255,
    )

    steps: list[PlannedTestStep]


class TestCaseExecutionPlanBatch(BaseModel):

    plans: list[BatchedTestCaseExecutionPlan]