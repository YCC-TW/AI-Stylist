from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.clothing_item import ClothingItem, ClothingItemOccasion, ClothingItemSeason
from app.services.image_storage import ImageStorage
from tests.integration.test_clothing_items_api import create_item, image_bytes


def test_patch_name_preserves_omitted_fields(client: TestClient) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    response = client.patch(url, json={"name": "Updated shirt"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["name"] == "Updated shirt"
    assert datetime.fromisoformat(updated["updated_at"]) > datetime.fromisoformat(original["updated_at"])
    for field in original.keys() - {"name", "updated_at"}:
        assert updated[field] == original[field]
    assert client.get(url).json() == updated


def test_empty_and_identical_patch_are_noops(client: TestClient) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    for payload in [{}, {"name": original["name"], "seasons": original["seasons"]}]:
        response = client.patch(url, json=payload)
        assert response.status_code == 200
        assert response.json() == original


def test_patch_multiple_fields_and_clear_optional_values(client: TestClient) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    changes = {
        "name": "Navy jacket", "category": "outerwear", "subcategory": "jacket",
        "primary_color": "navy", "secondary_color": "gray",
        "formality_level": 3, "notes": "For work",
    }
    response = client.patch(url, json=changes)
    assert response.status_code == 200
    for field, value in changes.items():
        assert response.json()[field] == value
    cleared = client.patch(url, json={
        "secondary_color": None, "notes": None, "subcategory": None,
    })
    assert cleared.status_code == 200
    for field in ("secondary_color", "notes", "subcategory"):
        assert cleared.json()[field] is None
    assert cleared.json()["name"] == "Navy jacket"


@pytest.mark.parametrize(
    ("field", "values", "model", "attribute"),
    [
        ("seasons", ["fall", "winter"], ClothingItemSeason, "season"),
        ("occasions", ["work", "dinner"], ClothingItemOccasion, "occasion"),
    ],
)
def test_patch_replaces_associations_without_duplicates(
    client: TestClient, db_session: Session, field, values, model, attribute,
) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    response = client.patch(url, json={field: values})
    assert response.status_code == 200
    assert set(response.json()[field]) == set(values)
    assert response.json()["updated_at"] != original["updated_at"]
    repeated = client.patch(url, json={field: values})
    assert repeated.status_code == 200
    rows = db_session.scalars(select(model).where(model.clothing_item_id == original["id"])).all()
    assert len(rows) == len(values)
    assert {getattr(row, attribute) for row in rows} == set(values)
    assert set(client.get(url).json()[field]) == set(values)


@pytest.mark.parametrize("payload", [
    {"category": "suit"}, {"primary_color": "chartreuse"},
    {"secondary_color": "chartreuse"}, {"formality_level": 0}, {"formality_level": 6},
    {"name": "   "}, {"seasons": []}, {"occasions": []},
    {"seasons": ["fall", "fall"]}, {"occasions": ["work", "work"]},
    {"seasons": ["all-season"]}, {"occasions": ["vacation"]},
    {"name": None}, {"category": None}, {"primary_color": None},
    {"formality_level": None}, {"seasons": None}, {"occasions": None},
    {"image_path": "uploads/arbitrary.png"}, {"image_original_name": "fake.png"},
    {"image_mime_type": "image/png"}, {"image_size_bytes": 12},
])
def test_invalid_patch_does_not_change_item(client: TestClient, payload: dict) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    assert client.patch(url, json=payload).status_code == 422
    assert client.get(url).json() == original


def test_missing_lifecycle_items_return_404(client: TestClient, upload_directory: Path) -> None:
    url = "/api/v1/clothing-items/999"
    assert client.patch(url, json={"name": "Missing"}).status_code == 404
    assert client.put(url + "/image", files={
        "image": ("new.png", image_bytes("PNG"), "image/png"),
    }).status_code == 404
    assert client.delete(url).status_code == 404
    assert not upload_directory.exists()


@pytest.mark.parametrize(("format", "mime", "extension"), [
    ("PNG", "image/png", "png"), ("WEBP", "image/webp", "webp"),
    ("JPEG", "image/jpeg", "jpg"),
])
def test_replace_image_updates_metadata_and_removes_old_file(
    client: TestClient, upload_directory: Path, db_session: Session,
    format: str, mime: str, extension: str,
) -> None:
    original = create_item(client)
    old_file = next(upload_directory.iterdir())
    new_bytes = image_bytes(format)
    url = f"/api/v1/clothing-items/{original['id']}"
    response = client.put(url + "/image", files={
        "image": (f"replacement.{extension}", new_bytes, mime),
    })
    assert response.status_code == 200
    updated = response.json()
    assert updated["image_original_name"] == f"replacement.{extension}"
    assert updated["image_mime_type"] == mime
    assert updated["image_size_bytes"] == len(new_bytes)
    assert updated["updated_at"] != original["updated_at"]
    for field in original.keys() - {
        "image_original_name", "image_mime_type", "image_size_bytes", "updated_at",
    }:
        assert updated[field] == original[field]
    stored = db_session.get(ClothingItem, original["id"])
    assert stored.image_path != f"uploads/{old_file.name}"
    assert not old_file.exists()
    assert len(list(upload_directory.iterdir())) == 1
    image_response = client.get(url + "/image")
    assert image_response.status_code == 200
    assert image_response.content == new_bytes
    assert image_response.headers["content-type"] == mime


@pytest.mark.parametrize(("kind", "expected"), [
    ("corrupt", 422), ("unsupported", 422), ("oversize", 413),
])
def test_invalid_replacement_preserves_original(
    client: TestClient, upload_directory: Path, kind: str, expected: int,
) -> None:
    original = create_item(client)
    old_file = next(upload_directory.iterdir())
    old_bytes = old_file.read_bytes()
    content = {
        "corrupt": lambda: b"not an image",
        "unsupported": lambda: image_bytes("GIF"),
        "oversize": lambda: b"x" * (10 * 1024 * 1024 + 1),
    }[kind]()
    url = f"/api/v1/clothing-items/{original['id']}"
    response = client.put(url + "/image", files={"image": ("bad.jpg", content, "image/jpeg")})
    assert response.status_code == expected
    assert client.get(url).json() == original
    assert client.get(url + "/image").content == old_bytes
    assert list(upload_directory.iterdir()) == [old_file]


def test_delete_item_cascades_and_removes_image(
    client: TestClient, upload_directory: Path, db_session: Session,
) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"
    response = client.delete(url)
    assert response.status_code == 204
    assert response.content == b""
    assert db_session.get(ClothingItem, original["id"]) is None
    for model in (ClothingItemSeason, ClothingItemOccasion):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert list(upload_directory.iterdir()) == []
    assert client.get(url).status_code == 404
    assert client.get(url + "/image").status_code == 404
    assert client.delete(url).status_code == 404


@pytest.mark.parametrize("operation", ["patch", "replace", "delete"])
def test_database_failure_rolls_back_and_preserves_original(
    client: TestClient, upload_directory: Path, monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    original = create_item(client)
    old_file = next(upload_directory.iterdir())
    old_bytes = old_file.read_bytes()
    url = f"/api/v1/clothing-items/{original['id']}"

    def failing_commit(session: Session) -> None:
        # Execute the real SQL first: rollback must restore rows and associations.
        session.flush()
        if operation == "replace":
            assert old_file.exists()
            assert len(list(upload_directory.iterdir())) == 2
        raise SQLAlchemyError("simulated database commit failure")

    with monkeypatch.context() as scoped:
        scoped.setattr(Session, "commit", failing_commit)
        if operation == "patch":
            response = client.patch(url, json={
                "name": "Must roll back", "seasons": ["winter"], "occasions": ["dinner"],
            })
        elif operation == "replace":
            response = client.put(url + "/image", files={
                "image": ("new.png", image_bytes("PNG"), "image/png"),
            })
        else:
            response = client.delete(url)
    assert response.status_code == 500
    assert client.get(url).json() == original
    assert client.get(url + "/image").content == old_bytes
    assert list(upload_directory.iterdir()) == [old_file]


@pytest.mark.parametrize("operation", ["replace", "delete"])
def test_post_commit_cleanup_failure_keeps_successful_database_state(
    client: TestClient, image_storage: ImageStorage, upload_directory: Path,
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, operation: str,
) -> None:
    original = create_item(client)
    old_file = next(upload_directory.iterdir())
    url = f"/api/v1/clothing-items/{original['id']}"

    def failing_delete(path: str) -> None:
        assert path == f"uploads/{old_file.name}"
        raise OSError("simulated cleanup failure")

    monkeypatch.setattr(image_storage, "delete", failing_delete)
    if operation == "replace":
        new_bytes = image_bytes("PNG")
        response = client.put(url + "/image", files={
            "image": ("new.png", new_bytes, "image/png"),
        })
        assert response.status_code == 200
        assert client.get(url).json()["image_original_name"] == "new.png"
        assert client.get(url + "/image").content == new_bytes
    else:
        assert client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
    assert old_file.exists()
    assert "Image cleanup failed" in caplog.text
    assert "committed" in caplog.text


def test_storage_failure_returns_safe_500_and_preserves_item(
    client: TestClient, image_storage: ImageStorage, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = create_item(client)
    url = f"/api/v1/clothing-items/{original['id']}"

    def failing_save(*args) -> None:
        raise OSError("private filesystem details")

    monkeypatch.setattr(image_storage, "save", failing_save)
    response = client.put(url + "/image", files={
        "image": ("new.png", image_bytes("PNG"), "image/png"),
    })
    assert response.status_code == 500
    assert "private filesystem" not in response.text
    assert client.get(url).json() == original
    assert client.get(url + "/image").status_code == 200
