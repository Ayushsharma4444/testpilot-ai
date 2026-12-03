import uuid

from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    JSON,
    Float,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from sqlalchemy import Boolean

class Requirement(Base):
    __tablename__ = "requirements"

    __table_args__ = (
        UniqueConstraint(
            "screen_id",
            "dr_no",
            name="uq_screen_requirement",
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

    source_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("screen_documents.id", ondelete="CASCADE"),
        nullable=False,
    )

    dr_no: Mapped[str] = mapped_column(
        String(100),
        nullable=True,
    )

    title: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    requirement_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    acceptance_criteria: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source_pages: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    source_excerpt: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    extraction_confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    screen = relationship(
        "Screen",
        back_populates="requirements",
    )

    source_document = relationship(
        "ScreenDocument",
        back_populates="requirements",
    )

    test_cases = relationship(
        "TestCase",
        back_populates="requirement",
    )
    requirement_type: Mapped[str] = mapped_column(
        String(50),
        default="other",
        nullable=False,
    )

    preconditions: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    positive_scenarios: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    negative_scenarios: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    test_implications: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    ambiguities: Mapped[list | None] = mapped_column(
        JSON,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )