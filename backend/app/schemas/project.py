import uuid

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=160,
    )

    description: str | None = None

    website_url: str | None = None

    figma_file_url: str | None = None


class ProjectUpdate(BaseModel):

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )

    description: str | None = None

    website_url: str | None = None

    figma_file_url: str | None = None

    is_active: bool | None = None


class ProjectRead(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: uuid.UUID

    name: str

    description: str | None

    website_url: str | None

    figma_file_url: str | None

    is_active: bool

    created_at: datetime