import uuid

from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Screen(Base):
    __tablename__ = "screens"

    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "figma_node_id",
            name="uq_project_figma_screen",
        ),
    )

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

    screen_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    figma_page_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    figma_node_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    app_route: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    figma_screenshot_path: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    viewport_width: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    viewport_height: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    screen_metadata: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    project = relationship(
        "Project",
        back_populates="screens",
    )

    documents = relationship(
        "ScreenDocument",
        back_populates="screen",
        cascade="all, delete-orphan",
    )

    requirements = relationship(
        "Requirement",
        back_populates="screen",
        cascade="all, delete-orphan",
    )

    test_case_suites = relationship(
        "TestCaseSuite",
        back_populates="screen",
        cascade="all, delete-orphan",
    )