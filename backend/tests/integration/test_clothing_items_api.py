import json
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.clothing_item import ClothingItemOccasion, ClothingItemSeason
from app.schemas.clothing_item import ClothingItemCreate
from app.services.clothing_items import create_clothing_item
from app.services.image_storage import ImageStorage


def metadata_json(name: str = "White Oxford Shirt") -> str:
    return json.dumps(
        {
            "name": name,
            "category": "top",
            "subcategory": "dress_shirt",
            "primary_color": "white",
            "secondary_color": None,
            "formality_level": 4,
            "seasons": ["spring", "summer", "fall", "winter"],
            "occasions": ["work", "interview"],
            "notes": None,
        }
    )


def image_bytes(image_format: str) -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(output, format=image_format)
    return output.getvalue()


def create_item(
    client: TestClient,
    image_format: str = "JPEG",
    name: str = "White Oxford Shirt",
) -> dict[str, object]:
    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image_format]
    response = client.post(
        "/api/v1/clothing-items",
        data={"metadata": metadata_json(name)},
        files={
            "image": (
                f"sample.{extension}",
                image_bytes(image_format),
                f"image/{'jpeg' if image_format == 'JPEG' else image_format.lower()}",
            )
        },
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize(
    ("image_format", "expected_media_type"),
    [("JPEG", "image/jpeg"), ("PNG", "image/png")],
)
def test_create_clothing_item_with_valid_image(
    client: TestClient,
    image_format: str,
    expected_media_type: str,
) -> None:
    item = create_item(client, image_format=image_format)

    assert item["id"] > 0
    assert item["name"] == "White Oxford Shirt"
    assert item["category"] == "top"
    assert item["primary_color"] == "white"
    assert item["image_mime_type"] == expected_media_type
    assert item["image_size_bytes"] > 0
    assert item["image_url"] == f"/api/v1/clothing-items/{item['id']}/image"
    assert "image_path" not in item


def test_create_persists_season_and_occasion_associations(
    client: TestClient,
    db_session: Session,
) -> None:
    item = create_item(client)

    season_count = db_session.scalar(
        select(func.count())
        .select_from(ClothingItemSeason)
        .where(ClothingItemSeason.clothing_item_id == item["id"])
    )
    occasion_count = db_session.scalar(
        select(func.count())
        .select_from(ClothingItemOccasion)
        .where(ClothingItemOccasion.clothing_item_id == item["id"])
    )

    assert season_count == 4
    assert occasion_count == 2


def test_list_clothing_items(client: TestClient) -> None:
    first = create_item(client, name="White Oxford Shirt")
    second = create_item(client, image_format="PNG", name="Blue T-Shirt")

    response = client.get("/api/v1/clothing-items")

    assert response.status_code == 200
    assert {item["id"] for item in response.json()} == {first["id"], second["id"]}


def test_retrieve_clothing_item(client: TestClient) -> None:
    created = create_item(client)

    response = client.get(f"/api/v1/clothing-items/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_retrieve_clothing_image(client: TestClient) -> None:
    source_image = image_bytes("PNG")
    response = client.post(
        "/api/v1/clothing-items",
        data={"metadata": metadata_json()},
        files={"image": ("shirt.png", source_image, "image/png")},
    )
    item = response.json()

    image_response = client.get(f"/api/v1/clothing-items/{item['id']}/image")

    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert image_response.content == source_image


@pytest.mark.parametrize(
    "path",
    ["/api/v1/clothing-items/999", "/api/v1/clothing-items/999/image"],
)
def test_missing_item_returns_404(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 404


def test_corrupt_image_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/clothing-items",
        data={"metadata": metadata_json()},
        files={"image": ("broken.jpg", b"not an image", "image/jpeg")},
    )

    assert response.status_code == 422


def test_unsupported_image_type_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/clothing-items",
        data={"metadata": metadata_json()},
        files={"image": ("shirt.gif", image_bytes("GIF"), "image/gif")},
    )

    assert response.status_code == 422


def test_image_larger_than_limit_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/clothing-items",
        data={"metadata": metadata_json()},
        files={
            "image": (
                "large.png",
                b"x" * (10 * 1024 * 1024 + 1),
                "image/png",
            )
        },
    )

    assert response.status_code == 413


def test_database_failure_removes_newly_stored_image(
    image_storage: ImageStorage,
    upload_directory: Path,
) -> None:
    database = Mock()
    database.commit.side_effect = RuntimeError("database failed")
    metadata = ClothingItemCreate.model_validate_json(metadata_json())

    with pytest.raises(RuntimeError, match="database failed"):
        create_clothing_item(
            db=database,
            metadata=metadata,
            image_file=BytesIO(image_bytes("JPEG")),
            original_filename="shirt.jpg",
            image_storage=image_storage,
        )

    database.rollback.assert_called_once()
    assert list(upload_directory.glob("*")) == []


def test_missing_stored_image_returns_server_error(
    client: TestClient,
    upload_directory: Path,
) -> None:
    item = create_item(client)
    stored_file = next(upload_directory.iterdir())
    stored_file.unlink()

    response = client.get(f"/api/v1/clothing-items/{item['id']}/image")

    assert response.status_code == 500
    assert response.json()["detail"] == "Stored image file is missing."
