"""Reusable, provider-independent AI client layer with timeouts, retries, validation & telemetry."""
import asyncio
import atexit
import json
import random
import threading
import time
import weakref
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable, Generic, List, Optional, Protocol, Tuple, Type, TypeVar

from langchain_core.messages import BaseMessage, HumanMessage
from pydantic import BaseModel, ValidationError

from app.ai.errors import (
    AIConfigurationError,
    AIError,
    AIInvalidStructuredOutputError,
    AIProviderUnavailableError,
    classify_provider_error,
)
from app.ai.prompts.base import PromptTemplate
from app.ai.providers import ProviderSelection, resolve_llm_config
from app.ai.telemetry import (
    AITelemetryEvent,
    TelemetrySink,
    emit_telemetry,
    extract_token_usage,
)
from app.core.config import Settings, settings

T = TypeVar("T", bound=BaseModel)


def extract_text_content(content: Any) -> str:
    """Safely normalize string or multipart list-of-blocks LLM content to plain text."""
    if content is None:
        return ""
    if callable(content):
        content = content()
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return str(content)


@dataclass(frozen=True)
class AITextResult:
    text: str
    provider: str
    model: str
    latency_ms: int
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    prompt_version: Optional[str] = None
    attempts: int = 1


@dataclass(frozen=True)
class AIStructuredResult(Generic[T]):
    data: T
    provider: str
    model: str
    latency_ms: int
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    prompt_version: Optional[str] = None
    attempts: int = 1


class LLMBackend(Protocol):
    """Provider-independent interface implemented by LangChain/mock backends."""

    async def ainvoke_text(
        self,
        messages: List[BaseMessage],
        *,
        temperature: float,
        timeout_seconds: float,
    ) -> Tuple[str, Any]:
        """Return (text, raw_response)."""
        ...

    async def ainvoke_structured(
        self,
        messages: List[BaseMessage],
        schema_cls: Type[T],
        *,
        temperature: float,
        timeout_seconds: float,
    ) -> Tuple[Any, Any]:
        """Return (parsed_or_raw_dict, raw_response)."""
        ...


class ExecutorSaturatedError(RuntimeError):
    """Raised when all bounded executor worker slots are currently occupied."""


class BoundedExecutor:
    """ThreadPoolExecutor with fail-fast saturation and thread-owned slot release.

    Unlike `asyncio.Semaphore` around `asyncio.wait_for(loop.run_in_executor(...))`,
    capacity is ONLY released inside the worker thread's `finally` block — so caller
    cancellation or timeout NEVER frees a slot while the underlying HTTP thread is
    still executing, and submission queues can never grow unboundedly.
    """

    def __init__(self, max_workers: int, thread_name_prefix: str) -> None:
        self._max_workers = max(1, int(max_workers))
        self._executor = ThreadPoolExecutor(
            max_workers=self._max_workers,
            thread_name_prefix=thread_name_prefix,
        )
        self._lock = threading.Lock()
        self._in_flight = 0
        self._max_observed_in_flight = 0
        self._shutting_down = False

    async def submit_async(
        self, loop: asyncio.AbstractEventLoop, fn: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        with self._lock:
            if self._shutting_down:
                raise ExecutorSaturatedError("AI executor is shutting down.")
            if self._in_flight >= self._max_workers:
                raise ExecutorSaturatedError(
                    f"AI executor saturated ({self._in_flight}/{self._max_workers} active)."
                )
            self._in_flight += 1
            if self._in_flight > self._max_observed_in_flight:
                self._max_observed_in_flight = self._in_flight

        def _wrapped() -> Any:
            try:
                return fn(*args, **kwargs)
            finally:
                with self._lock:
                    self._in_flight = max(0, self._in_flight - 1)

        try:
            future = loop.run_in_executor(self._executor, _wrapped)
        except Exception:
            with self._lock:
                self._in_flight = max(0, self._in_flight - 1)
            raise
        return await future

    def stats(self) -> dict[str, int | bool]:
        with self._lock:
            return {
                "max_workers": self._max_workers,
                "in_flight": self._in_flight,
                "max_observed_in_flight": self._max_observed_in_flight,
                "shutting_down": self._shutting_down,
            }

    def shutdown(self, wait: bool = False) -> None:
        with self._lock:
            if self._shutting_down:
                return
            self._shutting_down = True
        self._executor.shutdown(wait=wait, cancel_futures=True)


_MAX_MODEL_CACHE_SIZE = 8
_loop_semaphores: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict[int, asyncio.Semaphore]]" = (
    weakref.WeakKeyDictionary()
)
_gemini_executor_lock = threading.Lock()
_gemini_executor: Optional[BoundedExecutor] = None
_gemini_executor_max_workers: int = 0


