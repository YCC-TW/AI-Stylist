import json

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.schemas.recommendation import RecommendationResponse
from tests.integration.test_clothing_items_api import image_bytes, metadata_json

URL = "/api/v1/recommendations"
CONTEXT = {"occasion": "interview", "season": "fall", "formality_min": 3, "formality_max": 4}


@pytest.fixture
def make_item(client):
    def create(category="top", **changes):
        metadata = json.loads(metadata_json()) | {
            "category": category, "seasons": ["fall"], "occasions": ["interview"],
        } | changes
        response = client.post("/api/v1/clothing-items",
                               data={"metadata": json.dumps(metadata)},
                               files={"image": ("item.png", image_bytes("PNG"), "image/png")})
        assert response.status_code == 201, response.text
        return response.json()
    return create


@pytest.fixture
def scenario(make_item):
    return [
        make_item(name="White Oxford Shirt", primary_color="white", formality_level=4),
        make_item("bottom", name="Navy Chinos", primary_color="navy", formality_level=3),
        make_item("footwear", name="Brown Loafers", primary_color="brown", formality_level=4),
        make_item(name="Orange Shirt", primary_color="orange", formality_level=4),
    ]


def outfit_ids(body):
    return [tuple(item["id"] for item in outfit["items"]) for outfit in body["recommendations"]]


def snapshot_database(engine):
    with engine.connect() as connection:
        return {
            table.name: connection.execute(select(table).order_by(*table.primary_key.columns)).all()
            for table in Base.metadata.sorted_tables
        }


def snapshot_images(directory):
    return {
        str(path.relative_to(directory)): (path.read_bytes(), path.stat().st_mtime_ns)
        for path in directory.rglob("*") if path.is_file()
    }


def test_separates_response_schema_and_owned_item_details(client, scenario):
    response = client.post(URL, json=CONTEXT)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"recommendations", "eligible_item_count", "candidate_count", "profile_applied"}
    assert body["eligible_item_count"] == 4
    assert body["candidate_count"] == 2
    assert body["profile_applied"] is False
    assert outfit_ids(body) == [
        (scenario[0]["id"], scenario[1]["id"], scenario[2]["id"]),
        (scenario[3]["id"], scenario[1]["id"], scenario[2]["id"]),
    ]
    for outfit in body["recommendations"]:
        assert set(outfit) == {"outfit_type", "items", "score", "score_breakdown"}
        assert outfit["outfit_type"] == "separates"
        assert outfit["score"] == 7.5
        assert outfit["score_breakdown"] == {
            "formality_fit": 4.5, "preferred_colors": 0, "disliked_colors": 0,
            "color_harmony": 3, "total": 7.5,
        }
        for item in outfit["items"]:
            assert item in scenario
            assert item["image_url"].endswith(f'/{item["id"]}/image')
            assert "image_path" not in item
    # image_url is an existing read-only computed field, not schema input.
    schema_input = json.loads(response.text)
    for outfit in schema_input["recommendations"]:
        for item in outfit["items"]:
            item.pop("image_url")
    assert RecommendationResponse.model_validate(schema_input).model_dump(mode="json") == body
    assert client.get("/api/v1/profile").status_code == 404


def test_dress_outfit_excludes_other_categories(client, make_item):
    dress = make_item("dress")
    shoes = make_item("footwear")
    make_item("outerwear")
    make_item("accessory")
    make_item("top")
    body = client.post(URL, json=CONTEXT).json()
    assert body["eligible_item_count"] == 5
    assert body["candidate_count"] == 1
    assert outfit_ids(body) == [(dress["id"], shoes["id"])]
    outfit = body["recommendations"][0]
    assert outfit["outfit_type"] == "dress"
    assert outfit["score"] == 4  # two contributions of 1.5 + one pair


@pytest.mark.parametrize("limit,expected_count", [(None, 3), (1, 1), (4, 4), (10, 4)])
def test_default_and_custom_limit_with_full_candidate_count(client, make_item, limit, expected_count):
    tops = [make_item(name=f"Top {index}") for index in range(4)]
    bottom = make_item("bottom")
    shoes = make_item("footwear")
    request = CONTEXT if limit is None else {**CONTEXT, "limit": limit}
    body = client.post(URL, json=request).json()
    assert body["candidate_count"] == 4
    assert len(body["recommendations"]) == expected_count
    assert outfit_ids(body) == [
        (top["id"], bottom["id"], shoes["id"]) for top in tops[:expected_count]
    ]


