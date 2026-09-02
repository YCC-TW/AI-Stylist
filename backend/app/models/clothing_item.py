from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import ClothingCategory, ClothingColor, Occasion, Season


def _enum_values(enum_type: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_type]


def _allowed_values(enum_type: type[StrEnum]) -> str:
    return ", ".join(f"'{member.value}'" for member in enum_type)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ClothingItem(Base):
    __tablename__ = "clothing_items"
    __table_args__ = (
        CheckConstraint(
            "formality_level BETWEEN 1 AND 5",
            name="ck_clothing_items_formality_level",
        ),
        CheckConstraint(
            "image_size_bytes > 0",
            name="ck_clothing_items_image_size_bytes_positive",
        ),
        CheckConstraint(
            f"category IN ({_allowed_values(ClothingCategory)})",
            name="ck_clothing_items_category",
        ),
        CheckConstraint(
            f"primary_color IN ({_allowed_values(ClothingColor)})",
            name="ck_clothing_items_primary_color",
        ),
        CheckConstraint(
            "secondary_color IS NULL OR "
            f"secondary_color IN ({_allowed_values(ClothingColor)})",
            name="ck_clothing_items_secondary_color",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[ClothingCategory] = mapped_column(
        Enum(
            ClothingCategory,
            name="clothing_category",
            native_enum=False,
            create_constraint=False,
            validate_strings=True,
            values_callable=_enum_values,
            length=20,
        ),
        nullable=False,
        index=True,
    )
    subcategory: Mapped[str | None] = mapped_column(String(100))
    primary_color: Mapped[ClothingColor] = mapped_column(
        Enum(
            ClothingColor,
            name="clothing_primary_color",
            native_enum=False,
            create_constraint=False,
            validate_strings=True,
            values_callable=_enum_values,
            length=20,
        ),
        nullable=False,
        index=True,
    )
    secondary_color: Mapped[ClothingColor | None] = mapped_column(
        Enum(
            ClothingColor,
            name="clothing_secondary_color",
            native_enum=False,
            create_constraint=False,
            validate_strings=True,
            values_callable=_enum_values,
            length=20,
        )
    )
    formality_level: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        index=True,
    )
    image_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        unique=True,
    )
    image_original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    image_mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    image_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    season_associations: Mapped[list[ClothingItemSeason]] = relationship(
        back_populates="clothing_item",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    occasion_associations: Mapped[list[ClothingItemOccasion]] = relationship(
        back_populates="clothing_item",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def seasons(self) -> list[Season]:
        return [association.season for association in self.season_associations]

    @property
    def occasions(self) -> list[Occasion]:
        return [association.occasion for association in self.occasion_associations]


class ClothingItemSeason(Base):
    __tablename__ = "clothing_item_seasons"
    __table_args__ = (
        CheckConstraint(
            f"season IN ({_allowed_values(Season)})",
            name="ck_clothing_item_seasons_season",
        ),
    )

    clothing_item_id: Mapped[int] = mapped_column(
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    season: Mapped[Season] = mapped_column(
        Enum(
            Season,
            name="clothing_season",
            native_enum=False,
            create_constraint=False,
            validate_strings=True,
            values_callable=_enum_values,
            length=10,
        ),
        primary_key=True,
    )
    clothing_item: Mapped[ClothingItem] = relationship(
        back_populates="season_associations"
    )


class ClothingItemOccasion(Base):
    __tablename__ = "clothing_item_occasions"
    __table_args__ = (
        CheckConstraint(
            f"occasion IN ({_allowed_values(Occasion)})",
            name="ck_clothing_item_occasions_occasion",
        ),
    )

    clothing_item_id: Mapped[int] = mapped_column(
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    occasion: Mapped[Occasion] = mapped_column(
        Enum(
            Occasion,
            name="clothing_occasion",
            native_enum=False,
            create_constraint=False,
            validate_strings=True,
            values_callable=_enum_values,
            length=30,
        ),
        primary_key=True,
    )
    clothing_item: Mapped[ClothingItem] = relationship(
        back_populates="occasion_associations"
    )
