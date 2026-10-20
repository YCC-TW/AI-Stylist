from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.services import ai_explainer, ai_interpreter, recommendations
from tests.integration.test_recommendations_api import (
    make_item, scenario, snapshot_database, snapshot_images,
)
from tests.unit.test_ai_interpreter import INTERPRETATION

URL = "/api/v1/ai/recommendations"
REQUEST = {"prompt": "Interview, professional but not overdressed.", "season": "fall", "limit": 3}


@pytest.fixture
def ai(client, monkeypatch):
    settings = Settings(_env_file=None, openai_api_key="test-only-not-a-real-credential")
    client.app.dependency_overrides[get_settings] = lambda: settings
    factory = MagicMock()
    parse = factory.return_value.__enter__.return_value.responses.parse
    parse.return_value = SimpleNamespace(status="completed", output_parsed=INTERPRETATION)
    monkeypatch.setattr(ai_interpreter, "OpenAI", factory)
    # These interpreter regressions exercise the optional explanation fallback.
    monkeypatch.setattr(ai_explainer, "explain_outfits", MagicMock(
        side_effect=ai_explainer.AIExplanationUnavailable(),
    ))
    return parse


@pytest.mark.parametrize("changes", [
    {"prompt": ""}, {"prompt": " \n "}, {"prompt": "x" * 1001}, {"prompt": None},
    {"prompt": 123}, {"season": "monsoon"}, {"season": None},
    {"limit": 0}, {"limit": 11}, {"limit": True}, {"limit": 3.0}, {"limit": "3"},
    {"limit": None}, {"items": [{"id": 999}]}, {"occasion": "interview"},
    {"formality_min": 1}, {"profile": {}},
])
def test_invalid_request_returns_422_without_calling_provider(client, ai, changes):
    assert client.post(URL, json=REQUEST | changes).status_code == 422
    ai.assert_not_called()


@pytest.mark.parametrize("field", ["prompt", "season"])
def test_required_context(client, ai, field):
    assert client.post(URL, json={k: v for k, v in REQUEST.items() if k != field}).status_code == 422
    ai.assert_not_called()


def test_valid_request_calls_exact_task_h_engine_and_matches_manual(client, ai, scenario, monkeypatch):
    spy = MagicMock(wraps=recommendations.recommend_outfits)
    monkeypatch.setattr(recommendations, "recommend_outfits", spy)
    request = REQUEST | {"prompt": "  Interview please  ", "limit": 1}
    response = client.post(URL, json=request)
    assert response.status_code == 200
    body = response.json()
    expected_context = {"occasion": "interview", "season": "fall", "formality_min": 3, "formality_max": 4, "limit": 1}
    assert body["interpretation"] == INTERPRETATION
    assert body["context"] == expected_context
    assert set(body) == {"interpretation", "context", "result", "explanation_status", "explanations"}
    spy.assert_called_once()
    assert spy.call_args.args[1].model_dump(mode="json") == expected_context
    assert ai.call_args.kwargs["input"] == [{"role": "user", "content": "Interview please"}]
    assert body["result"] == client.post("/api/v1/recommendations", json=expected_context).json()
    assert len(body["result"]["recommendations"]) == 1
    for outfit in body["result"]["recommendations"]:
        for item in outfit["items"]:
            assert item in scenario


def test_preferences_stay_local_and_task_h_scoring_is_unchanged(client, ai, scenario):
    client.put("/api/v1/profile", json={
        "preferred_colors": ["white", "navy"], "disliked_colors": ["orange"],
        "hair_color": "PRIVATE_HAIR", "eye_color": "PRIVATE_EYES",
        "style_preferences": "PRIVATE_STYLE", "design_preferences": "PRIVATE_DESIGN",
        "common_occasions": ["work"],
    })
    body = client.post(URL, json=REQUEST).json()
    assert [outfit["score"] for outfit in body["result"]["recommendations"]] == [11.5, 6.5]
    assert body["result"]["profile_applied"] is True
    sent = ai.call_args.kwargs
    assert set(sent) == {"model", "instructions", "input", "text_format", "store", "max_output_tokens"}
    assert sent["input"] == [{"role": "user", "content": REQUEST["prompt"]}]
    for private in ["PRIVATE_HAIR", "PRIVATE_EYES", "PRIVATE_STYLE", "PRIVATE_DESIGN", "White Oxford Shirt", "Brown Loafers", "/image"]:
        assert private not in str(sent)


