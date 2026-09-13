from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemRead
from app.services.clothing_items import (
    create_clothing_item as create_clothing_item_record,
)
from app.services.clothing_items import get_clothing_item, list_clothing_items
from app.services.image_storage import (
    ImageStorage,
    ImageStorageError,
    ImageTooLargeError,
    InvalidImageError,
    StoredImageMissingError,
    UnsupportedImageTypeError,
    get_image_storage,
)

router = APIRouter(prefix="/clothing-items", tags=["clothing items"])


@router.post("", response_model=ClothingItemRead, status_code=status.HTTP_201_CREATED)
def create_clothing_item(
    metadata: Annotated[str, Form(description="Clothing metadata as JSON")],
    image: Annotated[UploadFile, File(description="JPEG, PNG, or WebP image")],
    db: Session = Depends(get_db),
    image_storage: ImageStorage = Depends(get_image_storage),
) -> ClothingItemRead:
    try:
        validated_metadata = ClothingItemCreate.model_validate_json(metadata)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=jsonable_encoder(exc.errors(include_url=False)),
        ) from exc

    try:
        item = create_clothing_item_record(
            db=db,
            metadata=validated_metadata,
            image_file=image.file,
            original_filename=image.filename,
            image_storage=image_storage,
        )
    except ImageTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except (InvalidImageError, UnsupportedImageTypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except ImageStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to store the uploaded image.",
        ) from exc

    return ClothingItemRead.model_validate(item)


@router.get("", response_model=list[ClothingItemRead])
def get_clothing_items(db: Session = Depends(get_db)) -> list[ClothingItemRead]:
    return [
        ClothingItemRead.model_validate(item) for item in list_clothing_items(db)
    ]


@router.get("/{item_id}", response_model=ClothingItemRead)
def get_clothing_item_by_id(
    item_id: int,
    db: Session = Depends(get_db),
) -> ClothingItemRead:
    item = get_clothing_item(db, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found.",
        )
    return ClothingItemRead.model_validate(item)


@router.get("/{item_id}/image", response_class=FileResponse)
def get_clothing_item_image(
    item_id: int,
    db: Session = Depends(get_db),
    image_storage: ImageStorage = Depends(get_image_storage),
) -> FileResponse:
    item = get_clothing_item(db, item_id)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clothing item not found.",
        )

    try:
        image_path = image_storage.resolve(item.image_path)
    except StoredImageMissingError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored image file is missing.",
        ) from exc
    except ImageStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stored image path is invalid.",
        ) from exc

    return FileResponse(image_path, media_type=item.image_mime_type)
