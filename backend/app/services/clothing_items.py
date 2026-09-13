import logging
from typing import BinaryIO

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.clothing_item import (
    ClothingItem,
    ClothingItemOccasion,
    ClothingItemSeason,
)
from app.schemas.clothing_item import ClothingItemCreate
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


def list_clothing_items(db: Session) -> list[ClothingItem]:
    statement = select(ClothingItem).options(
        selectinload(ClothingItem.season_associations),
        selectinload(ClothingItem.occasion_associations),
    )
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
