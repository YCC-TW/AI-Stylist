from __future__ import annotations

import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import BinaryIO
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings

SUPPORTED_IMAGE_FORMATS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}


class ImageStorageError(Exception):
    """Base exception for local image-storage failures."""


class InvalidImageError(ImageStorageError):
    """Raised when uploaded bytes are not a valid supported image."""


class UnsupportedImageTypeError(ImageStorageError):
    """Raised when an otherwise valid image has an unsupported format."""


class ImageTooLargeError(ImageStorageError):
    """Raised when an image exceeds the configured byte limit."""


class StoredImageMissingError(ImageStorageError):
    """Raised when an authoritative database record points to a missing file."""


@dataclass(frozen=True)
class StoredImage:
    relative_path: str
    original_name: str
    media_type: str
    size_bytes: int


class ImageStorage:
    def __init__(self, upload_directory: Path, max_size_bytes: int) -> None:
        self.upload_directory = upload_directory.resolve()
        self.data_directory = self.upload_directory.parent
        self.max_size_bytes = max_size_bytes

    def save(self, file: BinaryIO, original_filename: str | None) -> StoredImage:
        image_bytes = file.read(self.max_size_bytes + 1)
        if len(image_bytes) > self.max_size_bytes:
            raise ImageTooLargeError(
                f"Image exceeds the {self.max_size_bytes}-byte limit."
            )

        image_format = self._validate_image(image_bytes)
        extension, media_type = SUPPORTED_IMAGE_FORMATS[image_format]
        stored_filename = f"{uuid4().hex}{extension}"
        self.upload_directory.mkdir(parents=True, exist_ok=True)
        stored_path = self.upload_directory / stored_filename

        try:
            with stored_path.open("xb") as destination:
                destination.write(image_bytes)
        except OSError as exc:
            raise ImageStorageError("Unable to store the uploaded image.") from exc

        relative_path = stored_path.relative_to(self.data_directory).as_posix()
        return StoredImage(
            relative_path=relative_path,
            original_name=self._safe_original_name(original_filename, extension),
            media_type=media_type,
            size_bytes=len(image_bytes),
        )

    def resolve(self, relative_path: str) -> Path:
        normalized = relative_path.replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            not normalized
            or path.is_absolute()
            or PureWindowsPath(relative_path).is_absolute()
            or ".." in path.parts
        ):
            raise ImageStorageError("Stored image path is invalid.")

        candidate = (self.data_directory / Path(*path.parts)).resolve()
        if not candidate.is_relative_to(self.upload_directory):
            raise ImageStorageError("Stored image path is outside the upload directory.")
        if not candidate.is_file():
            raise StoredImageMissingError("Stored image file is missing.")
        return candidate

    def delete(self, relative_path: str) -> None:
        normalized = relative_path.replace("\\", "/")
        path = PurePosixPath(normalized)
        if path.is_absolute() or ".." in path.parts:
            raise ImageStorageError("Stored image path is invalid.")
        candidate = (self.data_directory / Path(*path.parts)).resolve()
        if not candidate.is_relative_to(self.upload_directory):
            raise ImageStorageError("Stored image path is outside the upload directory.")
        candidate.unlink(missing_ok=True)

    @staticmethod
    def _validate_image(image_bytes: bytes) -> str:
        if not image_bytes:
            raise InvalidImageError("Uploaded image is empty.")

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(image_bytes)) as image:
                    image_format = image.format
                    image.verify()

                if image_format not in SUPPORTED_IMAGE_FORMATS:
                    raise UnsupportedImageTypeError(
                        "Only JPEG, PNG, and WebP images are supported."
                    )

                with Image.open(BytesIO(image_bytes)) as image:
                    image.load()
        except UnsupportedImageTypeError:
            raise
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            UnidentifiedImageError,
            OSError,
            SyntaxError,
        ) as exc:
            raise InvalidImageError("Image file is corrupt or invalid.") from exc

        return image_format

    @staticmethod
    def _safe_original_name(filename: str | None, extension: str) -> str:
        if filename:
            name = PurePosixPath(filename.replace("\\", "/")).name.strip()
        else:
            name = ""
        return (name or f"upload{extension}")[:255]


def get_image_storage() -> ImageStorage:
    settings = get_settings()
    return ImageStorage(
        upload_directory=settings.upload_directory,
        max_size_bytes=settings.max_image_size_bytes,
    )
