"""Safe, redacted telemetry for AI provider invocations."""
import json
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple

logger = logging.getLogger("mockmate.ai.telemetry")


@dataclass(frozen=True)
class AITelemetryEvent:
    """Strict allowlist of non-sensitive AI call metadata.

    Never stores API keys, full prompts, resumes, answers, or personal information.
    """

    provider: str
    model: str
    operation: str
    latency_ms: int
    success: bool
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    error_code: Optional[str] = None
    attempt: int = 1
    prompt_version: Optional[str] = None

    def to_safe_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "operation": self.operation,
            "latency_ms": self.latency_ms,
            "success": self.success,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "error_code": self.error_code,
            "attempt": self.attempt,
            "prompt_version": self.prompt_version,
        }


TelemetrySink = Callable[[AITelemetryEvent], None]


def extract_token_usage(response: Any) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Safely extract (input_tokens, output_tokens, total_tokens) from provider response."""
    if response is None:
        return (None, None, None)

    usage = getattr(response, "usage_metadata", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage_metadata") or response.get("usage")
    if usage is None:
        return (None, None, None)

    def _get_int(key: str) -> Optional[int]:
        val = usage.get(key) if isinstance(usage, dict) else getattr(usage, key, None)
        return val if isinstance(val, int) and not isinstance(val, bool) else None

    input_tokens = _get_int("input_tokens")
    if input_tokens is None:
        input_tokens = _get_int("prompt_tokens")

    output_tokens = _get_int("output_tokens")
    if output_tokens is None:
        output_tokens = _get_int("completion_tokens")

    total_tokens = _get_int("total_tokens")
    if total_tokens is None and input_tokens is not None and output_tokens is not None:
        total_tokens = input_tokens + output_tokens

    return (input_tokens, output_tokens, total_tokens)


def emit_telemetry(event: AITelemetryEvent, sink: Optional[TelemetrySink] = None) -> None:
    """Emit structured metadata-only telemetry log and invoke optional sink."""
    payload = event.to_safe_dict()
    if event.success:
        logger.info("ai_call %s", json.dumps(payload, sort_keys=True))
    else:
        logger.warning("ai_call %s", json.dumps(payload, sort_keys=True))

    if sink is not None:
        sink(event)
