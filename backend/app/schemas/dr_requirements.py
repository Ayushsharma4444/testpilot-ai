from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


RequirementType = Literal[
    "functional",
    "business_rule",
    "validation",
    "navigation",
    "ui_behavior",
    "data_handling",
    "security",
    "accessibility",
    "performance",
    "other",
]


class ExtractedRequirement(BaseModel):

    model_config = ConfigDict(
        extra="ignore",
    )

    dr_no: str | None = None

    title: str = Field(
        min_length=1,
        max_length=500,
    )

    requirement_text: str = Field(
        min_length=5,
    )

    requirement_type: RequirementType = "other"

    acceptance_criteria: list[str] = Field(
        default_factory=list,
    )

    preconditions: list[str] = Field(
        default_factory=list,
    )

    positive_scenarios: list[str] = Field(
        default_factory=list,
    )

    negative_scenarios: list[str] = Field(
        default_factory=list,
    )

    test_implications: list[str] = Field(
        default_factory=list,
    )

    ambiguities: list[str] = Field(
        default_factory=list,
    )

    source_pages: list[int] = Field(
        default_factory=list,
    )

    source_excerpt: str = ""

    confidence: float = Field(
        default=0.0,
        ge=0,
        le=1,
    )


class DRUnderstandingResult(BaseModel):

    model_config = ConfigDict(
        extra="ignore",
    )

    document_summary: str

    requirements: list[ExtractedRequirement]

    document_level_ambiguities: list[str] = Field(
        default_factory=list,
    )