import logging
from typing import BinaryIO

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.clothing_item import (
    ClothingItem,
    ClothingItemOccasion,
    ClothingItemSeason,
    utc_now,
)
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemQuery, ClothingItemUpdate
from app.services.image_storage import ImageStorage, ImageStorageError

logger = logging.getLogger(__name__)


def create_clothing_item(
    db: Session,
    metadata: ClothingItemCreate,
    image_file: BinaryIO,
    original_filename: str | None,
    image_storage: ImageStorage,
) -> ClothingItem:
    stored_image = image_storage.save(image_file, original_filename)

    try:
        item_data = metadata.model_dump(exclude={"seasons", "occasions"})
        item = ClothingItem(
            **item_data,
            image_path=stored_image.relative_path,
            image_original_name=stored_image.original_name,
            image_mime_type=stored_image.media_type,
            image_size_bytes=stored_image.size_bytes,
            season_associations=[
                ClothingItemSeason(season=season) for season in metadata.seasons
            ],
            occasion_associations=[
                ClothingItemOccasion(occasion=occasion)
                for occasion in metadata.occasions
            ],
        )
        db.add(item)
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            logger.exception("Failed to roll back clothing-item creation.")
        try:
            image_storage.delete(stored_image.relative_path)
        except (ImageStorageError, OSError):
            logger.exception(
                "Failed to remove an orphan image after database creation failed."
            )
        raise

    db.refresh(item)
    return item


def list_clothing_items(
    db: Session, query: ClothingItemQuery | None = None,
) -> list[ClothingItem]:
    query = query or ClothingItemQuery()
    statement = select(ClothingItem).options(
        selectinload(ClothingItem.season_associations),
        selectinload(ClothingItem.occasion_associations),
    )
    if query.q:
        # Treat SQL LIKE metacharacters as literal text, not user wildcards.
        statement = statement.where(or_(
            ClothingItem.name.icontains(query.q, autoescape=True),
            ClothingItem.subcategory.icontains(query.q, autoescape=True),
            ClothingItem.notes.icontains(query.q, autoescape=True),
        ))
    if query.category is not None:
        statement = statement.where(ClothingItem.category == query.category)
    if query.color is not None:
        statement = statement.where(or_(
            ClothingItem.primary_color == query.color,
            ClothingItem.secondary_color == query.color,
        ))
    # EXISTS checks preserve one result per item even with many associations.
    if query.season is not None:
        statement = statement.where(ClothingItem.season_associations.any(
            ClothingItemSeason.season == query.season,
        ))
    if query.occasion is not None:
        statement = statement.where(ClothingItem.occasion_associations.any(
            ClothingItemOccasion.occasion == query.occasion,
        ))
    if query.formality_min is not None:
        statement = statement.where(ClothingItem.formality_level >= query.formality_min)
    if query.formality_max is not None:
        statement = statement.where(ClothingItem.formality_level <= query.formality_max)
    sort_columns = {
        "name": func.lower(ClothingItem.name),
        "created_at": ClothingItem.created_at,
        "updated_at": ClothingItem.updated_at,
        "formality_level": ClothingItem.formality_level,
    }
    column = sort_columns[query.sort_by]
    order = column.asc() if query.sort_order == "asc" else column.desc()
    statement = statement.order_by(order, ClothingItem.id.asc())
    return list(db.scalars(statement).all())


def get_clothing_item(db: Session, item_id: int) -> ClothingItem | None:
    return db.get(
        ClothingItem,
        item_id,
        options=(
            selectinload(ClothingItem.season_associations),
            selectinload(ClothingItem.occasion_associations),
        ),
    )


class ClothingItemNotFoundError(Exception):
    """The requested wardrobe item does not exist."""


def _require_item(db: Session, item_id: int) -> ClothingItem:
    item = get_clothing_item(db, item_id)
    if item is None:
        raise ClothingItemNotFoundError("Clothing item not found.")
    return item


def _rollback(db: Session) -> None:
    try:
        db.rollback()
    except Exception:
        logger.exception("Failed to roll back wardrobe operation.")


def _cleanup_image(storage: ImageStorage, path: str, reason: str) -> None:
    try:
        storage.delete(path)
    except (ImageStorageError, OSError):
        logger.exception("Image cleanup failed (%s): %s", reason, path)


def update_clothing_item(
    db: Session, item_id: int, metadata: ClothingItemUpdate,
) -> ClothingItem:
    item = _require_item(db, item_id)
    changes = metadata.model_dump(exclude_unset=True)
    changed = False
    try:
        for field, value in changes.items():
            if field == "seasons":
                current = {row.season: row for row in item.season_associations}
                if set(current) != set(value):
                    item.season_associations = [
                        current[season] if season in current
                        else ClothingItemSeason(season=season)
                        for season in value
                    ]
                    changed = True
            elif field == "occasions":
                current = {row.occasion: row for row in item.occasion_associations}
                if set(current) != set(value):
                    item.occasion_associations = [
                        current[occasion] if occasion in current
                        else ClothingItemOccasion(occasion=occasion)
                        for occasion in value
                    ]
                    changed = True
            elif getattr(item, field) != value:
                setattr(item, field, value)
                changed = True
        if changed:
            item.updated_at = utc_now()
            db.commit()
    except Exception:
        _rollback(db)
        raise
    if changed:
        db.refresh(item)
    return item


def replace_clothing_item_image(
    db: Session, item_id: int, image_file: BinaryIO,
    original_filename: str | None, image_storage: ImageStorage,
) -> ClothingItem:
    item = _require_item(db, item_id)
    old_path = item.image_path
    stored = image_storage.save(image_file, original_filename)
    try:
        item.image_path = stored.relative_path
        item.image_original_name = stored.original_name
        item.image_mime_type = stored.media_type
        item.image_size_bytes = stored.size_bytes
        item.updated_at = utc_now()
        db.commit()
    except Exception:
        _rollback(db)
        _cleanup_image(image_storage, stored.relative_path, "replacement rolled back")
        raise
    # The commit is final: cleanup failure must not undo or misreport success.
    _cleanup_image(image_storage, old_path, "replacement committed; old image")
    db.refresh(item)
    return item


def delete_clothing_item(
    db: Session, item_id: int, image_storage: ImageStorage,
) -> None:
    item = _require_item(db, item_id)
    old_path = item.image_path
    try:
        db.delete(item)
        db.commit()
    except Exception:
        _rollback(db)
        raise
    _cleanup_image(image_storage, old_path, "deletion committed")
