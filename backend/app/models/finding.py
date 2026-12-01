import uuid

from datetime import datetime
from typing import Any

from sqlalchemy import (
    String,
    Text,
    Boolean,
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


class Finding(Base):

    __tablename__ = "findings"

    __table_args__ = (
        Index(
            "ix_findings_test_run",
            "test_run_id",
        ),
        Index(
            "ix_findings_severity",
            "severity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    test_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=False,
    )

    frame_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    frame_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    category: Mapped[str] = mapped_column(
        String(50),
        default="other",
    )

    finding_type: Mapped[str] = mapped_column(
        String(50),
        default="observation",
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        default="info",
    )

    is_bug: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    classification_status: Mapped[str] = mapped_column(
        String(32),
        default="needs_review",
    )

    expected: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    actual: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    recommendation: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        default=0,
    )

    bounding_box: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    evidence: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
    )

    requires_human_review: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    test_run: Mapped["TestRun"] = relationship(
        back_populates="findings",
    )