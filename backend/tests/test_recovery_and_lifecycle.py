import sys
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from livekit.agents import JobExecutorType
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import _MAX_MODEL_CACHE_SIZE, AIClient, LangChainLLMBackend
from app.ai.errors import AIProviderUnavailableError
from app.ai.providers import ProviderSelection
from app.core.config import settings
from app.db.session import _build_engine_kwargs
from app.models.interview import Interview
from app.models.practice import PracticeSession
from app.models.report import Report
from app.models.session import InterviewSession
from app.services import practice_service
from app.services.practice_service import _GeneratedQuestionsSchema, _PracticeEvalSchema


@pytest.mark.asyncio
async def test_health_ready_endpoint(api_client: AsyncClient):
    res = await api_client.get("/api/health/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"
    assert "DATABASE_URL" not in str(body)


@pytest.mark.asyncio
async def test_create_interview_returns_eagerly_loaded_questions(
    api_client: AsyncClient, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["rec_a"])
    res = await api_client.post(
        "/api/interviews/",
        json={
            "title": "Backend Screening",
            "role": "Backend Engineer",
            "experience_level": "mid",
            "duration_minutes": 30,
            "question_count": 3,
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["role"] == "Backend Engineer"
    assert len(body["questions"]) == 3

    # Verify question_count > 5 is honored (previously silently capped at 5)
    res_12 = await api_client.post(
        "/api/interviews/",
        json={
            "title": "Senior Screening",
            "role": "Staff Engineer",
            "experience_level": "senior",
            "duration_minutes": 45,
            "question_count": 12,
        },
    )
    assert res_12.status_code == 201
    assert len(res_12.json()["questions"]) == 12


@pytest.mark.asyncio
async def test_dashboard_activity_and_performance_are_real_not_mocked(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["rec_a"])

    # Empty workspace -> empty arrays (never hardcoded Jan-Jun / Technical:85)
    act_empty = await api_client.get("/api/interviews/dashboard/activity")
    perf_empty = await api_client.get("/api/interviews/dashboard/performance")
    assert act_empty.status_code == 200
    assert perf_empty.status_code == 200
    assert act_empty.json() == []
    assert perf_empty.json() == []

    # Seed 1 real interview + 1 completed session + 1 report for rec_a
    now = datetime.now(timezone.utc)
    interview = Interview(
        id="int-real-1",
        recruiter_id=seeded_users["rec_a"].id,
        title="Platform Engineer",
        role="Platform Engineer",
        experience_level="senior",
        duration_minutes=45,
        status="active",
        created_at=now,
    )
    session = InterviewSession(
        id="sess-real-1",
        interview_id=interview.id,
        candidate_id=seeded_users["cand_a"].id,
        status="completed",
        started_at=now,
    )
    report = Report(
        id="rep-real-1",
        session_id=session.id,
        candidate_id=seeded_users["cand_a"].id,
        overall_score=88,
        recommendation="recommended",
        strengths=["Solid distributed systems"],
        weaknesses=[],
        suggestions=[],
        created_at=now,
    )
    db_session.add_all([interview, session, report])
    await db_session.commit()

    act = (await api_client.get("/api/interviews/dashboard/activity")).json()
    perf = (await api_client.get("/api/interviews/dashboard/performance")).json()
    assert len(act) == 1
    assert act[0]["interviews"] == 1
    assert act[0]["completed"] == 1
    assert perf == [{"category": "Platform Engineer", "score": 88.0}]


@pytest.mark.asyncio
async def test_practice_start_failure_leaves_no_orphan_session(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["cand_a"])
    failing_client = MagicMock(spec=AIClient)
    failing_client.generate_structured = AsyncMock(
        side_effect=AIProviderUnavailableError(
            "Provider down", provider="gemini", model="gemini-3.5-flash-lite", operation="test"
        )
    )

    with patch.object(practice_service, "_get_practice_ai_client", return_value=failing_client):
        res = await api_client.post(
            "/api/practice/start",
            json={
                "topic": "Python Backend",
                "difficulty": "Intermediate",
                "use_resume_context": False,
                "total_questions": 3,
            },
        )
    assert res.status_code == 503

    rows = (await db_session.execute(select(PracticeSession))).scalars().all()
    assert rows == []


@pytest.mark.asyncio
async def test_practice_start_and_evaluate_use_ai_client_and_no_fake_fallback(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["cand_a"])

    mock_q_result = MagicMock()
    mock_q_result.data = _GeneratedQuestionsSchema(
        questions=["Explain asyncio gather.", "How does SQLAlchemy pooling work?", "Design rate limiting."]
    )
    mock_eval_result = MagicMock()
    mock_eval_result.data = _PracticeEvalSchema(
        score=8.5,
        technical_accuracy=86.0,
        clarity_structure="Clear STAR framing.",
        keyword_match=80.0,
        matched_keywords=["asyncio", "gather"],
        missing_keywords=["cancellation"],
        positive_feedback="Accurate async explanation.",
        areas_of_improvement="Cover task cancellation.",
        suggested_answer="Mention asyncio.gather and exception handling.",
    )

    mock_client = MagicMock(spec=AIClient)
    mock_client.generate_structured = AsyncMock(side_effect=[mock_q_result, mock_eval_result])

    with patch.object(practice_service, "_get_practice_ai_client", return_value=mock_client):
        start_res = await api_client.post(
            "/api/practice/start",
            json={
                "topic": "Python Backend",
                "difficulty": "Intermediate",
                "use_resume_context": False,
                "total_questions": 3,
            },
        )
        assert start_res.status_code == 200
        start_body = start_res.json()
        assert len(start_body["questions"]) == 3

        eval_res = await api_client.post(
            "/api/practice/evaluate",
            json={
                "session_id": start_body["session_id"],
                "question_text": start_body["questions"][0]["question_text"],
                "candidate_answer": "asyncio.gather runs coroutines concurrently on the event loop.",
            },
        )
        assert eval_res.status_code == 200
        assert eval_res.json()["score"] == 8.5

    # Now simulate provider failure during evaluation -> must return 503, NEVER fake heuristic score
    failing_client = MagicMock(spec=AIClient)
    failing_client.generate_structured = AsyncMock(
        side_effect=AIProviderUnavailableError(
            "Provider down", provider="gemini", model="gemini-3.5-flash-lite", operation="test"
        )
    )
    with patch.object(practice_service, "_get_practice_ai_client", return_value=failing_client):
        fail_res = await api_client.post(
            "/api/practice/evaluate",
            json={
                "session_id": start_body["session_id"],
                "question_text": start_body["questions"][1]["question_text"],
                "candidate_answer": "Some long answer " * 20,
            },
        )
    assert fail_res.status_code == 503


@pytest.mark.asyncio
async def test_practice_analytics_empty_returns_zeroes_not_mock_scores(
    api_client: AsyncClient, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["cand_b"])
    res = await api_client.get("/api/practice/analytics")
    assert res.status_code == 200
    body = res.json()
    assert body["overall_readiness"] == 0.0
    assert body["sessions_completed"] == 0
    assert body["questions_answered"] == 0
    assert body["weak_areas"] == []
    assert body["strong_areas"] == []
    assert body["topic_scores"] == {}


def test_db_engine_kwargs_pool_only_for_non_sqlite():
    sqlite_kwargs = _build_engine_kwargs("sqlite+aiosqlite:///:memory:")
    assert "pool_size" not in sqlite_kwargs
    assert "pool_pre_ping" not in sqlite_kwargs

    pg_kwargs = _build_engine_kwargs("postgresql+asyncpg://user:pass@localhost/db")
    assert pg_kwargs["pool_size"] == settings.DB_POOL_SIZE
    assert pg_kwargs["max_overflow"] == settings.DB_MAX_OVERFLOW
    assert pg_kwargs["pool_recycle"] == settings.DB_POOL_RECYCLE_SECONDS
    assert pg_kwargs["pool_pre_ping"] is True


def test_langchain_backend_model_cache_is_bounded():
    backend = LangChainLLMBackend(
        ProviderSelection(capability="llm", provider="gemini", model="gemini-3.5-flash-lite", uses_api_key=True),
        settings,
    )
    with patch("langchain_google_genai.ChatGoogleGenerativeAI", side_effect=lambda **kw: MagicMock(**kw)):
        for i in range(_MAX_MODEL_CACHE_SIZE + 5):
            backend._build_model(temperature=0.1 * i, timeout_seconds=10.0)
    assert len(backend._model_cache) == _MAX_MODEL_CACHE_SIZE


def test_livekit_agent_lazy_imports_and_worker_options():
    sys.modules.pop("app.agents.agent", None)
    sys.modules.pop("app.agents.graph", None)

    import app.agents.agent as agent_mod

    # Crucial memory optimization: graph.py (chromadb/langgraph/genai) must NOT load at import time
    assert "app.agents.graph" not in sys.modules

    opts = agent_mod.build_worker_options()
    assert opts.job_executor_type == JobExecutorType.THREAD
    assert opts.job_memory_warn_mb == 350.0
    assert opts.load_threshold == 0.85

    assert agent_mod.parse_session_from_room("practice-abc-123") == (True, "abc-123")
    assert agent_mod.parse_session_from_room("sess-1-int-abc") == (False, "sess-1")
    u1 = "11111111-1111-1111-1111-111111111111"
    u2 = "22222222-2222-2222-2222-222222222222"
    assert agent_mod.parse_session_from_room(f"{u1}-{u2}") == (False, u1)


@pytest.mark.asyncio
async def test_livekit_request_fnc_enforces_max_concurrent_jobs():
    import app.agents.agent as agent_mod

    req = MagicMock()
    req.room.name = "practice-test-room"
    req.accept = AsyncMock()
    req.reject = AsyncMock()

    with patch.object(agent_mod, "_active_jobs", 0):
        await agent_mod.request_fnc(req)
        req.accept.assert_awaited_once()
        req.reject.assert_not_awaited()

    req.accept.reset_mock()
    req.reject.reset_mock()

    with patch.object(agent_mod, "_active_jobs", settings.LIVEKIT_MAX_CONCURRENT_JOBS):
        await agent_mod.request_fnc(req)
        req.reject.assert_awaited_once()
        req.accept.assert_not_awaited()


def test_graph_rag_disable_skips_chroma(monkeypatch):
    import app.agents.graph as graph_mod

    monkeypatch.setattr(graph_mod.settings, "ENABLE_COMPANY_RAG", False)
    assert graph_mod.get_vectorstore() is None


def test_graph_rejects_blank_gemini_model(monkeypatch):
    import app.agents.graph as graph_mod

    monkeypatch.setattr(graph_mod.settings, "GEMINI_MODEL", "")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    with pytest.raises(ValueError, match="GEMINI_MODEL"):
        graph_mod.create_workflow("s1", "c1", ["Tell me about yourself."])


@pytest.mark.asyncio
async def test_gemini_backend_uses_sync_rest_in_bounded_executor():
    from langchain_core.messages import HumanMessage
    from pydantic import BaseModel

    class _SampleOut(BaseModel):
        status: str

    backend = LangChainLLMBackend(
        ProviderSelection(capability="llm", provider="gemini", model="gemini-3.5-flash-lite", uses_api_key=True),
        settings,
    )
    fake_model = MagicMock()
    fake_raw = MagicMock(content="READY")
    fake_model.invoke.return_value = fake_raw
    fake_model.ainvoke = AsyncMock()
    fake_runnable = MagicMock()
    fake_runnable.invoke.return_value = {"parsed": _SampleOut(status="ok"), "raw": fake_raw, "parsing_error": None}
    fake_runnable.ainvoke = AsyncMock()
    fake_model.with_structured_output.return_value = fake_runnable

    captured_kwargs = {}

    def _fake_ctor(**kwargs):
        captured_kwargs.update(kwargs)
        return fake_model

    with patch("langchain_google_genai.ChatGoogleGenerativeAI", side_effect=_fake_ctor):
        text, _ = await backend.ainvoke_text([HumanMessage(content="hi")], temperature=0.0, timeout_seconds=12.0)
        parsed, _ = await backend.ainvoke_structured(
            [HumanMessage(content="hi")], _SampleOut, temperature=0.0, timeout_seconds=12.0
        )

    assert captured_kwargs["transport"] == "rest"
    assert captured_kwargs["max_retries"] == 0
    assert captured_kwargs["timeout"] == 12.0
    assert text == "READY"
    assert parsed.status == "ok"
    fake_model.invoke.assert_called_once()
    fake_model.ainvoke.assert_not_awaited()
    fake_runnable.invoke.assert_called_once()
    fake_runnable.ainvoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_openai_backend_continues_using_native_ainvoke():
    from langchain_core.messages import HumanMessage

    backend = LangChainLLMBackend(
        ProviderSelection(capability="llm", provider="openai", model="gpt-4o-mini", uses_api_key=True),
        settings,
    )
    fake_model = MagicMock()
    fake_model.ainvoke = AsyncMock(return_value=MagicMock(content="OPENAI_OK"))
    fake_model.invoke = MagicMock()

    with patch("langchain_openai.ChatOpenAI", return_value=fake_model):
        text, _ = await backend.ainvoke_text([HumanMessage(content="hi")], temperature=0.0, timeout_seconds=12.0)

    assert text == "OPENAI_OK"
    fake_model.ainvoke.assert_awaited_once()
    fake_model.invoke.assert_not_called()
