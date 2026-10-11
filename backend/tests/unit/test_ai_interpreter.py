import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx2 as httpx
import openai
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.models.enums import Occasion, FORMALITY_DESCRIPTIONS
from app.schemas.ai_recommendation import AIRecommendationRequest, AIRequestInterpretation
from app.services import ai_interpreter

INTERPRETATION = {
    "occasion": "interview", "formality_min": 3, "formality_max": 4,
    "summary": "Professional interview clothing without being overly formal.",
}
FAKE_KEY = "test-only-not-a-real-credential"


@pytest.fixture
def settings():
    return Settings(_env_file=None, openai_api_key=FAKE_KEY, openai_model="configured-model",
                    openai_timeout_seconds=12)


@pytest.fixture
def provider(monkeypatch):
    factory = MagicMock()
    client = factory.return_value.__enter__.return_value
    client.responses.parse.return_value = SimpleNamespace(
        status="completed", output_parsed=INTERPRETATION,
    )
    monkeypatch.setattr(ai_interpreter, "OpenAI", factory)
    return factory, client.responses.parse


def test_prompt_trimmed_and_default_limit():
    request = AIRecommendationRequest(prompt="  Interview please \n", season="fall")
    assert request.prompt == "Interview please"
    assert request.limit == 3


def test_instructions_use_only_controlled_context_and_no_private_reasoning():
    instructions = ai_interpreter.interpretation_instructions()
    for occasion in Occasion:
        assert occasion.value in instructions
    for description in FORMALITY_DESCRIPTIONS.values():
        assert description in instructions
    assert "not private reasoning" in instructions
    assert "3-4" in instructions


def test_valid_interpretation_and_minimal_provider_payload(settings, provider):
    factory, parse = provider
    result = ai_interpreter.interpret_request("Interview please", settings)
    assert result.model_dump(mode="json") == INTERPRETATION
    factory.assert_called_once_with(
        api_key=FAKE_KEY, base_url="https://api.openai.com/v1",
        timeout=12, max_retries=0,
    )
    parse.assert_called_once_with(
        model="configured-model", instructions=ai_interpreter.interpretation_instructions(),
        input=[{"role": "user", "content": "Interview please"}],
        text_format=AIRequestInterpretation, store=False, max_output_tokens=2048,
    )
    # Exact allowlist above excludes season/count, tools, profile, database and images.
    factory.return_value.__exit__.assert_called_once()


@pytest.mark.parametrize("changes", [
    {"occasion": "vacation"}, {"occasion": None},
    {"formality_min": 0}, {"formality_max": 6},
    {"formality_min": 4, "formality_max": 3},
    {"formality_min": True}, {"formality_max": 4.0}, {"formality_min": "3"},
    {"summary": ""}, {"summary": "   "}, {"summary": "x" * 301},
    {"items": [{"id": 999}]}, {"season": "summer"}, {"limit": 10},
])
def test_invalid_external_output_has_no_fallback(settings, provider, changes):
    _, parse = provider
    parse.return_value.output_parsed = INTERPRETATION | changes
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
        ai_interpreter.interpret_request("Interview please", settings)
    assert parse.call_count == 1


@pytest.mark.parametrize("parsed", [None, {}, "free form text", [], {"occasion": "interview"}])
def test_missing_or_malformed_output_is_unavailable(settings, provider, parsed):
    provider[1].return_value.output_parsed = parsed
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
        ai_interpreter.interpret_request("Interview please", settings)


@pytest.mark.parametrize("status", ["incomplete", "failed", "cancelled"])
def test_non_completed_response_is_never_used(settings, provider, status):
    provider[1].return_value.status = status
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
        ai_interpreter.interpret_request("Interview please", settings)


def test_constructed_pydantic_instance_is_revalidated(settings, provider):
    provider[1].return_value.output_parsed = AIRequestInterpretation.model_construct(
        **(INTERPRETATION | {"formality_min": 5})
    )
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
        ai_interpreter.interpret_request("Interview please", settings)


