import uuid

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FindingCreate(BaseModel):

    frame_id: str | None = None

    frame_name: str | None = None

    title: str = Field(
        min_length=2,
        max_length=255,
    )

    description: str | None = None

    category: str = "other"

    finding_type: str = "observation"

    severity: str = "info"

    is_bug: bool = False

    classification_status: str = "needs_review"

    expected: str | None = None

    actual: str | None = None

    recommendation: str | None = None

    confidence: float = Field(
        default=0,
        ge=0,
        le=1,
    )

    bounding_box: dict[str, Any] | None = None

    evidence: dict[str, Any] = Field(default_factory=dict)

    requires_human_review: bool = False


class FindingRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: uuid.UUID

    test_run_id: uuid.UUID

    frame_id: str | None

    frame_name: str | None

    title: str

    description: str | None

    category: str

    finding_type: str

    severity: str

    is_bug: bool

    classification_status: str

    expected: str | None

    actual: str | None

    recommendation: str | None

    confidence: float

    bounding_box: dict[str, Any] | None

    evidence: dict[str, Any]

    requires_human_review: bool

    created_at: datetime