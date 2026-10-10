from datetime import datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.user_profile import (
    UserProfile, UserProfilePreferredColor, UserProfileDislikedColor,
    UserProfileCommonOccasion,
)
from app.schemas.user_profile import UserProfileWrite
from app.services.user_profile import save_profile
from tests.integration.test_clothing_items_api import create_item

URL = "/api/v1/profile"
ASSOCIATIONS = (UserProfilePreferredColor, UserProfileDislikedColor, UserProfileCommonOccasion)


def payload():
    return {
        "preferred_colors": ["navy", "white", "gray"],
        "disliked_colors": ["orange"],
        "common_occasions": ["work", "interview", "casual"],
        "hair_color": "  blonde  ",
        "eye_color": "hazel",
        "style_preferences": "  Minimal, smart casual.  ",
        "design_preferences": " Avoid large logos. ",
    }


def test_missing_profile_does_not_create_record(client, db_session):
    assert client.get(URL).status_code == 404
    assert db_session.scalar(select(func.count()).select_from(UserProfile)) == 0


def test_create_get_and_persist_all_fields(client, db_session):
    response = client.put(URL, json=payload())
    assert response.status_code == 200
    result = response.json()
    assert "id" not in result
    assert result["hair_color"] == "blonde"
    assert result["eye_color"] == "hazel"
    assert result["style_preferences"] == "Minimal, smart casual."
    assert result["design_preferences"] == "Avoid large logos."
    assert result["preferred_colors"] == ["gray", "navy", "white"]
    assert result["disliked_colors"] == ["orange"]
    assert result["common_occasions"] == ["casual", "interview", "work"]
    for field in ("created_at", "updated_at"):
        assert datetime.fromisoformat(result[field]).utcoffset().total_seconds() == 0
    assert result["created_at"] <= result["updated_at"]
    assert client.get(URL).json() == result
    assert db_session.scalar(select(func.count()).select_from(UserProfile)) == 1
    assert [db_session.scalar(select(func.count()).select_from(model))
            for model in ASSOCIATIONS] == [3, 1, 3]


def test_replace_sets_and_text_without_accumulating(client, db_session):
    first = client.put(URL, json=payload()).json()
    replacement = {
        **payload(), "preferred_colors": ["white", "blue"],
        "disliked_colors": ["navy", "yellow"], "common_occasions": ["work"],
        "hair_color": "brown", "eye_color": "green",
    }
    response = client.put(URL, json=replacement)
    assert response.status_code == 200
    saved = response.json()
    assert saved["preferred_colors"] == ["blue", "white"]
    assert saved["disliked_colors"] == ["navy", "yellow"]
    assert saved["common_occasions"] == ["work"]
    assert saved["hair_color"] == "brown"
    assert saved["eye_color"] == "green"
    assert saved["created_at"] == first["created_at"]
    assert saved["updated_at"] > first["updated_at"]
    assert client.get(URL).json() == saved
    assert db_session.scalar(select(func.count()).select_from(UserProfile)) == 1
    assert [db_session.scalar(select(func.count()).select_from(model))
            for model in ASSOCIATIONS] == [2, 2, 1]


@pytest.mark.parametrize("field,value", [
    ("preferred_colors", ["blue", "blue"]),
    ("disliked_colors", ["red", "red"]),
    ("common_occasions", ["work", "work"]),
    ("preferred_colors", ["blonde"]),
    ("disliked_colors", ["hazel"]),
    ("common_occasions", ["unknown"]),
    ("preferred_colors", None),
    ("disliked_colors", None),
    ("common_occasions", None),
    ("hair_color", "x" * 101),
    ("eye_color", "x" * 101),
    ("hair_color", 123),
    ("style_preferences", ["minimal"]),
    ("id", 2),
    ("created_at", "2026-01-01T00:00:00Z"),
])
def test_invalid_input_rejected_without_mutation(client, field, value):
    original = client.put(URL, json=payload()).json()
    response = client.put(URL, json={**payload(), field: value})
    assert response.status_code == 422
    assert client.get(URL).json() == original


def test_color_conflict_has_clear_validation_error(client):
    response = client.put(URL, json={
        "preferred_colors": ["navy", "blue"],
        "disliked_colors": ["blue", "orange"],
    })
    assert response.status_code == 422
    assert "both preferred and disliked: blue" in response.text
    assert client.get(URL).status_code == 404


