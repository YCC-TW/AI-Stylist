from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.clothing_item import (
    ClothingItem,
    ClothingItemOccasion,
    ClothingItemSeason,
)
from app.models.enums import ClothingCategory, ClothingColor, Occasion, Season


def build_item() -> ClothingItem:
    return ClothingItem(
        name="Navy blazer",
        category=ClothingCategory.OUTERWEAR,
        subcategory="blazer",
        primary_color=ClothingColor.NAVY,
        secondary_color=ClothingColor.GRAY,
        formality_level=4,
        image_path="uploads/navy-blazer.webp",
        image_original_name="navy-blazer.webp",
        image_mime_type="image/webp",
        image_size_bytes=2048,
        notes="Suitable for interviews and work.",
        season_associations=[
            ClothingItemSeason(season=Season.SPRING),
            ClothingItemSeason(season=Season.FALL),
            ClothingItemSeason(season=Season.WINTER),
        ],
        occasion_associations=[
            ClothingItemOccasion(occasion=Occasion.WORK),
            ClothingItemOccasion(occasion=Occasion.INTERVIEW),
        ],
    )


def test_database_creates_item_with_associations(db_session: Session) -> None:
    item = build_item()
    db_session.add(item)
    db_session.commit()
    db_session.refresh(item)

    assert item.id is not None
    assert set(item.seasons) == {Season.SPRING, Season.FALL, Season.WINTER}
    assert set(item.occasions) == {Occasion.WORK, Occasion.INTERVIEW}
    assert item.created_at is not None
    assert item.updated_at is not None


def test_updated_at_changes_when_item_changes(db_session: Session) -> None:
    item = build_item()
    db_session.add(item)
    db_session.commit()
    previous_updated_at = item.updated_at

    item.notes = "Updated notes."
    db_session.commit()

    assert item.updated_at > previous_updated_at


def test_database_cascades_associations_when_item_is_deleted(
    db_session: Session,
) -> None:
    item = build_item()
    db_session.add(item)
    db_session.commit()
    item_id = item.id

    db_session.execute(delete(ClothingItem).where(ClothingItem.id == item_id))
    db_session.commit()

    season_count = db_session.scalar(
        select(func.count())
        .select_from(ClothingItemSeason)
        .where(ClothingItemSeason.clothing_item_id == item_id)
    )
    occasion_count = db_session.scalar(
        select(func.count())
        .select_from(ClothingItemOccasion)
        .where(ClothingItemOccasion.clothing_item_id == item_id)
    )

    assert season_count == 0
    assert occasion_count == 0
