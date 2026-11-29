from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class BugType(StrEnum):
    VISUAL = "visual"
    FUNCTIONAL = "functional"
    CONTENT = "content"
    ACCESSIBILITY = "accessibility"
    UNKNOWN = "unknown"


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class BugFinding(BaseModel):

    model_config = ConfigDict(extra="forbid")

    bug_type: BugType

    element: str = Field(
        description="UI element where the bug was detected"
    )

    severity: Severity

    description: str

    expected: str

    actual: str

    page: str

    viewport: str

    x: int = Field(ge=0)

    y: int = Field(ge=0)

    width: int = Field(gt=0)

    height: int = Field(gt=0)

    confidence: float = Field(ge=0, le=1)

    recommendation: str