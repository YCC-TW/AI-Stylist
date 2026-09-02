from datetime import datetime
from pathlib import PurePosixPath, PureWindowsPath

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ClothingCategory, ClothingColor, Occasion, Season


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
    image_path: str = Field(min_length=1, max_length=500)
    image_original_name: str = Field(min_length=1, max_length=255)
    image_mime_type: str = Field(min_length=1, max_length=100)
    image_size_bytes: int = Field(gt=0)
    notes: str | None = None
    seasons: list[Season] = Field(min_length=1)
    occasions: list[Occasion] = Field(min_length=1)

    @field_validator("name", "image_original_name", "image_mime_type")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        return _strip_required(value)

    @field_validator("subcategory")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("image_path")
    @classmethod
    def validate_relative_image_path(cls, value: str) -> str:
        stripped = _strip_required(value)
        normalized = stripped.replace("\\", "/")
        posix_path = PurePosixPath(normalized)
        if (
            posix_path.is_absolute()
            or PureWindowsPath(stripped).is_absolute()
            or ".." in posix_path.parts
        ):
            raise ValueError("image_path must be a safe relative path")
        return normalized

    @field_validator("seasons", "occasions")
    @classmethod
    def validate_unique_values(cls, values: list[object]) -> list[object]:
        return _ensure_unique(values) or []


class ClothingItemCreate(ClothingItemBase):
    """Validated data needed to create a clothing item in a future service."""


class ClothingItemUpdate(BaseModel):
    """Partial update data; supplied season/occasion lists replace the full set."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: ClothingCategory | None = None
    subcategory: str | None = Field(default=None, max_length=100)
    primary_color: ClothingColor | None = None
    secondary_color: ClothingColor | None = None
    formality_level: int | None = Field(default=None, ge=1, le=5)
    image_path: str | None = Field(default=None, min_length=1, max_length=500)
    image_original_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )
    image_mime_type: str | None = Field(default=None, min_length=1, max_length=100)
    image_size_bytes: int | None = Field(default=None, gt=0)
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

    @field_validator("name", "image_original_name", "image_mime_type")
    @classmethod
    def strip_optional_required_text(cls, value: str | None) -> str | None:
        return _strip_required(value) if value is not None else None

    @field_validator("subcategory")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("image_path")
    @classmethod
    def validate_relative_image_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = _strip_required(value)
        normalized = stripped.replace("\\", "/")
        posix_path = PurePosixPath(normalized)
        if (
            posix_path.is_absolute()
            or PureWindowsPath(stripped).is_absolute()
            or ".." in posix_path.parts
        ):
            raise ValueError("image_path must be a safe relative path")
        return normalized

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
    created_at: datetime
    updated_at: datetime

