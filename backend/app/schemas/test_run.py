import uuid

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TestRunCreate(BaseModel):

    status: Literal[
        "queued",
        "running",
        "completed",
        "failed",
    ] = "queued"

    visual_verdict: Literal[
        "match",
        "page_mismatch",
        "uncertain",
    ] | None = None

    functional_status: Literal[
        "passed",
        "failed",
        "warning",
    ] | None = None

    total_frames: int = Field(default=0, ge=0)

    compared_frames: int = Field(default=0, ge=0)

    pixel_difference: float | None = Field(
        default=None,
        ge=0,
        le=100,
    )

    ssim: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    functional_total: int = Field(default=0, ge=0)

    functional_passed: int = Field(default=0, ge=0)

    functional_failed: int = Field(default=0, ge=0)

    functional_skipped: int = Field(default=0, ge=0)

    metrics: dict[str, Any] = Field(default_factory=dict)

    summary: str | None = None

    started_at: datetime | None = None

    completed_at: datetime | None = None


class TestRunRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: uuid.UUID

    project_id: uuid.UUID

    status: str

    visual_verdict: str | None

    functional_status: str | None

    total_frames: int

    compared_frames: int

    pixel_difference: float | None

    ssim: float | None

    functional_total: int

    functional_passed: int

    functional_failed: int

    functional_skipped: int

    metrics: dict[str, Any]

    summary: str | None

    created_at: datetime

    started_at: datetime | None

    completed_at: datetime | None