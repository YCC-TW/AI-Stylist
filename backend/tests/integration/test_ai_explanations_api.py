import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.services import ai_explainer, ai_interpreter, recommendations
from tests.integration.test_recommendations_api import (
    make_item, scenario, snapshot_database, snapshot_images,
)
from tests.unit.test_ai_interpreter import FAKE_KEY, INTERPRETATION
from tests.unit.test_ai_explainer import TEXT
from tests.unit.test_openai_diagnostics import make_error

URL = "/api/v1/ai/recommendations"
REQUEST = {"prompt": "Interview please", "season": "fall", "limit": 3}


@pytest.fixture
def providers(client, monkeypatch):
    client.app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, openai_api_key=FAKE_KEY,
    )
    interpreter = MagicMock()
    interpretation_parse = interpreter.return_value.__enter__.return_value.responses.parse
    interpretation_parse.return_value = SimpleNamespace(status="completed", output_parsed=INTERPRETATION)
    explainer = MagicMock()
    explanation_parse = explainer.return_value.__enter__.return_value.responses.parse
    def respond(**kwargs):
        payload = json.loads(kwargs["input"][0]["content"])
        return SimpleNamespace(status="completed", output_parsed={"explanations": [
            {"rank": outfit["rank"], "explanation": f"Rank {outfit['rank']}. {TEXT}"}
            for outfit in reversed(payload["outfits"])
        ]})
    explanation_parse.side_effect = respond
    monkeypatch.setattr(ai_interpreter, "OpenAI", interpreter)
    monkeypatch.setattr(ai_explainer, "OpenAI", explainer)
    return interpretation_parse, explanation_parse, explainer


def test_full_flow_is_ordered_batched_and_identical_to_manual(client, providers, scenario, monkeypatch):
    steps = []
    original = recommendations.recommend_outfits
    def engine(*args):
        assert providers[0].call_count == 1
        providers[1].assert_not_called()
        steps.append("engine")
        return original(*args)
    monkeypatch.setattr(recommendations, "recommend_outfits", engine)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    body = response.json()
    assert steps == ["engine"]
    assert body["explanation_status"] == "available"
    assert [entry["rank"] for entry in body["explanations"]] == [1, 2]
    assert body["explanations"][0]["explanation"].startswith("Rank 1.")
    providers[0].assert_called_once()
    providers[1].assert_called_once()
    payload = json.loads(providers[1].call_args.kwargs["input"][0]["content"])
    assert len(payload["outfits"]) == 2
    for sent, outfit in zip(payload["outfits"], body["result"]["recommendations"]):
        assert sent["score"] == outfit["score"]
        assert sent["score_breakdown"] == outfit["score_breakdown"]
        assert [item["name"] for item in sent["items"]] == [item["name"] for item in outfit["items"]]
    monkeypatch.setattr(recommendations, "recommend_outfits", original)
    assert client.post("/api/v1/recommendations", json=body["context"]).json() == body["result"]
    assert providers[0].call_count == providers[1].call_count == 1


def test_profile_and_unselected_metadata_never_leak(client, providers, scenario):
    client.put("/api/v1/profile", json={
        "preferred_colors": ["white", "navy", "pink"], "disliked_colors": ["orange"],
        "hair_color": "PRIVATE_HAIR", "eye_color": "PRIVATE_EYES",
        "style_preferences": "PRIVATE_STYLE", "design_preferences": "PRIVATE_DESIGN",
    })
    result = client.post(URL, json=REQUEST | {"limit": 1}).json()
    assert result["explanation_status"] == "available"
    sent = providers[1].call_args.kwargs
    payload = json.loads(sent["input"][0]["content"])
    assert payload["preferred_colors"] == ["navy", "white"]
    assert payload["disliked_colors"] == []
    for forbidden in ("PRIVATE_", "Orange Shirt", "image", "filename", "notes", "created_at",
                      "database_url", FAKE_KEY, '"id"', "pink"):
        assert forbidden not in json.dumps(payload)
    assert providers[0].call_args.kwargs["input"] == [{"role": "user", "content": REQUEST["prompt"]}]


@pytest.mark.parametrize("kind", ["timeout", "authentication", "rate_limit", "quota", "invalid_output",
                                 "connection", "provider_service", "refusal", "unknown"])
def test_explanation_failure_keeps_http_200_and_exact_outfits(client, providers, scenario, kind, caplog):
    providers[1].side_effect = make_error(kind)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    body = response.json()
    assert body["explanation_status"] == "unavailable"
    assert body["explanations"] == []
    assert body["result"] == client.post("/api/v1/recommendations", json=body["context"]).json()
    assert len(body["result"]["recommendations"]) == 2
    assert FAKE_KEY not in response.text + caplog.text
    assert "PRIVATE_PROVIDER_DATA" not in response.text + caplog.text
    providers[1].assert_called_once()


@pytest.mark.parametrize("ranks", [[1], [1, 1], [1, 2, 3]])
def test_invalid_mapping_discards_all_explanations_not_outfits(client, providers, scenario, ranks):
    providers[1].side_effect = None
    providers[1].return_value = SimpleNamespace(status="completed", output_parsed={
        "explanations": [{"rank": rank, "explanation": TEXT} for rank in ranks],
    })
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    assert response.json()["explanation_status"] == "unavailable"
    assert response.json()["explanations"] == []
    assert len(response.json()["result"]["recommendations"]) == 2


@pytest.mark.parametrize("empty_wardrobe", [True, False])
def test_no_result_never_calls_explainer(client, providers, make_item, empty_wardrobe):
    if not empty_wardrobe:
        make_item("top")
        make_item("bottom")
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 200
    assert response.json()["result"]["recommendations"] == []
    assert response.json()["explanation_status"] == "not_applicable"
    assert response.json()["explanations"] == []
    providers[2].assert_not_called()


def test_interpreter_failure_remains_503_and_skips_both_downstream_stages(client, providers, monkeypatch):
    providers[0].side_effect = make_error("timeout")
    engine = MagicMock()
    monkeypatch.setattr(recommendations, "recommend_outfits", engine)
    response = client.post(URL, json=REQUEST)
    assert response.status_code == 503
    assert response.json() == {"detail": ai_interpreter.UNAVAILABLE_MESSAGE}
    engine.assert_not_called()
    providers[2].assert_not_called()


def test_invalid_user_input_calls_neither_provider(client, providers):
    assert client.post(URL, json=REQUEST | {"limit": 11}).status_code == 422
    providers[0].assert_not_called()
    providers[2].assert_not_called()


@pytest.mark.parametrize("with_profile", [False, True])
def test_success_is_read_only_repeatable_and_creates_no_history(
    client, providers, scenario, db_engine, upload_directory, monkeypatch, with_profile,
):
    if with_profile:
        client.put("/api/v1/profile", json={"preferred_colors": ["white"]})
    before_db = snapshot_database(db_engine)
    before_images = snapshot_images(upload_directory)
    def forbidden_commit(*args):
        raise AssertionError("Must not persist explanation or recommendations")
    monkeypatch.setattr(Session, "commit", forbidden_commit)
    first = client.post(URL, json=REQUEST)
    second = client.post(URL, json=REQUEST)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert first.json()["explanation_status"] == "available"
    assert snapshot_database(db_engine) == before_db
    assert snapshot_images(upload_directory) == before_images
    assert providers[0].call_count == providers[1].call_count == 2
