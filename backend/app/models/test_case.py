import uuid

from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Integer,
    DateTime,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TestCase(Base):
    __tablename__ = "test_cases"

    __table_args__ = (
        UniqueConstraint(
            "suite_id",
            "traceability_id",
            name="uq_suite_test_case",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_case_suites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    requirement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("requirements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    traceability_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    scenario: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    dr_no: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    priority: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    team: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    suite = relationship(
        "TestCaseSuite",
        back_populates="test_cases",
    )

    requirement = relationship(
        "Requirement",
        back_populates="test_cases",
    )

    steps = relationship(
        "TestStep",
        back_populates="test_case",
        cascade="all, delete-orphan",
        order_by="TestStep.step_no",
    )


class TestStep(Base):
    __tablename__ = "test_steps"

    __table_args__ = (
        UniqueConstraint(
            "test_case_id",
            "step_no",
            name="uq_test_case_step",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    step_no: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    test_step: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    expected_result: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    test_case = relationship(
        "TestCase",
        back_populates="steps",
    )