def _get_gemini_executor(max_workers: int) -> BoundedExecutor:
    """Return a shared singleton BoundedExecutor for synchronous Gemini REST calls.

    langchain-google-genai 2.1.12 explicitly rewrites transport='rest' to
    'grpc_asyncio' inside ChatGoogleGenerativeAI.async_client, which hangs on
    affected environments. Running the sync REST client in a BoundedExecutor
    keeps FastAPI's event loop non-blocking, honors real HTTP timeouts, and
    prevents unbounded thread/queue growth on cancellation or bursts.
    """
    global _gemini_executor, _gemini_executor_max_workers
    workers = max(1, int(max_workers))
    with _gemini_executor_lock:
        if _gemini_executor is None or _gemini_executor_max_workers != workers:
            if _gemini_executor is not None:
                _gemini_executor.shutdown(wait=False)
            _gemini_executor = BoundedExecutor(
                max_workers=workers,
                thread_name_prefix="gemini-rest",
            )
            _gemini_executor_max_workers = workers
        return _gemini_executor


def shutdown_gemini_executor(wait: bool = False) -> None:
    """Idempotently shut down the shared Gemini REST executor during teardown."""
    global _gemini_executor, _gemini_executor_max_workers
    with _gemini_executor_lock:
        if _gemini_executor is not None:
            _gemini_executor.shutdown(wait=wait)
            _gemini_executor = None
            _gemini_executor_max_workers = 0


atexit.register(shutdown_gemini_executor)


def _get_concurrency_semaphore(limit: int) -> asyncio.Semaphore:
    """Return a bounded Semaphore scoped to the current event loop."""
    loop = asyncio.get_running_loop()
    bucket = _loop_semaphores.get(loop)
    if bucket is None:
        bucket = {}
        _loop_semaphores[loop] = bucket
    sem = bucket.get(limit)
    if sem is None:
        sem = asyncio.Semaphore(limit)
        bucket[limit] = sem
    return sem


