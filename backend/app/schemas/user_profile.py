from datetime import datetime, timezone
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ClothingColor, Occasion


class UserProfileWrite(BaseModel):
    """Complete replacement: omitted fields reset to empty lists or null."""

    model_config = ConfigDict(extra="forbid")

    preferred_colors: list[ClothingColor] = Field(default_factory=list)
    disliked_colors: list[ClothingColor] = Field(default_factory=list)
    common_occasions: list[Occasion] = Field(default_factory=list)
    hair_color: str | None = Field(default=None, max_length=100)
    eye_color: str | None = Field(default=None, max_length=100)
    style_preferences: str | None = None
    design_preferences: str | None = None

    @field_validator(
        "hair_color", "eye_color", "style_preferences", "design_preferences",
        mode="before",
    )
    @classmethod
    def normalize_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("preferred_colors", "disliked_colors", "common_occasions")
    @classmethod
    def unique_values(cls, values: list) -> list:
        if len(values) != len(set(values)):
            raise ValueError("values must not contain duplicates")
        return sorted(values)

    @model_validator(mode="after")
    def disjoint_colors(self) -> Self:
        overlap = set(self.preferred_colors) & set(self.disliked_colors)
        if overlap:
            raise ValueError(
                "Colors cannot be both preferred and disliked: "
                + ", ".join(sorted(overlap))
            )
        return self


class UserProfileRead(UserProfileWrite):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        # SQLite reloads timezone-aware columns as naive UTC datetimes.
        return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None
                else value.astimezone(timezone.utc))
