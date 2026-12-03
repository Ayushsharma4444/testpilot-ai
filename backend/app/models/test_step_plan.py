import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
)

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TestStepPlan(Base):

    __tablename__ = "test_step_plans"

    __table_args__ = (
        UniqueConstraint(
            "test_step_id",
            "version",
            name="uq_test_step_plan_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    test_step_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_steps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    # ready_for_review / needs_input / needs_review / generation_failed
    plan_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    plan_json: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    warnings: Mapped[list] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )

    prompt_version: Mapped[str] = mapped_column(
        String(30),
        default="1.0",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )