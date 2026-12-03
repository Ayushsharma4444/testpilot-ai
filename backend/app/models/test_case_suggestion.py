import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Text,
    Integer,
    DateTime,
    ForeignKey,
    JSON,
    Float,
    UniqueConstraint,
)

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TestCaseSuggestion(Base):

    __tablename__ = "test_case_suggestions"

    __table_args__ = (
        UniqueConstraint(
            "fingerprint",
            name="uq_test_suggestion_fingerprint",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    screen_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("screens.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_case_suites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    requirement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("requirements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dr_no: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    scenario: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    rationale: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    suggested_steps: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    priority: Mapped[str] = mapped_column(
        String(30),
        default="Medium",
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(30),
        default="Medium",
        nullable=False,
    )

    team: Mapped[str] = mapped_column(
        String(100),
        default="QA",
        nullable=False,
    )

    defaults_applied: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    source_pages: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # pending_review / approved / rejected
    status: Mapped[str] = mapped_column(
        String(30),
        default="pending_review",
        nullable=False,
    )

    approved_test_case_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )