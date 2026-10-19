"""Allowlisted diagnostics only; never stringify provider exceptions or payloads."""
from enum import StrEnum

import openai
from pydantic import ValidationError


class FailureCategory(StrEnum):
    MISSING_KEY = "missing_key"
    PLACEHOLDER_KEY = "placeholder_key"
    AUTHENTICATION = "authentication"
    QUOTA = "quota"
    RATE_LIMIT = "rate_limit"
    MODEL_REQUEST = "model_request"
    TIMEOUT = "timeout"
    CONNECTION = "connection"
    PROVIDER_SERVICE = "provider_service"
    REFUSAL = "refusal"
    INCOMPLETE = "incomplete"
    INVALID_OUTPUT = "invalid_output"
    UNKNOWN = "unknown"


def classify_error(error: Exception) -> FailureCategory:
    if isinstance(error, openai.APITimeoutError):
        return FailureCategory.TIMEOUT
    if isinstance(error, openai.APIConnectionError):
        return FailureCategory.CONNECTION
    if isinstance(error, openai.AuthenticationError):
        return FailureCategory.AUTHENTICATION
    if isinstance(error, openai.RateLimitError):
        return (FailureCategory.QUOTA if error.code == "insufficient_quota"
                else FailureCategory.RATE_LIMIT)
    if isinstance(error, (openai.BadRequestError, openai.PermissionDeniedError,
                          openai.NotFoundError, openai.UnprocessableEntityError)):
        return FailureCategory.MODEL_REQUEST
    if isinstance(error, openai.InternalServerError):
        return FailureCategory.PROVIDER_SERVICE
    if isinstance(error, openai.ContentFilterFinishReasonError):
        return FailureCategory.REFUSAL
    if isinstance(error, openai.LengthFinishReasonError):
        return FailureCategory.INCOMPLETE
    if isinstance(error, (openai.APIResponseValidationError, ValidationError, ValueError)):
        return FailureCategory.INVALID_OUTPUT
    return FailureCategory.UNKNOWN


def response_failure(response: object) -> FailureCategory | None:
    """Inspect only status and refusal tags; never surface provider free text."""
    for output in getattr(response, "output", None) or []:
        if getattr(output, "type", None) == "message":
            for content in getattr(output, "content", None) or []:
                if getattr(content, "type", None) == "refusal":
                    return FailureCategory.REFUSAL
    if getattr(response, "status", None) != "completed":
        return FailureCategory.INCOMPLETE
    return None