class LangChainLLMBackend:
    """Adapter over verified installed LangChain chat models (Gemini default, OpenAI optional).

    Always passes max_retries=0 to the SDK so AIClient's bounded retry policy
    has sole deterministic control over attempts and timeouts.

    Reuses model client instances via a small bounded LRU cache to avoid
    recreating HTTP clients and leaking memory on repeated calls.
    """

    def __init__(self, selection: ProviderSelection, cfg: Settings) -> None:
        self._selection = selection
        self._cfg = cfg
        self._model_cache: "OrderedDict[Tuple[str, str, float, float], Any]" = OrderedDict()
        self._cache_lock = threading.Lock()

    def _build_model(self, *, temperature: float, timeout_seconds: float):
        cache_key = (
            self._selection.provider,
            self._selection.model,
            round(float(temperature), 3),
            round(float(timeout_seconds), 2),
        )
        with self._cache_lock:
            cached = self._model_cache.get(cache_key)
            if cached is not None:
                self._model_cache.move_to_end(cache_key)
                return cached

        if self._selection.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            model = ChatGoogleGenerativeAI(
                model=self._selection.model,
                google_api_key=self._cfg.effective_google_api_key,
                temperature=temperature,
                timeout=timeout_seconds,
                max_retries=0,
                transport="rest",
            )
        elif self._selection.provider == "openai":
            from langchain_openai import ChatOpenAI

            model = ChatOpenAI(
                model=self._selection.model,
                api_key=self._cfg.OPENAI_API_KEY,
                temperature=temperature,
                timeout=timeout_seconds,
                max_retries=0,
            )
        else:
            raise AIConfigurationError(
                f"Unsupported LLM provider: {self._selection.provider}",
                provider=self._selection.provider,
                model=self._selection.model,
                operation="build_model",
            )

        with self._cache_lock:
            self._model_cache[cache_key] = model
            while len(self._model_cache) > _MAX_MODEL_CACHE_SIZE:
                self._model_cache.popitem(last=False)
        return model

    async def ainvoke_text(
        self,
        messages: List[BaseMessage],
        *,
        temperature: float,
        timeout_seconds: float,
    ) -> Tuple[str, Any]:
        if self._selection.provider == "gemini":
            def _invoke_gemini():
                model = self._build_model(temperature=temperature, timeout_seconds=timeout_seconds)
                return model.invoke(messages, timeout=timeout_seconds)

            loop = asyncio.get_running_loop()
            executor = _get_gemini_executor(self._cfg.AI_MAX_CONCURRENCY)
            try:
                raw = await executor.submit_async(loop, _invoke_gemini)
            except ExecutorSaturatedError as exc:
                err = AIProviderUnavailableError(
                    "AI provider capacity temporarily saturated. Please retry shortly.",
                    provider=self._selection.provider,
                    model=self._selection.model,
                    operation="ainvoke_text",
                )
                err.retryable = False
                raise err from exc
        else:
            model = self._build_model(temperature=temperature, timeout_seconds=timeout_seconds)
            raw = await model.ainvoke(messages)
        return extract_text_content(getattr(raw, "content", None)), raw

    async def ainvoke_structured(
        self,
        messages: List[BaseMessage],
        schema_cls: Type[T],
        *,
        temperature: float,
        timeout_seconds: float,
    ) -> Tuple[Any, Any]:
        if self._selection.provider == "gemini":
            def _invoke_gemini_structured():
                model = self._build_model(temperature=temperature, timeout_seconds=timeout_seconds)
                runnable = model.with_structured_output(schema_cls, include_raw=True)
                return runnable.invoke(messages, timeout=timeout_seconds)

            loop = asyncio.get_running_loop()
            executor = _get_gemini_executor(self._cfg.AI_MAX_CONCURRENCY)
            try:
                result = await executor.submit_async(loop, _invoke_gemini_structured)
            except ExecutorSaturatedError as exc:
                err = AIProviderUnavailableError(
                    "AI provider capacity temporarily saturated. Please retry shortly.",
                    provider=self._selection.provider,
                    model=self._selection.model,
                    operation="ainvoke_structured",
                )
                err.retryable = False
                raise err from exc
        else:
            model = self._build_model(temperature=temperature, timeout_seconds=timeout_seconds)
            runnable = model.with_structured_output(schema_cls, include_raw=True)
            result = await runnable.ainvoke(messages)
        if isinstance(result, dict) and "parsed" in result:
            parsing_error = result.get("parsing_error")
            if parsing_error is not None:
                raise parsing_error
            return result.get("parsed"), result.get("raw")
        return result, result


