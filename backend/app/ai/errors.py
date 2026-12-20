"""Provider-independent AI error taxonomy and safe error classification."""
import asyncio
from typing import Optional

from pydantic import ValidationError


class AIError(Exception):
    """Base error for all AI client operations. Never embeds secrets or raw prompts."""

    error_code: str = "ai_error"
    http_status_hint: int = 502
    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        provider: str = "unknown",
        model: str = "unknown",
        operation: str = "unknown",
        error_code: Optional[str] = None,
        http_status_hint: Optional[int] = None,
        retryable: Optional[bool] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.model = model
        self.operation = operation
        if error_code is not None:
            self.error_code = error_code
        if http_status_hint is not None:
            self.http_status_hint = http_status_hint
        if retryable is not None:
            self.retryable = retryable

    def __str__(self) -> str:
        return (
            f"[{self.error_code}] provider={self.provider} model={self.model} "
            f"operation={self.operation}: {self.message}"
        )


class AIConfigurationError(AIError):
    error_code = "configuration_error"
    http_status_hint = 500
    retryable = False


class AIAuthenticationError(AIError):
    error_code = "authentication_failed"
    http_status_hint = 401
    retryable = False


class AIRateLimitError(AIError):
    error_code = "rate_limited"
    http_status_hint = 429
    retryable = True


class AIProviderUnavailableError(AIError):
    error_code = "provider_unavailable"
    http_status_hint = 503
    retryable = True


class AITimeoutError(AIError):
    error_code = "request_timeout"
    http_status_hint = 504
    retryable = True


class AIInvalidStructuredOutputError(AIError):
    error_code = "invalid_structured_output"
    http_status_hint = 502
    retryable = False


class AIUnsupportedModelError(AIError):
    error_code = "unsupported_model"
    http_status_hint = 400
    retryable = False


class AIContentSafetyError(AIError):
    error_code = "content_safety_rejected"
    http_status_hint = 422
    retryable = False


class AIUnexpectedProviderError(AIError):
    error_code = "unexpected_provider_error"
    http_status_hint = 502
    retryable = False


def _class_name(exc: BaseException) -> str:
    return type(exc).__name__.lower()


def classify_provider_error(
    exc: BaseException,
    *,
    provider: str,
    model: str,
    operation: str,
) -> AIError:
    """Map provider/SDK exceptions into a safe, typed AIError without leaking secrets."""
    if isinstance(exc, AIError):
        return exc

    ctx = {"provider": provider, "model": model, "operation": operation}

    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return AITimeoutError("AI provider request timed out.", **ctx)

    if isinstance(exc, ValidationError):
        return AIInvalidStructuredOutputError(
            "AI response failed structured schema validation.", **ctx
        )

    cls = _class_name(exc)
    # Inspect lowercase message strictly for classification (never returned raw)
    raw_msg = str(exc).lower()

    if cls in {"deadlineexceeded", "timeout"} or "deadline expired" in raw_msg or "timed out" in raw_msg:
        return AITimeoutError("AI provider deadline exceeded.", **ctx)

    if cls in {"unauthenticated", "permissiondenied"} or "api key" in raw_msg or "401" in raw_msg or "invalid key" in raw_msg:
        return AIAuthenticationError("AI provider authentication failed.", **ctx)

    if cls in {"resourceexhausted", "ratelimiterror"} or "429" in raw_msg or "quota" in raw_msg or "rate limit" in raw_msg:
        return AIRateLimitError("AI provider rate limit or quota exceeded.", **ctx)

    if cls == "notfound" or "is not found" in raw_msg or "not supported for" in raw_msg or "model_not_found" in raw_msg:
        return AIUnsupportedModelError("Configured AI model is unsupported or unavailable.", **ctx)

    if "safety" in raw_msg or "blocked" in raw_msg or "content_filter" in raw_msg or "finish_reason" in raw_msg and "safety" in raw_msg:
        return AIContentSafetyError("AI provider rejected content due to safety policy.", **ctx)

    if cls in {"serviceunavailable", "internalservererror", "connecterror", "apiconnectionerror"} or "503" in raw_msg or "unavailable" in raw_msg:
        return AIProviderUnavailableError("AI provider is temporarily unavailable.", **ctx)

    return AIUnexpectedProviderError(
        f"Unexpected AI provider failure ({type(exc).__name__}).", **ctx
    )
