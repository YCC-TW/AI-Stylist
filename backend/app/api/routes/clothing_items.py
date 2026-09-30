from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, Response
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_db
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemQuery, ClothingItemRead, ClothingItemUpdate
from app.services.clothing_items import (
    create_clothing_item as create_clothing_item_record,
)
from app.services.clothing_items import get_clothing_item, list_clothing_items
from app.services.clothing_items import (
    ClothingItemNotFoundError,
    update_clothing_item,
    replace_clothing_item_image,
    delete_clothing_item,
)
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
def get_clothing_items(
    query: Annotated[ClothingItemQuery, Query()],
    db: Session = Depends(get_db),
) -> list[ClothingItemRead]:
    return [
        ClothingItemRead.model_validate(item) for item in list_clothing_items(db, query)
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


@router.patch("/{item_id}", response_model=ClothingItemRead)
def patch_clothing_item(
    item_id: int, metadata: ClothingItemUpdate, db: Session = Depends(get_db),
) -> ClothingItemRead:
    try:
        item = update_clothing_item(db, item_id, metadata)
    except ClothingItemNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Unable to update clothing item.") from exc
    return ClothingItemRead.model_validate(item)


@router.put("/{item_id}/image", response_model=ClothingItemRead)
def put_clothing_item_image(
    item_id: int,
    image: Annotated[UploadFile, File(description="JPEG, PNG, or WebP image")],
    db: Session = Depends(get_db),
    image_storage: ImageStorage = Depends(get_image_storage),
) -> ClothingItemRead:
    try:
        item = replace_clothing_item_image(
            db, item_id, image.file, image.filename, image_storage,
        )
    except ClothingItemNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ImageTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except (InvalidImageError, UnsupportedImageTypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (ImageStorageError, OSError) as exc:
        raise HTTPException(status_code=500, detail="Unable to store the uploaded image.") from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Unable to replace clothing image.") from exc
    return ClothingItemRead.model_validate(item)


@router.delete("/{item_id}", status_code=204, response_class=Response)
def remove_clothing_item(
    item_id: int, db: Session = Depends(get_db),
    image_storage: ImageStorage = Depends(get_image_storage),
) -> Response:
    try:
        delete_clothing_item(db, item_id, image_storage)
    except ClothingItemNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=500, detail="Unable to delete clothing item.") from exc
    return Response(status_code=204)
