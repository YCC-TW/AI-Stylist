"""Safe OpenAI preflight. Offline by default; --live explicitly permits paid requests."""
import argparse
import json
import logging
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from pydantic import ValidationError

from app.core.config import Settings, get_settings, openai_key_status
from app.services import ai_interpreter
from app.services.openai_errors import FailureCategory, classify_error, response_failure

STRUCTURED_PROMPT = (
    "I have a software engineering interview and want to look professional but not too formal."
)
MESSAGES = {
    FailureCategory.MISSING_KEY: (
        "CONFIGURATION ERROR", "No API key configured. Set it privately in backend/.env.",
    ),
    FailureCategory.PLACEHOLDER_KEY: (
        "CONFIGURATION ERROR", "API key appears to be a placeholder. Replace it privately in backend/.env.",
    ),
    FailureCategory.AUTHENTICATION: (
        "AUTHENTICATION ERROR", "API key rejected by OpenAI. Check or replace the key in the API platform.",
    ),
    FailureCategory.QUOTA: (
        "RATE LIMIT / QUOTA ERROR", "Insufficient API quota. Check project billing, credits, and spending limits.",
    ),
    FailureCategory.RATE_LIMIT: (
        "RATE LIMIT / QUOTA ERROR", "API rate limit reached. Wait and review project rate limits.",
    ),
    FailureCategory.MODEL_REQUEST: (
        "MODEL ACCESS / REQUEST ERROR", "Check configured model access, project permissions, and request compatibility.",
    ),
    FailureCategory.TIMEOUT: (
        "TIMEOUT", "Request timed out. Check connectivity/service status; review the configured timeout.",
    ),
    FailureCategory.CONNECTION: (
        "NETWORK / CONNECTION ERROR", "Could not connect. Check network, proxy, firewall, and TLS configuration.",
    ),
    FailureCategory.PROVIDER_SERVICE: (
        "PROVIDER SERVICE ERROR", "OpenAI service unavailable. Check service status and retry later.",
    ),
    FailureCategory.REFUSAL: (
        "REFUSAL / INCOMPLETE RESPONSE", "The model refused the request. No interpretation was accepted.",
    ),
    FailureCategory.INCOMPLETE: (
        "REFUSAL / INCOMPLETE RESPONSE", "Response did not complete. No partial result was accepted.",
    ),
    FailureCategory.INVALID_OUTPUT: (
        "STRUCTURED OUTPUT ERROR", "Required output was missing or invalid. Check schema/model compatibility.",
    ),
    FailureCategory.UNKNOWN: (
        "UNKNOWN OPENAI ERROR", "The check failed unexpectedly. No provider details were displayed.",
    ),
}


def safe_display(value: str, settings: Settings) -> str:
    # Defense in depth if a credential was accidentally pasted into another setting
    # or echoed in a mocked/malformed summary. Never display key fragments.
    secret = settings.openai_api_key
    if secret is not None and secret.get_secret_value().strip():
        for token in {secret.get_secret_value(), secret.get_secret_value().strip()}:
            value = value.replace(token, "[redacted]")
    # Escape terminal controls and line breaks rather than allowing log injection.
    return json.dumps(value, ensure_ascii=True)[1:-1]


def show_failure(category: FailureCategory) -> None:
    label, guidance = MESSAGES[category]
    print(f"{label} [{category.value}]: {guidance}")


def check_connectivity(settings: Settings) -> None:
    """Same SDK/client settings as production; no raw response ever printed."""
    with ai_interpreter.OpenAI(
        api_key=settings.openai_api_key.get_secret_value().strip(),
        base_url="https://api.openai.com/v1",
        timeout=settings.openai_timeout_seconds,
        max_retries=0,
    ) as client:
        response = client.responses.create(
            model=settings.openai_model,
            input="Reply with exactly OK.",
            store=False,
            max_output_tokens=256,
        )
    failure = response_failure(response)
    if failure is not None:
        raise ai_interpreter.AIInterpretationUnavailable(failure)
    if not isinstance(getattr(response, "output_text", None), str) or not response.output_text.strip():
        raise ai_interpreter.AIInterpretationUnavailable(FailureCategory.INVALID_OUTPUT)


def run_checks(*, live: bool, structured: bool) -> int:
    try:
        settings = get_settings()
    except ValidationError:
        print("CONFIGURATION ERROR: Invalid backend settings. Check model/timeout and restart the backend.")
        return 2
    status = openai_key_status(settings.openai_api_key)
    print("OpenAI configuration\n--------------------")
    print(f"API key configured: {'no' if status == 'missing' else 'yes'}")
    print(f"Placeholder key detected: {'yes' if status == 'placeholder' else 'no'}")
    print(f"Model: {safe_display(settings.openai_model, settings)}")
    print(f"Timeout: {settings.openai_timeout_seconds:g} seconds")
    if not live:
        print("Live API check: not requested")
    if status != "configured":
        show_failure(FailureCategory.MISSING_KEY if status == "missing" else FailureCategory.PLACEHOLDER_KEY)
        if live:
            print("Live API checks: not run (configuration must be corrected first)")
        return 2
    if not live:
        return 0
    try:
        check_connectivity(settings)
        print("PASS: OpenAI Responses API request succeeded")
    except Exception as error:
        # Local diagnostics must never dump an exception or traceback, even for an
        # unexpected SDK/configuration failure. Do not catch KeyboardInterrupt.
        show_failure(error.category if isinstance(error, ai_interpreter.AIInterpretationUnavailable)
                     else classify_error(error))
        if structured:
            print("Structured interpretation: not run (connectivity check failed)")
        return 1
    if not structured:
        print("Structured interpretation: not requested")
        return 0
    try:
        result = ai_interpreter.interpret_request(STRUCTURED_PROMPT, settings)
    except Exception as error:
        show_failure(error.category if isinstance(error, ai_interpreter.AIInterpretationUnavailable)
                     else classify_error(error))
        return 1
    print("PASS: Structured interpretation validated")
    print(f"occasion: {result.occasion.value}")
    print(f"formality: {result.formality_min}-{result.formality_max}")
    print(f"summary: {safe_display(result.summary, settings)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Explicitly permit a paid OpenAI connectivity request.")
    parser.add_argument("--structured", action="store_true",
                        help="After connectivity succeeds, also call the production interpreter. Requires --live.")
    args = parser.parse_args(argv)
    if args.structured and not args.live:
        parser.error("--structured requires --live; no request was sent")
    # Override even OPENAI_LOG=debug for this local diagnostic invocation.
    # Restore process logging for callers/tests; production logging is unchanged.
    previous_disable = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        return run_checks(live=args.live, structured=args.structured)
    except Exception:
        print("CONFIGURATION / DIAGNOSTIC ERROR: Check backend settings. Details suppressed for safety.")
        return 2
    finally:
        logging.disable(previous_disable)


if __name__ == "__main__":
    raise SystemExit(main())