@pytest.mark.parametrize("changes", [
    {"season": "monsoon"}, {"occasion": "vacation"},
    {"formality_min": 0}, {"formality_min": 6},
    {"formality_max": 0}, {"formality_max": 6},
    {"formality_min": 4, "formality_max": 3},
    {"formality_min": 2.5}, {"formality_max": 4.5},
    {"formality_min": True}, {"formality_max": False},
    {"formality_min": "3"}, {"formality_max": 4.0},
    {"formality_min": None}, {"season": None}, {"occasion": None},
    {"limit": 0}, {"limit": 11}, {"limit": 1.5},
    {"limit": True}, {"limit": "3"}, {"limit": None},
    {"preferred_colors": ["white"]}, {"wardrobe": [{"id": 999}]},
])
def test_invalid_request_returns_422(client, changes):
    response = client.post(URL, json=CONTEXT | changes)
    assert response.status_code == 422
    if changes == {"formality_min": 4, "formality_max": 3}:
        assert "formality_min must be less than or equal to formality_max" in response.text


@pytest.mark.parametrize("field", ["occasion", "season", "formality_min", "formality_max"])
def test_context_fields_are_required(client, field):
    request = {key: value for key, value in CONTEXT.items() if key != field}
    assert client.post(URL, json=request).status_code == 422


def test_empty_wardrobe_returns_200_and_does_not_create_profile(client):
    response = client.post(URL, json=CONTEXT)
    assert response.status_code == 200
    assert response.json() == {
        "recommendations": [], "eligible_item_count": 0,
        "candidate_count": 0, "profile_applied": False,
    }
    assert client.get("/api/v1/profile").status_code == 404


@pytest.mark.parametrize("changes", [
    {"seasons": ["summer"]}, {"occasions": ["casual"]},
    {"formality_level": 2}, {"formality_level": 5},
])
def test_filters_are_hard_and_never_relaxed_for_missing_footwear(client, make_item, changes):
    make_item("top")
    make_item("bottom")
    make_item("dress")
    make_item("footwear", **changes)
    body = client.post(URL, json=CONTEXT).json()
    assert body["recommendations"] == []
    assert body["candidate_count"] == 0
    assert body["eligible_item_count"] == 3


def test_all_filtered_out_returns_zero_counts(client, scenario):
    response = client.post(URL, json=CONTEXT | {"season": "summer"})
    assert response.status_code == 200
    assert response.json()["eligible_item_count"] == 0
    assert response.json()["candidate_count"] == 0
    assert response.json()["recommendations"] == []


def test_missing_bottom_does_not_construct_incomplete_outfit(client, make_item):
    make_item("top")
    make_item("footwear")
    body = client.post(URL, json=CONTEXT).json()
    assert body["recommendations"] == []
    assert body["eligible_item_count"] == 2


def test_profile_changes_ranking_and_exact_scores(client, scenario):
    assert client.put("/api/v1/profile", json={
        "preferred_colors": ["white", "navy"], "disliked_colors": ["orange"],
    }).status_code == 200
    body = client.post(URL, json=CONTEXT).json()
    assert body["profile_applied"] is True
    assert [outfit["score"] for outfit in body["recommendations"]] == [11.5, 6.5]
    assert outfit_ids(body)[0][0] == scenario[0]["id"]
    assert body["recommendations"][1]["score_breakdown"]["disliked_colors"] == -3
    # Reverse the color preferences and verify that scores, not insertion order, rank first.
    client.put("/api/v1/profile", json={"preferred_colors": ["orange"], "disliked_colors": ["white"]})
    reversed_body = client.post(URL, json=CONTEXT).json()
    assert outfit_ids(reversed_body)[0][0] == scenario[3]["id"]
    assert [outfit["score"] for outfit in reversed_body["recommendations"]] == [9.5, 4.5]


