from pydantic import BaseModel, Field, field_validator


class ScreenConfigurationUpdate(BaseModel):

    screen_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )

    app_route: str | None = None

    is_enabled: bool | None = None

    viewport_width: int | None = Field(
        default=None,
        gt=0,
        le=7680,
    )

    viewport_height: int | None = Field(
        default=None,
        gt=0,
        le=4320,
    )

    @field_validator("app_route")
    @classmethod
    def validate_app_route(cls, value):

        if value is None:
            return None

        value = value.strip()

        if not value:
            return None

        if not value.startswith("/"):
            raise ValueError(
                "Application route must start with /"
            )

        if value.startswith("//"):
            raise ValueError(
                "External URLs are not allowed as screen routes."
            )

        if "://" in value:
            raise ValueError(
                "Provide a relative application route, not a full URL."
            )

        return value