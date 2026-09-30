from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.models.enums import ClothingCategory, ClothingColor, Occasion, Season


class ClothingItemQuery(BaseModel):
    q: str | None = None
    category: ClothingCategory | None = None
    color: ClothingColor | None = None
    season: Season | None = None
    occasion: Occasion | None = None
    formality_min: int | None = Field(default=None, ge=1, le=5)
    formality_max: int | None = Field(default=None, ge=1, le=5)
    sort_by: Literal["name", "created_at", "updated_at", "formality_level"] = "created_at"
    sort_order: Literal["asc", "desc"] = "desc"

    @field_validator("q")
    @classmethod
    def normalize_search(cls, value: str | None) -> str | None:
        return (value.strip() or None) if value is not None else None

    @model_validator(mode="after")
    def validate_formality_range(self) -> Self:
        if (self.formality_min is not None and self.formality_max is not None
                and self.formality_min > self.formality_max):
            raise ValueError("formality_min must be less than or equal to formality_max")
        return self


def _ensure_unique(values: list[object] | None) -> list[object] | None:
    if values is not None and len(values) != len(set(values)):
        raise ValueError("values must not contain duplicates")
    return values


def _strip_required(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("value must not be empty")
    return stripped


class ClothingItemBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    category: ClothingCategory
    subcategory: str | None = Field(default=None, max_length=100)
    primary_color: ClothingColor
    secondary_color: ClothingColor | None = None
    formality_level: int = Field(ge=1, le=5)
    notes: str | None = None
    seasons: list[Season] = Field(min_length=1)
    occasions: list[Occasion] = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return _strip_required(value)

    @field_validator("subcategory")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("seasons", "occasions")
    @classmethod
    def validate_unique_values(cls, values: list[object]) -> list[object]:
        return _ensure_unique(values) or []


class ClothingItemCreate(ClothingItemBase):
    """User-supplied metadata for creating a clothing item."""


class ClothingItemUpdate(BaseModel):
    """Partial update data; supplied season/occasion lists replace the full set."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: ClothingCategory | None = None
    subcategory: str | None = Field(default=None, max_length=100)
    primary_color: ClothingColor | None = None
    secondary_color: ClothingColor | None = None
    formality_level: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = None
    seasons: list[Season] | None = Field(
        default=None,
        min_length=1,
        description="When supplied, replaces the complete season set.",
    )
    occasions: list[Occasion] | None = Field(
        default=None,
        min_length=1,
        description="When supplied, replaces the complete occasion set.",
    )

    @field_validator(
        "name", "category", "primary_color", "formality_level", "seasons", "occasions",
        mode="before",
    )
    @classmethod
    def reject_explicit_null(cls, value: object) -> object:
        # Defaults for omitted fields are not validated; explicit null is invalid.
        if value is None:
            raise ValueError("This field cannot be null when supplied.")
        return value

    @field_validator("name")
    @classmethod
    def strip_optional_required_text(cls, value: str | None) -> str | None:
        return _strip_required(value) if value is not None else None

    @field_validator("subcategory")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("seasons", "occasions")
    @classmethod
    def validate_unique_values(
        cls,
        values: list[object] | None,
    ) -> list[object] | None:
        return _ensure_unique(values)


class ClothingItemRead(ClothingItemBase):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: int
    image_original_name: str
    image_mime_type: str
    image_size_bytes: int
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def image_url(self) -> str:
        return f"/api/v1/clothing-items/{self.id}/image"
