import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    Uuid,
    JSON,
    func,
    Index,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.db.base import Base


class TestRun(Base):

    __tablename__ = "test_runs"

    __table_args__ = (
        Index(
            "ix_test_runs_project_created",
            "project_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        default="queued",
        nullable=False,
    )

    visual_verdict: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    functional_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    total_frames: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    compared_frames: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    pixel_difference: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    ssim: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    functional_total: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    functional_passed: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    functional_failed: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    functional_skipped: Mapped[int] = mapped_column(
        Integer,
        default=0,
    )

    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
    )

    summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    project: Mapped["Project"] = relationship(
        back_populates="test_runs",
    )

    findings: Mapped[list["Finding"]] = relationship(
        back_populates="test_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    screen_executions: Mapped[list["ScreenTestExecution"]] = relationship(
        "ScreenTestExecution",
        back_populates="test_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )