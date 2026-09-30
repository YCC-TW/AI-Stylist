import json
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.clothing_item import ClothingItem
from tests.integration.test_clothing_items_api import image_bytes, metadata_json

URL = "/api/v1/clothing-items"


@pytest.fixture
def wardrobe(client: TestClient, db_session: Session) -> list[int]:
    variants = [
        {"name": "White Oxford Shirt", "subcategory": "Oxford", "secondary_color": "blue"},
        {"name": "Black Jeans", "category": "bottom", "subcategory": "denim",
         "primary_color": "black", "formality_level": 2, "seasons": ["fall", "winter"],
         "occasions": ["casual"], "notes": "Weekend favorite"},
        {"name": "Blue Sneakers", "category": "footwear", "subcategory": None,
         "primary_color": "blue", "formality_level": 1, "seasons": ["spring", "summer", "fall"],
         "occasions": ["casual", "exercise"]},
    ]
    ids = []
    for index, changes in enumerate(variants):
        metadata = json.loads(metadata_json()) | changes
        response = client.post(URL, data={"metadata": json.dumps(metadata)}, files={
            "image": ("sample.png", image_bytes("PNG"), "image/png"),
        })
        assert response.status_code == 201
        item_id = response.json()["id"]
        ids.append(item_id)
        item = db_session.get(ClothingItem, item_id)
        item.created_at = datetime(2026, 1, 1) + timedelta(days=index)
        item.updated_at = datetime(2026, 2, 1) - timedelta(days=index)
    db_session.commit()
    return ids


@pytest.mark.parametrize(("params", "indices"), [
    ({}, [2, 1, 0]),
    ({"q": "shirt"}, [0]), ({"q": "  SHIRT  "}, [0]),
    ({"q": "oxford"}, [0]), ({"q": "DENIM"}, [1]),
    ({"q": "weekend"}, [1]), ({"q": "   "}, [2, 1, 0]),
    ({"q": ""}, [2, 1, 0]), ({"q": "missing"}, []),
    ({"category": "bottom"}, [1]),
    ({"color": "white"}, [0]), ({"color": "blue"}, [2, 0]),
    ({"season": "winter"}, [1, 0]), ({"occasion": "interview"}, [0]),
    ({"formality_min": 3}, [0]), ({"formality_max": 2}, [2, 1]),
    ({"formality_min": 2, "formality_max": 4}, [1, 0]),
    ({"formality_min": 2, "formality_max": 2}, [1]),
    ({"q": "shirt", "category": "top", "color": "blue", "season": "summer",
      "occasion": "work", "formality_min": 3, "formality_max": 5}, [0]),
    ({"category": "bottom", "occasion": "interview"}, []),
    ({"season": "fall", "occasion": "casual"}, [2, 1]),
    ({"sort_by": "name", "sort_order": "asc"}, [1, 2, 0]),
    ({"sort_by": "name", "sort_order": "desc"}, [0, 2, 1]),
    ({"sort_by": "created_at", "sort_order": "asc"}, [0, 1, 2]),
    ({"sort_by": "created_at", "sort_order": "desc"}, [2, 1, 0]),
    ({"sort_by": "updated_at", "sort_order": "desc"}, [0, 1, 2]),
    ({"sort_by": "updated_at", "sort_order": "asc"}, [2, 1, 0]),
    ({"sort_by": "formality_level", "sort_order": "asc"}, [2, 1, 0]),
    ({"sort_by": "formality_level", "sort_order": "desc"}, [0, 1, 2]),
])
def test_query_results(client: TestClient, wardrobe: list[int], params: dict, indices: list[int]) -> None:
    response = client.get(URL, params=params)
    assert response.status_code == 200
    result = response.json()
    assert [item["id"] for item in result] == [wardrobe[index] for index in indices]
    assert len(result) == len({item["id"] for item in result})
    if 0 in indices:
        shirt = next(item for item in result if item["id"] == wardrobe[0])
        assert len(shirt["seasons"]) == 4
        assert set(shirt["occasions"]) == {"work", "interview"}


@pytest.mark.parametrize("params", [
    {"category": "suit"}, {"color": "chartreuse"}, {"season": "monsoon"},
    {"occasion": "vacation"}, {"formality_min": 0}, {"formality_min": 6},
    {"formality_max": 0}, {"formality_max": 6}, {"formality_min": "abc"},
    {"formality_max": 2.5}, {"formality_min": 4, "formality_max": 2},
    {"sort_by": "image_path"}, {"sort_by": "name; DROP TABLE clothing_items"},
    {"sort_order": "sideways"},
])
def test_invalid_query_returns_422(client: TestClient, params: dict) -> None:
    response = client.get(URL, params=params)
    assert response.status_code == 422
    if params == {"formality_min": 4, "formality_max": 2}:
        assert "formality_min must be less than or equal" in response.text


@pytest.mark.parametrize("q", ["%", "_", "a/b", "' OR 1=1 --"])
def test_search_is_literal(client: TestClient, wardrobe: list[int], q: str) -> None:
    assert client.patch(f"{URL}/{wardrobe[0]}", json={"notes": f"Literal {q} text"}).status_code == 200
    result = client.get(URL, params={"q": q}).json()
    assert [item["id"] for item in result] == [wardrobe[0]]


@pytest.mark.parametrize("sort_by", ["name", "created_at", "updated_at", "formality_level"])
@pytest.mark.parametrize("sort_order", ["asc", "desc"])
def test_sort_ties_use_id(
    client: TestClient, wardrobe: list[int], db_session: Session, sort_by: str, sort_order: str,
) -> None:
    for item_id in wardrobe:
        item = db_session.get(ClothingItem, item_id)
        item.name = "Same"
        item.created_at = item.updated_at = datetime(2026, 1, 1)
        item.formality_level = 2
    db_session.commit()
    result = client.get(URL, params={"sort_by": sort_by, "sort_order": sort_order}).json()
    assert [item["id"] for item in result] == sorted(wardrobe)
