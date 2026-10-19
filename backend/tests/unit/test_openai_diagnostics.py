"""Offline diagnostics: every provider call is mocked, including --live."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx2 as httpx
import openai
from pydantic import SecretStr
import pytest

from app.core.config import Settings, openai_key_status
from app.services import ai_interpreter
from app.services.openai_errors import FailureCategory, classify_error
from scripts import check_openai
from tests.unit.test_ai_interpreter import FAKE_KEY, INTERPRETATION


@pytest.mark.parametrize("key,expected", [
    (None, "missing"), ("", "missing"), ("   ", "missing"),
    ("sk-your-real-key", "placeholder"), ("sk-your-key-here", "placeholder"),
    ("sk-...", "placeholder"), ("your-api-key", "placeholder"),
    ("changeme", "placeholder"), ("  CHANGEME  ", "placeholder"),
    ("YOUR_API_KEY", "placeholder"),
    ("<real key from OpenAI API platform>", "placeholder"),
    (FAKE_KEY, "configured"), ("a-future-format-not-in-the-example-list", "configured"),
])
def test_key_status_rejects_only_missing_and_known_examples(key, expected):
    assert openai_key_status(SecretStr(key) if key is not None else None) == expected


@pytest.fixture
def diagnostic(monkeypatch):
    settings = Settings(_env_file=None, openai_api_key=FAKE_KEY)
    factory = MagicMock()
    sdk = factory.return_value.__enter__.return_value
    sdk.responses.create.return_value = SimpleNamespace(status="completed", output_text="OK")
    sdk.responses.parse.return_value = SimpleNamespace(status="completed", output_parsed=INTERPRETATION)
    monkeypatch.setattr(check_openai, "get_settings", lambda: settings)
    monkeypatch.setattr(ai_interpreter, "OpenAI", factory)
    return settings, factory, sdk


def test_default_is_offline_and_never_displays_key(diagnostic, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("Default diagnostics must be offline")
    monkeypatch.setattr("socket.socket.connect", forbidden)
    assert check_openai.main([]) == 0
    output = capsys.readouterr()
    assert "API key configured: yes" in output.out
    assert "Placeholder key detected: no" in output.out
    assert "Live API check: not requested" in output.out
    assert FAKE_KEY not in output.out + output.err
    diagnostic[1].assert_not_called()


@pytest.mark.parametrize("key", [None, "", "sk-your-real-key", "changeme"])
@pytest.mark.parametrize("live", [False, True])
def test_invalid_configuration_never_constructs_client(diagnostic, key, live, capsys):
    diagnostic[0].openai_api_key = SecretStr(key) if key is not None else None
    assert check_openai.main(["--live", "--structured"] if live else []) == 2
    diagnostic[1].assert_not_called()
    output = capsys.readouterr().out
    assert "CONFIGURATION ERROR" in output
    if key:
        assert key not in output


def test_structured_requires_explicit_live_flag(diagnostic, capsys):
    with pytest.raises(SystemExit) as error:
        check_openai.main(["--structured"])
    assert error.value.code == 2
    assert "--structured requires --live" in capsys.readouterr().err
    diagnostic[1].assert_not_called()


def test_live_basic_calls_responses_with_bounded_cost(diagnostic, capsys):
    settings, factory, sdk = diagnostic
    assert check_openai.main(["--live"]) == 0
    factory.assert_called_once_with(
        api_key=FAKE_KEY, base_url="https://api.openai.com/v1", timeout=30, max_retries=0,
    )
    sdk.responses.create.assert_called_once_with(
        model=settings.openai_model, input="Reply with exactly OK.", store=False, max_output_tokens=256,
    )
    sdk.responses.parse.assert_not_called()
    assert "PASS: OpenAI Responses API request succeeded" in capsys.readouterr().out


def make_error(kind):
    request = httpx.Request("POST", "https://api.openai.com/v1/responses",
                           headers={"Authorization": f"Bearer {FAKE_KEY}"})
    message = f"{FAKE_KEY} PRIVATE_PROVIDER_DATA"
    status_errors = {
        "authentication": (openai.AuthenticationError, 401),
        "rate_limit": (openai.RateLimitError, 429),
        "quota": (openai.RateLimitError, 429),
        "model_request": (openai.BadRequestError, 400),
        "permission": (openai.PermissionDeniedError, 403),
        "not_found": (openai.NotFoundError, 404),
        "provider_service": (openai.InternalServerError, 500),
    }
    if kind in status_errors:
        cls, status = status_errors[kind]
        return cls(message, response=httpx.Response(status, request=request),
                   body={"code": "insufficient_quota" if kind == "quota" else "test",
                         "message": message})
    if kind == "timeout":
        return openai.APITimeoutError(request=request)
    if kind == "connection":
        return openai.APIConnectionError(message=message, request=request)
    if kind == "invalid_output":
        return ValueError(message)
    if kind == "refusal":
        return openai.ContentFilterFinishReasonError()
    return openai.OpenAIError(message)


ERROR_CASES = [
    ("authentication", FailureCategory.AUTHENTICATION),
    ("quota", FailureCategory.QUOTA), ("rate_limit", FailureCategory.RATE_LIMIT),
    ("timeout", FailureCategory.TIMEOUT), ("connection", FailureCategory.CONNECTION),
    ("model_request", FailureCategory.MODEL_REQUEST), ("permission", FailureCategory.MODEL_REQUEST),
    ("not_found", FailureCategory.MODEL_REQUEST), ("provider_service", FailureCategory.PROVIDER_SERVICE),
    ("invalid_output", FailureCategory.INVALID_OUTPUT), ("unknown", FailureCategory.UNKNOWN),
    ("refusal", FailureCategory.REFUSAL),
]


@pytest.mark.parametrize("kind,category", ERROR_CASES)
def test_cli_error_categories_never_dump_provider_details(diagnostic, capsys, kind, category):
    diagnostic[2].responses.create.side_effect = make_error(kind)
    assert check_openai.main(["--live", "--structured"]) == 1
    output = capsys.readouterr()
    assert check_openai.MESSAGES[category][0] in output.out
    assert f"[{category.value}]" in output.out
    assert "Structured interpretation: not run" in output.out
    for secret in (FAKE_KEY, "PRIVATE_PROVIDER_DATA", "Authorization", "Traceback"):
        assert secret not in output.out + output.err
    diagnostic[2].responses.parse.assert_not_called()


@pytest.mark.parametrize("kind,category", ERROR_CASES)
def test_production_logs_only_category_and_raises_safe_error(diagnostic, caplog, kind, category):
    diagnostic[2].responses.parse.side_effect = make_error(kind)
    with pytest.raises(ai_interpreter.AIInterpretationUnavailable) as caught:
        ai_interpreter.interpret_request("PRIVATE_USER_PROMPT", diagnostic[0])
    assert caught.value.category == category
    assert str(caught.value) == ai_interpreter.UNAVAILABLE_MESSAGE
    assert f"OpenAI interpretation failed: {category.value}" in caplog.text
    for value in (FAKE_KEY, "PRIVATE_PROVIDER_DATA", "PRIVATE_USER_PROMPT", "Authorization"):
        assert value not in caplog.text + str(caught.value)


def test_structured_diagnostic_uses_production_interpreter(diagnostic, monkeypatch, capsys):
    spy = MagicMock(wraps=ai_interpreter.interpret_request)
    monkeypatch.setattr(ai_interpreter, "interpret_request", spy)
    assert check_openai.main(["--live", "--structured"]) == 0
    spy.assert_called_once_with(check_openai.STRUCTURED_PROMPT, diagnostic[0])
    assert diagnostic[2].responses.parse.call_args.kwargs["text_format"] is ai_interpreter.AIRequestInterpretation
    assert diagnostic[2].responses.parse.call_args.kwargs["store"] is False
    assert diagnostic[1].call_count == 2
    output = capsys.readouterr()
    assert "PASS: Structured interpretation validated" in output.out
    assert "occasion: interview" in output.out
    assert "formality: 3-4" in output.out
    assert FAKE_KEY not in output.out + output.err


@pytest.mark.parametrize("parsed", [
    None, {}, INTERPRETATION | {"formality_min": 5}, INTERPRETATION | {"summary": " "},
])
def test_structured_diagnostic_rejects_missing_or_invalid_output(diagnostic, capsys, parsed):
    diagnostic[2].responses.parse.return_value.output_parsed = parsed
    assert check_openai.main(["--live", "--structured"]) == 1
    output = capsys.readouterr().out
    assert "STRUCTURED OUTPUT ERROR" in output
    assert "PASS: Structured interpretation validated" not in output


@pytest.mark.parametrize("step", ["create", "parse"])
@pytest.mark.parametrize("kind,category", [
    ("refusal", "refusal"), ("incomplete", "incomplete"),
])
def test_refusal_and_incomplete_results_fail_closed(diagnostic, capsys, step, kind, category):
    result = getattr(diagnostic[2].responses, step).return_value
    if kind == "incomplete":
        result.status = "incomplete"
    else:
        result.output = [SimpleNamespace(type="message", content=[
            SimpleNamespace(type="refusal", refusal=f"{FAKE_KEY} PRIVATE_REFUSAL"),
        ])]
    assert check_openai.main(["--live", "--structured"]) == 1
    output = capsys.readouterr()
    assert f"[{category}]" in output.out
    assert FAKE_KEY not in output.out + output.err
    assert "PRIVATE_REFUSAL" not in output.out + output.err


def test_cli_suppresses_sdk_debug_logs_and_redacts_accidental_echo(diagnostic, capsys, caplog):
    import logging
    diagnostic[0].openai_model = FAKE_KEY
    diagnostic[2].responses.parse.return_value.output_parsed = INTERPRETATION | {
        "summary": FAKE_KEY + "\n\x1b[31m",
    }
    def noisy_call(**kwargs):
        logging.getLogger("openai._base_client").critical(FAKE_KEY)
        return SimpleNamespace(status="completed", output_text="OK")
    diagnostic[2].responses.create.side_effect = noisy_call
    before = logging.root.manager.disable
    assert check_openai.main(["--live", "--structured"]) == 0
    assert logging.root.manager.disable == before
    output = capsys.readouterr()
    assert "[redacted]" in output.out
    assert FAKE_KEY not in output.out + output.err + caplog.text
    assert "\x1b" not in output.out


def test_invalid_settings_never_dump_validation_inputs(diagnostic, monkeypatch, capsys):
    def invalid_settings():
        return Settings(_env_file=None, openai_api_key=FAKE_KEY, openai_timeout_seconds=FAKE_KEY)
    monkeypatch.setattr(check_openai, "get_settings", invalid_settings)
    assert check_openai.main([]) == 2
    output = capsys.readouterr()
    assert "CONFIGURATION ERROR" in output.out
    assert FAKE_KEY not in output.out + output.err
    diagnostic[1].assert_not_called()


def test_unknown_local_failure_has_no_traceback(diagnostic, capsys):
    diagnostic[2].responses.create.side_effect = RuntimeError(FAKE_KEY)
    assert check_openai.main(["--live"]) == 1
    output = capsys.readouterr()
    assert "UNKNOWN OPENAI ERROR" in output.out
    assert FAKE_KEY not in output.out + output.err


def test_sdk_response_validation_error_is_classified():
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    error = openai.APIResponseValidationError(httpx.Response(200, request=request), body={})
    assert classify_error(error) == FailureCategory.INVALID_OUTPUT
