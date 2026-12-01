from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BoundingBox(BaseModel):

    model_config = ConfigDict(extra="forbid")

    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class VisualFinding(BaseModel):

    model_config = ConfigDict(extra="forbid")

    finding_type: Literal[
        "visual_defect",
        "content_mismatch",
        "dynamic_content",
        "observation"
    ]

    category: Literal[
        "layout",
        "spacing",
        "typography",
        "color",
        "content",
        "missing_element",
        "extra_element",
        "chart",
        "responsive",
        "other"
    ]

    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
        "info"
    ]

    is_bug: bool

    title: str
    description: str
    expected: str
    actual: str
    recommendation: str

    confidence: float = Field(ge=0, le=1)

    # IMPORTANT:
    # Required field, but its value can be null.
    bounding_box: BoundingBox | None

    requires_human_review: bool


class VisualQAAnalysis(BaseModel):

    model_config = ConfigDict(extra="forbid")

    result: Literal[
        "match",
        "page_mismatch",
        "uncertain"
    ]

    figma_page_type: str
    actual_page_type: str

    confidence: float = Field(ge=0, le=1)

    # Required list. Can be an empty list.
    findings: list[VisualFinding]

    requires_human_review: bool

    summary: str