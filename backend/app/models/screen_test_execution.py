import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    JSON,
    Text,
)

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ScreenTestExecution(Base):

    __tablename__ = "screen_test_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    screen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("screens.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    suite_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_case_suites.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="running",
        nullable=False,
    )

    functional_status: Mapped[str] = mapped_column(
        String(30),
        default="running",
        nullable=False,
    )

    visual_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
    )

    browser: Mapped[str] = mapped_column(
        String(30),
        default="chromium",
        nullable=False,
    )

    viewport: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    total_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    passed_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    failed_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    needs_review_test_cases: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    total_steps: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    passed_steps: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    failed_steps: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    needs_review_steps: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    skipped_steps: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    summary: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    figma_screenshot_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    actual_screenshot_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    diff_image_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    comparison_image_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    visual_verdict: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    visual_metrics: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    visual_findings: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    visual_observations: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    visual_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    functional_summary: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )
    test_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    test_run: Mapped["TestRun | None"] = relationship(
        "TestRun",
        back_populates="screen_executions",
    )