@pytest.mark.parametrize("replacement", [
    {},
    {"preferred_colors": [], "disliked_colors": [], "common_occasions": [],
     "hair_color": None, "eye_color": None,
     "style_preferences": None, "design_preferences": None},
    {"hair_color": "  ", "eye_color": "\t",
     "style_preferences": "\n ", "design_preferences": ""},
])
def test_empty_null_blank_and_omitted_fields_clear_previous_values(client, db_session, replacement):
    client.put(URL, json=payload())
    response = client.put(URL, json=replacement)
    assert response.status_code == 200
    result = response.json()
    for field in ("preferred_colors", "disliked_colors", "common_occasions"):
        assert result[field] == []
    for field in ("hair_color", "eye_color", "style_preferences", "design_preferences"):
        assert result[field] is None
    assert [db_session.scalar(select(func.count()).select_from(model))
            for model in ASSOCIATIONS] == [0, 0, 0]


def test_noop_or_set_order_does_not_advance_timestamp(client):
    original = client.put(URL, json=payload()).json()
    repeat = {**payload(), "preferred_colors": ["white", "gray", "navy"]}
    assert client.put(URL, json=repeat).json() == original


def test_association_only_change_advances_timestamp(client):
    original = client.put(URL, json=payload()).json()
    updated = client.put(URL, json={**payload(), "common_occasions": ["dinner"]}).json()
    assert updated["created_at"] == original["created_at"]
    assert updated["updated_at"] > original["updated_at"]


def test_profile_does_not_change_wardrobe_or_image(client, upload_directory):
    item = create_item(client)
    before = client.get("/api/v1/clothing-items").json()
    image_before = client.get(item["image_url"]).content
    files_before = sorted(path.name for path in upload_directory.iterdir())
    client.put(URL, json=payload())
    client.put(URL, json={})
    assert client.get("/api/v1/clothing-items").json() == before
    assert client.get(item["image_url"]).content == image_before
    assert sorted(path.name for path in upload_directory.iterdir()) == files_before


def test_foreign_key_cascade_without_orm_relationship_loading(client, db_session):
    client.put(URL, json=payload())
    db_session.execute(text("DELETE FROM user_profiles WHERE id = 1"))
    db_session.commit()
    for model in ASSOCIATIONS:
        assert db_session.scalar(select(func.count()).select_from(model)) == 0


@pytest.mark.parametrize("sql", [
    "INSERT INTO user_profiles (id) VALUES (2)",
    "INSERT INTO user_profile_preferred_colors VALUES (1, 'blonde')",
    "INSERT INTO user_profile_disliked_colors VALUES (1, 'hazel')",
    "INSERT INTO user_profile_common_occasions VALUES (1, 'unknown')",
    "INSERT INTO user_profile_preferred_colors VALUES (1, 'navy')",
    "INSERT INTO user_profile_disliked_colors VALUES (1, 'orange')",
    "INSERT INTO user_profile_common_occasions VALUES (1, 'work')",
    "INSERT INTO user_profile_preferred_colors VALUES (2, 'red')",
])
def test_database_enforces_singleton_enum_uniqueness_and_foreign_keys(client, db_session, sql):
    client.put(URL, json=payload())
    with pytest.raises(IntegrityError):
        db_session.execute(text(sql))
        db_session.commit()
    db_session.rollback()


@pytest.mark.parametrize("existing", [False, True])
def test_save_failure_rolls_back_entire_profile(client, monkeypatch, existing):
    original = client.put(URL, json=payload()).json() if existing else None

    def fail_commit(session):
        session.flush()
        raise SQLAlchemyError("simulated failure after flush")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail_commit)
        response = client.put(URL, json={"preferred_colors": ["red"], "hair_color": "black"})
    assert response.status_code == 500
    assert response.json()["detail"] == "Unable to save preferences."
    response = client.get(URL)
    if existing:
        assert response.json() == original
    else:
        assert response.status_code == 404
    assert client.put(URL, json=payload()).status_code == 200


def test_service_session_is_usable_after_rollback(db_session, monkeypatch):
    original = save_profile(db_session, UserProfileWrite(**payload())).hair_color

    def fail_commit():
        db_session.flush()
        raise SQLAlchemyError("commit failed")

    with monkeypatch.context() as patch:
        patch.setattr(db_session, "commit", fail_commit)
        with pytest.raises(SQLAlchemyError):
            save_profile(db_session, UserProfileWrite(hair_color="black"))
    assert db_session.get(UserProfile, 1).hair_color == original
    assert save_profile(db_session, UserProfileWrite()).hair_color is None
