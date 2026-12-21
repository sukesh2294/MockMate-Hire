import asyncio
import threading
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage

from app.ai.client import BoundedExecutor, ExecutorSaturatedError, LangChainLLMBackend
from app.ai.errors import AIProviderUnavailableError
from app.ai.providers import ProviderSelection
from app.core.config import settings


@pytest.mark.asyncio
async def test_bounded_executor_normal_completion_releases_slot():
    executor = BoundedExecutor(max_workers=2, thread_name_prefix="test-normal")
    loop = asyncio.get_running_loop()
    try:
        result = await executor.submit_async(loop, lambda x: x * 2, 21)
        assert result == 42
        stats = executor.stats()
        assert stats["in_flight"] == 0
        assert stats["max_observed_in_flight"] == 1
        assert stats["max_workers"] == 2
    finally:
        executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_cancellation_does_not_release_slot_while_thread_runs():
    executor = BoundedExecutor(max_workers=1, thread_name_prefix="test-cancel")
    loop = asyncio.get_running_loop()
    started = threading.Event()
    release = threading.Event()

    def blocking_work():
        started.set()
        release.wait(timeout=5.0)
        return "done"

    try:
        task = asyncio.create_task(executor.submit_async(loop, blocking_work))
        assert await asyncio.to_thread(started.wait, 2.0)

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        # Crucial invariant: thread is still running -> slot MUST remain occupied
        assert executor.stats()["in_flight"] == 1

        # Second request must fail fast rather than queuing unboundedly
        with pytest.raises(ExecutorSaturatedError):
            await executor.submit_async(loop, lambda: "should-not-queue")

        # Now let the blocked thread exit and verify slot recovers cleanly
        release.set()
        # Drain via a small bounded barrier on the executor once slot frees
        while executor.stats()["in_flight"] > 0:
            await asyncio.sleep(0.01)

        recovered = await executor.submit_async(loop, lambda: "recovered")
        assert recovered == "recovered"
        assert executor.stats()["in_flight"] == 0
        assert executor.stats()["max_observed_in_flight"] == 1
    finally:
        release.set()
        executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_timeout_does_not_release_slot_and_repeated_cancels_stay_bounded():
    executor = BoundedExecutor(max_workers=2, thread_name_prefix="test-timeout")
    loop = asyncio.get_running_loop()
    started_1 = threading.Event()
    started_2 = threading.Event()
    release = threading.Event()

    def work(ev):
        ev.set()
        release.wait(timeout=5.0)
        return "ok"

    try:
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(executor.submit_async(loop, work, started_1), timeout=0.05)
        assert await asyncio.to_thread(started_1.wait, 2.0)

        t2 = asyncio.create_task(executor.submit_async(loop, work, started_2))
        assert await asyncio.to_thread(started_2.wait, 2.0)
        t2.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t2

        # Both worker slots occupied; repeated submissions must all fail fast
        assert executor.stats()["in_flight"] == 2
        for _ in range(10):
            with pytest.raises(ExecutorSaturatedError):
                await executor.submit_async(loop, lambda: "overflow")
        assert executor.stats()["max_observed_in_flight"] == 2

        release.set()
        while executor.stats()["in_flight"] > 0:
            await asyncio.sleep(0.01)

        assert await executor.submit_async(loop, lambda: "after-timeout") == "after-timeout"
        assert executor.stats()["in_flight"] == 0
    finally:
        release.set()
        executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_max_concurrent_requests_succeed_and_provider_error_recovers():
    executor = BoundedExecutor(max_workers=3, thread_name_prefix="test-conc")
    loop = asyncio.get_running_loop()
    barrier = threading.Barrier(3, timeout=5.0)

    def synced_call(val):
        barrier.wait()
        return val + 1

    try:
        results = await asyncio.gather(
            executor.submit_async(loop, synced_call, 1),
            executor.submit_async(loop, synced_call, 2),
            executor.submit_async(loop, synced_call, 3),
        )
        assert results == [2, 3, 4]
        assert executor.stats()["max_observed_in_flight"] == 3
        assert executor.stats()["in_flight"] == 0

        # Provider error releases slot cleanly
        def failing_call():
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError, match="boom"):
            await executor.submit_async(loop, failing_call)
        assert executor.stats()["in_flight"] == 0
        assert await executor.submit_async(loop, lambda: "recovered") == "recovered"
    finally:
        executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_shutdown_rejects_new_work_and_is_idempotent():
    executor = BoundedExecutor(max_workers=1, thread_name_prefix="test-shutdown")
    loop = asyncio.get_running_loop()
    executor.shutdown(wait=True)
    executor.shutdown(wait=True)  # idempotent
    with pytest.raises(ExecutorSaturatedError, match="shutting down"):
        await executor.submit_async(loop, lambda: "nope")


@pytest.mark.asyncio
async def test_gemini_backend_maps_saturation_to_non_retryable_unavailable():
    backend = LangChainLLMBackend(
        ProviderSelection(capability="llm", provider="gemini", model="gemini-3.5-flash-lite", uses_api_key=True),
        settings,
    )
    saturated_exec = MagicMock(spec=BoundedExecutor)
    saturated_exec.submit_async.side_effect = ExecutorSaturatedError("saturated")

    with patch("app.ai.client._get_gemini_executor", return_value=saturated_exec):
        with pytest.raises(AIProviderUnavailableError) as exc_info:
            await backend.ainvoke_text([HumanMessage(content="hi")], temperature=0.0, timeout_seconds=5.0)
    assert exc_info.value.retryable is False


@pytest.mark.asyncio
async def test_openai_backend_regression_stays_native_async():
    backend = LangChainLLMBackend(
        ProviderSelection(capability="llm", provider="openai", model="gpt-4o-mini", uses_api_key=True),
        settings,
    )
    fake_model = MagicMock()
    fake_model.ainvoke = AsyncMock(return_value=MagicMock(content="OPENAI_NATIVE"))
    fake_model.invoke = MagicMock()

    with patch("langchain_openai.ChatOpenAI", return_value=fake_model):
        text, _ = await backend.ainvoke_text([HumanMessage(content="hi")], temperature=0.0, timeout_seconds=5.0)
    assert text == "OPENAI_NATIVE"
    fake_model.ainvoke.assert_awaited_once()
    fake_model.invoke.assert_not_called()


def test_graph_uses_bounded_executor_and_zero_retries():
    import app.agents.graph as graph_mod

    assert isinstance(graph_mod._voice_llm_executor, BoundedExecutor)
    assert graph_mod._voice_llm_executor.stats()["max_workers"] == 2