@pytest.mark.parametrize("key", [None, "", "   "])
def test_missing_key_never_creates_sdk_client(provider, key):
    settings = Settings(_env_file=None, openai_api_key=key)
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
        ai_interpreter.interpret_request("Interview please", settings)
    provider[0].assert_not_called()


@pytest.mark.parametrize("failure", ["network", "timeout", "rate", "auth", "service", "json"])
def test_provider_failures_are_sanitized(settings, provider, caplog, failure):
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    secret_message = FAKE_KEY + " private upstream details"
    errors = {
        "network": openai.APIConnectionError(message=secret_message, request=request),
        "timeout": openai.APITimeoutError(request=request),
        "rate": openai.RateLimitError(secret_message, response=httpx.Response(429, request=request), body=None),
        "auth": openai.AuthenticationError(secret_message, response=httpx.Response(401, request=request), body=None),
        "service": openai.InternalServerError(secret_message, response=httpx.Response(500, request=request), body=None),
        "json": ValueError(secret_message),
    }
    provider[1].side_effect = errors[failure]
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable) as error:
        ai_interpreter.interpret_request("PRIVATE USER TEXT", settings)
    assert str(error.value) == ai_interpreter.UNAVAILABLE_MESSAGE
    for private in [FAKE_KEY, "private upstream details", "PRIVATE USER TEXT"]:
        assert private not in caplog.text
        assert private not in str(error.value)
    assert provider[1].call_count == 1


def test_settings_hide_key_and_use_prefixed_overrides(monkeypatch):
    monkeypatch.setenv("AI_STYLIST_OPENAI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("AI_STYLIST_OPENAI_MODEL", "alternate-model")
    monkeypatch.setenv("AI_STYLIST_OPENAI_TIMEOUT_SECONDS", "9")
    configured = Settings(_env_file=None)
    assert configured.openai_model == "alternate-model"
    assert configured.openai_timeout_seconds == 9
    assert configured.openai_api_key.get_secret_value() == FAKE_KEY
    assert FAKE_KEY not in repr(configured)
    assert "openai_api_key" not in configured.model_dump()


@pytest.mark.parametrize("timeout", [0, 61, float("inf"), float("nan")])
def test_timeout_is_bounded(timeout):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, openai_timeout_seconds=timeout)


@pytest.mark.parametrize("output", [INTERPRETATION, {"occasion": "unknown"}, "not json", None])
def test_real_sdk_structured_parsing_with_mock_transport(settings, monkeypatch, output):
    sent = []

    def respond(request):
        sent.append(json.loads(request.content))
        content = ({"type": "refusal", "refusal": "declined"} if output is None else
                   {"type": "output_text", "text": output if isinstance(output, str) else json.dumps(output),
                    "annotations": []})
        return httpx.Response(200, json={
            "id": "resp_test", "object": "response", "created_at": 0, "status": "completed",
            "model": "configured-model", "output": [
                {"id": "msg_test", "type": "message", "role": "assistant",
                 "status": "completed", "content": [content]},
            ], "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
        })

    def factory(**kwargs):
        return openai.OpenAI(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(respond)))
    monkeypatch.setattr(ai_interpreter, "OpenAI", factory)
    if output == INTERPRETATION:
        assert ai_interpreter.interpret_request("Interview please", settings).occasion == "interview"
    else:
        with pytest.raises(ai_interpreter.AIInterpretationUnavailable):
            ai_interpreter.interpret_request("Interview please", settings)
    assert len(sent) == 1
    payload = sent[0]
    assert payload["input"] == [{"role": "user", "content": "Interview please"}]
    assert payload["store"] is False
    schema = payload["text"]["format"]
    assert schema["type"] == "json_schema" and schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert set(schema["schema"]["properties"]) == set(INTERPRETATION)