@pytest.mark.parametrize("changes", [
    {"seasons": ["summer"]}, {"occasions": ["casual"]},
    {"formality_level": 2}, {"formality_level": 5},
])
def test_interpretation_cannot_bypass_task_h_hard_filters(client, ai, make_item, changes):
    make_item("top")
    make_item("bottom")
    make_item("dress")
    make_item("footwear", **changes)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    assert response.json()["result"]["recommendations"] == []
    assert response.json()["interpretation"] == INTERPRETATION


def test_selected_season_is_not_overridden_and_default_limit(client, ai, scenario):
    response = client.post(URL, json={"prompt": "Interview in summer", "season": "winter"})
    assert response.status_code == 200
    assert response.json()["context"]["season"] == "winter"
    assert response.json()["context"]["limit"] == 3
    assert response.json()["result"]["eligible_item_count"] == 0


@pytest.mark.parametrize("parsed", [
    INTERPRETATION | {"items": [{"id": 999}]},
    INTERPRETATION | {"season": "summer"},
    INTERPRETATION | {"occasion": "invented"},
    INTERPRETATION | {"formality_min": 5},
    None,
])
def test_invalid_ai_output_fails_closed_without_running_engine(client, ai, monkeypatch, parsed):
    ai.return_value.output_parsed = parsed
    engine = MagicMock()
    monkeypatch.setattr(recommendations, "recommend_outfits", engine)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 503
    assert response.json() == {"detail": ai_interpreter.UNAVAILABLE_MESSAGE}
    engine.assert_not_called()


def test_provider_error_does_not_leak_internals(client, ai, caplog):
    ai.side_effect = ValueError("PRIVATE_PROVIDER_DETAIL test-only-not-a-real-credential")
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 503
    assert response.json() == {"detail": ai_interpreter.UNAVAILABLE_MESSAGE}
    assert "PRIVATE_PROVIDER_DETAIL" not in response.text + caplog.text
    assert "test-only-not-a-real-credential" not in response.text + caplog.text


@pytest.mark.parametrize("key", [None, "", "sk-your-real-key", "changeme"])
def test_missing_key_affects_only_ai_endpoint(client, scenario, key):
    client.app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, openai_api_key=key)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 503
    assert response.json() == {"detail": ai_interpreter.UNAVAILABLE_MESSAGE}
    assert client.get("/api/v1/health").status_code == 200
    assert len(client.get("/api/v1/clothing-items").json()) == 4
    assert client.put("/api/v1/profile", json={}).status_code == 200
    assert client.get("/api/v1/profile").status_code == 200
    assert client.post("/api/v1/recommendations", json={
        "occasion": "interview", "season": "fall", "formality_min": 3, "formality_max": 4,
    }).status_code == 200


@pytest.mark.parametrize("with_profile", [False, True])
def test_stateless_read_only_repeatable_requests(client, ai, scenario, db_engine, upload_directory, monkeypatch, with_profile):
    if with_profile:
        client.put("/api/v1/profile", json={"preferred_colors": ["white"]})
    before_db = snapshot_database(db_engine)
    before_images = snapshot_images(upload_directory)
    def forbid_commit(session):
        raise AssertionError("AI recommendations must not commit")
    monkeypatch.setattr(Session, "commit", forbid_commit)
    first = client.post(URL, json=REQUEST)
    second = client.post(URL, json=REQUEST)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert snapshot_database(db_engine) == before_db
    assert snapshot_images(upload_directory) == before_images
    assert ai.call_count == 2


def test_empty_wardrobe_returns_interpretation_and_zero_results(client, ai):
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    assert response.json()["interpretation"] == INTERPRETATION
    assert response.json()["result"] == {
        "recommendations": [], "eligible_item_count": 0, "candidate_count": 0, "profile_applied": False,
    }


def test_openapi_reuses_existing_recommendation_schemas(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    fields = schemas["AIRecommendationResponse"]["properties"]
    assert fields["context"]["$ref"].endswith("/RecommendationRequest")
    assert fields["result"]["$ref"].endswith("/RecommendationResponse")
    assert "openai_api_key" not in str(schemas)
