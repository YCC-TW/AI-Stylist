from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.clothing_item import utc_now
from app.models.enums import ClothingColor, Occasion


def _values(enum_type: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_type]


def _allowed(enum_type: type[StrEnum]) -> str:
    return ", ".join(f"'{value}'" for value in _values(enum_type))


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (CheckConstraint("id = 1", name="ck_user_profiles_singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    hair_color: Mapped[str | None] = mapped_column(String(100))
    eye_color: Mapped[str | None] = mapped_column(String(100))
    style_preferences: Mapped[str | None] = mapped_column(Text)
    design_preferences: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now,
        server_default=func.now(),
    )
    preferred_color_associations: Mapped[list[UserProfilePreferredColor]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True,
        order_by="UserProfilePreferredColor.color",
    )
    disliked_color_associations: Mapped[list[UserProfileDislikedColor]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True,
        order_by="UserProfileDislikedColor.color",
    )
    common_occasion_associations: Mapped[list[UserProfileCommonOccasion]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True,
        order_by="UserProfileCommonOccasion.occasion",
    )

    @property
    def preferred_colors(self) -> list[ClothingColor]:
        return [row.color for row in self.preferred_color_associations]

    @property
    def disliked_colors(self) -> list[ClothingColor]:
        return [row.color for row in self.disliked_color_associations]

    @property
    def common_occasions(self) -> list[Occasion]:
        return [row.occasion for row in self.common_occasion_associations]


class UserProfilePreferredColor(Base):
    __tablename__ = "user_profile_preferred_colors"
    __table_args__ = (CheckConstraint(
        f"color IN ({_allowed(ClothingColor)})",
        name="ck_user_profile_preferred_colors_color",
    ),)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True,
    )
    color: Mapped[ClothingColor] = mapped_column(
        Enum(ClothingColor, native_enum=False, create_constraint=False,
             validate_strings=True, values_callable=_values, length=20),
        primary_key=True,
    )


class UserProfileDislikedColor(Base):
    __tablename__ = "user_profile_disliked_colors"
    __table_args__ = (CheckConstraint(
        f"color IN ({_allowed(ClothingColor)})",
        name="ck_user_profile_disliked_colors_color",
    ),)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True,
    )
    color: Mapped[ClothingColor] = mapped_column(
        Enum(ClothingColor, native_enum=False, create_constraint=False,
             validate_strings=True, values_callable=_values, length=20),
        primary_key=True,
    )


class UserProfileCommonOccasion(Base):
    __tablename__ = "user_profile_common_occasions"
    __table_args__ = (CheckConstraint(
        f"occasion IN ({_allowed(Occasion)})",
        name="ck_user_profile_common_occasions_occasion",
    ),)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("user_profiles.id", ondelete="CASCADE"), primary_key=True,
    )
    occasion: Mapped[Occasion] = mapped_column(
        Enum(Occasion, native_enum=False, create_constraint=False,
             validate_strings=True, values_callable=_values, length=30),
        primary_key=True,
    )