class AIClient:
    """Reusable AI client with strict timeouts, bounded retries, schema validation & safe telemetry.

    Never falls back to heuristic or fabricated outputs when a provider fails.
    """

    def __init__(
        self,
        *,
        cfg: Optional[Settings] = None,
        backend: Optional[LLMBackend] = None,
        selection: Optional[ProviderSelection] = None,
        telemetry_sink: Optional[TelemetrySink] = None,
        sleep_fn=asyncio.sleep,
    ) -> None:
        self._cfg = cfg or settings
        if selection is None:
            try:
                selection = resolve_llm_config(self._cfg)
            except ValueError as exc:
                raise AIConfigurationError(
                    str(exc),
                    provider=self._cfg.LLM_PROVIDER,
                    model=self._cfg.GEMINI_MODEL or self._cfg.OPENAI_MODEL or "unset",
                    operation="init",
                ) from exc
        self._selection = selection
        self._backend: LLMBackend = backend or LangChainLLMBackend(selection, self._cfg)
        self._telemetry_sink = telemetry_sink
        self._sleep = sleep_fn

    @property
    def provider(self) -> str:
        return self._selection.provider

    @property
    def model(self) -> str:
        return self._selection.model

    def _compute_backoff(self, attempt: int) -> float:
        base = self._cfg.LLM_RETRY_BACKOFF_SECONDS
        if base <= 0:
            return 0.0
        # Exponential backoff with small deterministic-bounded jitter
        return base * (2 ** (attempt - 1)) + random.uniform(0.0, base * 0.25)

    def _resolve_messages(
        self,
        prompt: PromptTemplate | List[BaseMessage],
        *,
        inputs: Optional[dict] = None,
        untrusted_keys: Tuple[str, ...] = (),
    ) -> Tuple[List[BaseMessage], Optional[str]]:
        if isinstance(prompt, PromptTemplate):
            return prompt.render_messages(inputs or {}, untrusted_keys=untrusted_keys), prompt.version_tag
        return list(prompt), None

    def _validate_schema(self, candidate: Any, schema_cls: Type[T]) -> T:
        if isinstance(candidate, schema_cls):
            return candidate
        if isinstance(candidate, BaseModel):
            return schema_cls.model_validate(candidate.model_dump())
        if isinstance(candidate, str):
            parsed = json.loads(candidate)
            return schema_cls.model_validate(parsed)
        if isinstance(candidate, dict):
            return schema_cls.model_validate(candidate)
        raise ValueError(f"Unexpected structured response type: {type(candidate).__name__}")

    async def generate_text(
        self,
        prompt: PromptTemplate | List[BaseMessage],
        *,
        inputs: Optional[dict] = None,
        untrusted_keys: Tuple[str, ...] = (),
        temperature: float = 0.2,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        operation: str = "generate_text",
    ) -> AITextResult:
        messages, prompt_version = self._resolve_messages(
            prompt, inputs=inputs, untrusted_keys=untrusted_keys
        )
        timeout = timeout_seconds if timeout_seconds is not None else self._cfg.LLM_TIMEOUT_SECONDS
        retries = max_retries if max_retries is not None else self._cfg.LLM_MAX_RETRIES
        semaphore = _get_concurrency_semaphore(self._cfg.AI_MAX_CONCURRENCY)

        last_error: Optional[AIError] = None
        for attempt in range(1, retries + 2):
            t0 = time.monotonic()
            try:
                async with semaphore:
                    text, raw = await asyncio.wait_for(
                        self._backend.ainvoke_text(
                            messages,
                            temperature=temperature,
                            timeout_seconds=timeout,
                        ),
                        timeout=timeout,
                    )
                latency_ms = int((time.monotonic() - t0) * 1000)
                in_tok, out_tok, tot_tok = extract_token_usage(raw)
                emit_telemetry(
                    AITelemetryEvent(
                        provider=self.provider,
                        model=self.model,
                        operation=operation,
                        latency_ms=latency_ms,
                        success=True,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        total_tokens=tot_tok,
                        attempt=attempt,
                        prompt_version=prompt_version,
                    ),
                    self._telemetry_sink,
                )
                return AITextResult(
                    text=text,
                    provider=self.provider,
                    model=self.model,
                    latency_ms=latency_ms,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    total_tokens=tot_tok,
                    prompt_version=prompt_version,
                    attempts=attempt,
                )
            except Exception as exc:
                latency_ms = int((time.monotonic() - t0) * 1000)
                ai_err = classify_provider_error(
                    exc, provider=self.provider, model=self.model, operation=operation
                )
                emit_telemetry(
                    AITelemetryEvent(
                        provider=self.provider,
                        model=self.model,
                        operation=operation,
                        latency_ms=latency_ms,
                        success=False,
                        error_code=ai_err.error_code,
                        attempt=attempt,
                        prompt_version=prompt_version,
                    ),
                    self._telemetry_sink,
                )
                last_error = ai_err
                if not ai_err.retryable or attempt > retries:
                    raise ai_err from exc
                await self._sleep(self._compute_backoff(attempt))

        assert last_error is not None
        raise last_error

    async def generate_structured(
        self,
        prompt: PromptTemplate | List[BaseMessage],
        schema_cls: Type[T],
        *,
        inputs: Optional[dict] = None,
        untrusted_keys: Tuple[str, ...] = (),
        temperature: float = 0.0,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        repair_attempts: int = 1,
        operation: str = "generate_structured",
    ) -> AIStructuredResult[T]:
        base_messages, prompt_version = self._resolve_messages(
            prompt, inputs=inputs, untrusted_keys=untrusted_keys
        )
        timeout = timeout_seconds if timeout_seconds is not None else self._cfg.LLM_TIMEOUT_SECONDS
        retries = max_retries if max_retries is not None else self._cfg.LLM_MAX_RETRIES
        semaphore = _get_concurrency_semaphore(self._cfg.AI_MAX_CONCURRENCY)

        working_messages = list(base_messages)
        repairs_used = 0
        retry_count = 0
        total_attempts = 0

        while True:
            total_attempts += 1
            t0 = time.monotonic()
            try:
                async with semaphore:
                    parsed, raw = await asyncio.wait_for(
                        self._backend.ainvoke_structured(
                            working_messages,
                            schema_cls,
                            temperature=temperature,
                            timeout_seconds=timeout,
                        ),
                        timeout=timeout,
                    )
                validated = self._validate_schema(parsed, schema_cls)
                latency_ms = int((time.monotonic() - t0) * 1000)
                in_tok, out_tok, tot_tok = extract_token_usage(raw)
                emit_telemetry(
                    AITelemetryEvent(
                        provider=self.provider,
                        model=self.model,
                        operation=operation,
                        latency_ms=latency_ms,
                        success=True,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        total_tokens=tot_tok,
                        attempt=total_attempts,
                        prompt_version=prompt_version,
                    ),
                    self._telemetry_sink,
                )
                return AIStructuredResult(
                    data=validated,
                    provider=self.provider,
                    model=self.model,
                    latency_ms=latency_ms,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    total_tokens=tot_tok,
                    prompt_version=prompt_version,
                    attempts=total_attempts,
                )
            except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                latency_ms = int((time.monotonic() - t0) * 1000)
                err = AIInvalidStructuredOutputError(
                    "AI response did not conform to required schema.",
                    provider=self.provider,
                    model=self.model,
                    operation=operation,
                )
                emit_telemetry(
                    AITelemetryEvent(
                        provider=self.provider,
                        model=self.model,
                        operation=operation,
                        latency_ms=latency_ms,
                        success=False,
                        error_code=err.error_code,
                        attempt=total_attempts,
                        prompt_version=prompt_version,
                    ),
                    self._telemetry_sink,
                )
                if repairs_used >= repair_attempts:
                    raise err from exc
                repairs_used += 1
                schema_fields = ", ".join(schema_cls.model_fields.keys())
                working_messages = list(base_messages) + [
                    HumanMessage(
                        content=(
                            "Your previous response did not match the required JSON schema. "
                            f"Return ONLY valid JSON with these required fields: {schema_fields}."
                        )
                    )
                ]
            except Exception as exc:
                latency_ms = int((time.monotonic() - t0) * 1000)
                ai_err = classify_provider_error(
                    exc, provider=self.provider, model=self.model, operation=operation
                )
                emit_telemetry(
                    AITelemetryEvent(
                        provider=self.provider,
                        model=self.model,
                        operation=operation,
                        latency_ms=latency_ms,
                        success=False,
                        error_code=ai_err.error_code,
                        attempt=total_attempts,
                        prompt_version=prompt_version,
                    ),
                    self._telemetry_sink,
                )
                if not ai_err.retryable or retry_count >= retries:
                    raise ai_err from exc
                retry_count += 1
                await self._sleep(self._compute_backoff(retry_count))