def test_secondary_color_preferences_and_non_color_fields_are_ignored(client, make_item):
    make_item("dress", primary_color="white", secondary_color="blue")
    make_item("footwear", primary_color="brown", secondary_color="orange")
    client.put("/api/v1/profile", json={"preferred_colors": ["blue"], "disliked_colors": ["orange"]})
    baseline = client.post(URL, json=CONTEXT).json()
    breakdown = baseline["recommendations"][0]["score_breakdown"]
    assert breakdown["preferred_colors"] == 2
    assert breakdown["disliked_colors"] == -3
    client.put("/api/v1/profile", json={
        "preferred_colors": ["blue"], "disliked_colors": ["orange"],
        "hair_color": "red", "eye_color": "green", "style_preferences": "No dresses",
        "design_preferences": "Only black clothes", "common_occasions": ["exercise"],
    })
    assert client.post(URL, json=CONTEXT).json() == baseline


def test_empty_saved_profile_is_applied_without_color_scores(client, scenario):
    client.put("/api/v1/profile", json={})
    body = client.post(URL, json=CONTEXT).json()
    assert body["profile_applied"] is True
    assert len(body["recommendations"]) == 2
    assert all(outfit["score"] == 7.5 for outfit in body["recommendations"])


def test_cross_structure_ties_use_separates_then_category_ordered_ids(client, make_item):
    dress = make_item("dress", primary_color="purple", formality_level=1)
    shoe = make_item("footwear", primary_color="blue", formality_level=1)
    top = make_item("top", primary_color="red", formality_level=1)
    bottom = make_item("bottom", primary_color="green", formality_level=1)
    body = client.post(URL, json=CONTEXT | {"formality_min": 1, "formality_max": 5}).json()
    assert [outfit["score"] for outfit in body["recommendations"]] == [0, 0]
    assert outfit_ids(body) == [(top["id"], bottom["id"], shoe["id"]), (dress["id"], shoe["id"])]


def test_recommendations_use_current_wardrobe_and_never_return_deleted_records(client, scenario):
    deleted = scenario[0]["id"]
    assert client.delete(f"/api/v1/clothing-items/{deleted}").status_code == 204
    body = client.post(URL, json=CONTEXT).json()
    assert body["candidate_count"] == 1
    assert outfit_ids(body) == [(scenario[3]["id"], scenario[1]["id"], scenario[2]["id"])]
    assert client.patch(f'/api/v1/clothing-items/{scenario[2]["id"]}',
                        json={"occasions": ["casual"]}).status_code == 200
    assert client.post(URL, json=CONTEXT).json()["recommendations"] == []


@pytest.mark.parametrize("with_profile", [False, True])
def test_repeated_requests_are_identical_read_only_database_and_images(
    client, scenario, db_engine, upload_directory, monkeypatch, with_profile,
):
    if with_profile:
        client.put("/api/v1/profile", json={
            "preferred_colors": ["white"], "disliked_colors": ["orange"],
            "common_occasions": ["work"], "style_preferences": "Simple",
        })
    database_before = snapshot_database(db_engine)
    images_before = snapshot_images(upload_directory)
    sql_statements = []

    def record_sql(connection, cursor, statement, parameters, execution_context, executemany):
        sql_statements.append(statement.strip().split()[0].upper())

    def forbid_commit(session):
        raise AssertionError("Recommendation generation must not commit.")

    event.listen(db_engine, "before_cursor_execute", record_sql)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(Session, "commit", forbid_commit)
            first = client.post(URL, json=CONTEXT)
            second = client.post(URL, json=CONTEXT)
        assert first.status_code == second.status_code == 200
        assert first.json() == second.json()
    finally:
        event.remove(db_engine, "before_cursor_execute", record_sql)
    assert sql_statements
    assert set(sql_statements) <= {"SELECT"}
    assert snapshot_database(db_engine) == database_before
    assert snapshot_images(upload_directory) == images_before


def test_openapi_describes_request_and_response_without_database_details(client):
    spec = client.get("/openapi.json").json()
    operation = spec["paths"][URL]["post"]
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/RecommendationRequest",
    )
    assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/RecommendationResponse",
    )
    request = spec["components"]["schemas"]["RecommendationRequest"]
    assert set(request["required"]) == {"occasion", "season", "formality_min", "formality_max"}
    assert request["properties"]["limit"]["default"] == 3
