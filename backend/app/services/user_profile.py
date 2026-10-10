from sqlalchemy.orm import Session, selectinload

from app.models.clothing_item import utc_now
from app.models.user_profile import (
    UserProfile, UserProfileCommonOccasion,
    UserProfileDislikedColor, UserProfilePreferredColor,
)
from app.schemas.user_profile import UserProfileWrite

PROFILE_ID = 1


def get_profile(db: Session) -> UserProfile | None:
    return db.get(UserProfile, PROFILE_ID, options=(
        selectinload(UserProfile.preferred_color_associations),
        selectinload(UserProfile.disliked_color_associations),
        selectinload(UserProfile.common_occasion_associations),
    ))


def save_profile(db: Session, values: UserProfileWrite) -> UserProfile:
    try:
        profile = get_profile(db)
        changed = profile is None
        if profile is None:
            profile = UserProfile(id=PROFILE_ID, created_at=utc_now())
            db.add(profile)

        for field in ("hair_color", "eye_color", "style_preferences", "design_preferences"):
            value = getattr(values, field)
            if getattr(profile, field) != value:
                setattr(profile, field, value)
                changed = True

        for field, relation, model, key in (
            ("preferred_colors", "preferred_color_associations", UserProfilePreferredColor, "color"),
            ("disliked_colors", "disliked_color_associations", UserProfileDislikedColor, "color"),
            ("common_occasions", "common_occasion_associations", UserProfileCommonOccasion, "occasion"),
        ):
            current = {getattr(row, key): row for row in getattr(profile, relation)}
            requested = getattr(values, field)
            if set(current) != set(requested):
                # Retain shared rows to avoid delete/insert primary-key collisions.
                setattr(profile, relation, [
                    current[value] if value in current else model(**{key: value})
                    for value in requested
                ])
                changed = True

        if changed:
            profile.updated_at = utc_now()
            db.commit()
    except Exception:
        db.rollback()
        raise
    if changed:
        db.refresh(profile)
    return profile
