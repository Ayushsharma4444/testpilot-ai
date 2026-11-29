from pydantic import BaseModel, ConfigDict
from typing import Optional, Literal


class BoundingBox(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: float
    y: float
    width: float
    height: float


class VisualFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    description: str
    severity: Literal["critical", "high", "medium", "low"]
    category: str

    # Required field, but value can be null.
    bounding_box: Optional[BoundingBox]


class VisualQAAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result: Literal["match", "page_mismatch", "uncertain"]

    figma_page_type: str
    actual_page_type: str

    confidence: float

    findings: list[VisualFinding]

    requires_human_review: bool
    summary: str