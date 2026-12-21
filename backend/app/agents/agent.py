import asyncio
import gc
import logging
import threading
from typing import Optional

import livekit.plugins.langchain.langgraph as lk_langgraph
from livekit.agents import (
    Agent,
    AgentSession,
    AutoSubscribe,
    JobContext,
    JobExecutorType,
    JobRequest,
    TurnHandlingOptions,
    WorkerOptions,
    cli,
    inference,
)
from livekit.plugins import langchain, silero

from app.ai.providers import build_livekit_stt, build_livekit_tts
from app.core.config import settings

logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------------
# MONKEY-PATCH: Fix LiveKit LangChain Plugin ChoiceDelta Pydantic ValidationError
# Handles LangChain >= 0.2.x where msg.text/content may be a bound method or list.
# -----------------------------------------------------------------------------------
_orig_to_chat_chunk = lk_langgraph._to_chat_chunk


def _fixed_to_chat_chunk(msg):
    if hasattr(msg, "content"):
        raw = getattr(msg, "content", None)
        if callable(raw):
            raw = raw()
        if isinstance(raw, str) and raw:
            return lk_langgraph.llm.ChatChunk(
                id=getattr(msg, "id", None) or lk_langgraph.utils.shortuuid("LC_"),
                delta=lk_langgraph.llm.ChoiceDelta(role="assistant", content=raw),
            )
        elif isinstance(raw, list):
            text_parts = [
                item if isinstance(item, str) else item.get("text", "")
                for item in raw
                if isinstance(item, (str, dict))
            ]
            text = "".join(text_parts).strip()
            if text:
                return lk_langgraph.llm.ChatChunk(
                    id=getattr(msg, "id", None) or lk_langgraph.utils.shortuuid("LC_"),
                    delta=lk_langgraph.llm.ChoiceDelta(role="assistant", content=text),
                )
    if hasattr(msg, "text"):
        t = getattr(msg, "text")
        if callable(t):
            t = t()
        if isinstance(t, str) and t:
            return lk_langgraph.llm.ChatChunk(
                id=getattr(msg, "id", None) or lk_langgraph.utils.shortuuid("LC_"),
                delta=lk_langgraph.llm.ChoiceDelta(role="assistant", content=t),
            )
    return _orig_to_chat_chunk(msg)


lk_langgraph._to_chat_chunk = _fixed_to_chat_chunk

# Cached thread-safe Silero VAD instance to prevent reloading ONNX runtime per job
_vad_instance = None
_vad_lock = threading.Lock()

# Active-job guard to enforce bounded concurrency inside low-memory containers
_active_jobs = 0
_active_jobs_lock = threading.Lock()


def _get_process_rss_mb() -> Optional[float]:
    try:
        import psutil  # type: ignore

        return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
    except Exception:
        pass
    try:
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        divisor = 1024 * 1024 if usage > 10_000_000 else 1024
        return round(usage / divisor, 1)
    except Exception:
        return None


def _get_cached_vad():
    """Lazily load and reuse the Silero VAD ONNX model (must be called off event loop)."""
    global _vad_instance
    if _vad_instance is not None:
        return _vad_instance
    with _vad_lock:
        if _vad_instance is None:
            _vad_instance = silero.VAD.load(
                min_speech_duration=0.1,
                min_silence_duration=0.55,
                prefix_padding_duration=0.2,
            )
    return _vad_instance


def _build_workflow_sync(session_id: str, candidate_id: str, questions_list: list[str]):
    """Lazy-import graph.py and initialize Chroma/LLM off the asyncio event loop."""
    from app.agents.graph import create_workflow

    return create_workflow(
        session_id=session_id,
        candidate_id=candidate_id,
        questions_list=questions_list,
    )


def _increment_active_jobs() -> int:
    global _active_jobs
    with _active_jobs_lock:
        _active_jobs += 1
        return _active_jobs


def _decrement_active_jobs() -> int:
    global _active_jobs
    with _active_jobs_lock:
        _active_jobs = max(0, _active_jobs - 1)
        return _active_jobs


def _current_active_jobs() -> int:
    with _active_jobs_lock:
        return _active_jobs


def parse_session_from_room(room_name: str) -> tuple[bool, str]:
    """Parse (is_practice, session_id) from supported LiveKit room name formats."""
    if room_name.startswith("practice-"):
        return True, room_name.removeprefix("practice-")
    if "-int-" in room_name:
        return False, room_name.rsplit("-int-", 1)[0]
    if len(room_name) >= 73 and room_name[36] == "-":
        return False, room_name[:36]
    return False, room_name


def _resolve_job_executor() -> JobExecutorType:
    if settings.LIVEKIT_JOB_EXECUTOR == "process":
        return JobExecutorType.PROCESS
    return JobExecutorType.THREAD


async def request_fnc(req: JobRequest) -> None:
    """Reject jobs beyond configured LIVEKIT_MAX_CONCURRENT_JOBS to avoid OOM restarts."""
    active = _current_active_jobs()
    if active >= settings.LIVEKIT_MAX_CONCURRENT_JOBS:
        logger.warning(
            "Rejecting LiveKit job for room=%s: active_jobs=%d max_concurrent=%d rss_mb=%s",
            req.room.name,
            active,
            settings.LIVEKIT_MAX_CONCURRENT_JOBS,
            _get_process_rss_mb(),
        )
        await req.reject()
        return
    await req.accept()


class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions="""You are a professional AI interviewer conducting a job interview.
            Keep your responses concise, conversational, and direct for audio output.
            Do not use emojis, markdown tables, asterisks, or special characters.
            Speak clearly and guide the candidate through the interview.
            You are a real-time conversational AI interviewer.
            - Never read internal tool execution messages or database status aloud.
            - Keep your responses short, natural, and limited to 1-2 sentences.
            - Immediately acknowledge the candidate's answer and ask the next relevant question."""
        )


async def my_agent(ctx: JobContext):
    active = _increment_active_jobs()
    session: Optional[AgentSession] = None
    room_name = ctx.room.name
    released = False

    def _release_slot() -> None:
        nonlocal released
        if not released:
            released = True
            remaining = _decrement_active_jobs()
            logger.info(
                "Released LiveKit job slot for room=%s (active_jobs=%d rss_mb=%s)",
                room_name,
                remaining,
                _get_process_rss_mb(),
            )

    async def _cleanup(reason: str = "shutdown") -> None:
        nonlocal session
        try:
            if session is not None:
                active_session = session
                session = None
                try:
                    await active_session.aclose()
                except Exception as exc:
                    logger.warning(
                        "AgentSession close failed for room=%s (%s): %s",
                        room_name,
                        reason,
                        type(exc).__name__,
                    )
        finally:
            gc.collect()
            _release_slot()

    ctx.add_shutdown_callback(_cleanup)

    logger.info(
        "Starting LiveKit job for room=%s (active_jobs=%d rss_mb=%s)",
        room_name,
        active,
        _get_process_rss_mb(),
    )

    try:
        # 1. Connect WebRTC room first (audio only)
        await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

        # 2. Parse session identifier from room name
        is_practice, session_id = parse_session_from_room(room_name)

        candidate_id = "default-candidate"
        questions: list[str] = []

        # 3. Load session metadata and questions from database
        from sqlalchemy import select

        from app.db.session import async_session
        from app.models.practice import PracticeSession
        from app.models.question import Question
        from app.models.session import InterviewSession

        try:
            async with async_session() as session_db:
                if is_practice:
                    stmt = select(PracticeSession).where(PracticeSession.id == session_id)
                else:
                    stmt = select(InterviewSession).where(InterviewSession.id == session_id)
                res = await session_db.execute(stmt)
                sess = res.scalars().first()
                if sess:
                    candidate_id = sess.candidate_id
                    if is_practice:
                        from app.services.practice_service import DOMAIN_QUESTIONS_FALLBACK

                        questions = DOMAIN_QUESTIONS_FALLBACK.get(
                            sess.topic,
                            DOMAIN_QUESTIONS_FALLBACK["Python Backend"],
                        )[: sess.total_questions]
                    else:
                        q_stmt = (
                            select(Question)
                            .where(Question.interview_id == sess.interview_id)
                            .order_by(Question.position)
                        )
                        q_res = await session_db.execute(q_stmt)
                        questions = [q.text for q in q_res.scalars().all()]
                    logger.info(
                        "Loaded %d questions for room=%s (practice=%s)",
                        len(questions),
                        room_name,
                        is_practice,
                    )
                else:
                    logger.warning("Session not found in DB for room=%s", room_name)
        except Exception as exc:
            logger.error("DB lookup failed in agent start for room=%s: %s", room_name, type(exc).__name__)

        if not questions:
            questions = [
                "Hello! Thank you for joining us today. Let's start with the basics - could you tell me about yourself?",
                "That's great! Could you tell me about your technical experience and projects you've worked on?",
                "Excellent! Tell me about a significant challenge you faced and how you solved it.",
                "Do you have any questions for me about our company or the role?",
            ]

        # 4. Initialize LangGraph workflow & Silero VAD OFF the event loop
        workflow, vad_plugin = await asyncio.gather(
            asyncio.to_thread(_build_workflow_sync, session_id, candidate_id, questions),
            asyncio.to_thread(_get_cached_vad),
        )
        lg_llm = langchain.LLMAdapter(graph=workflow)

        # 5. Build STT & TTS plugins from explicit Settings
        stt_plugin = build_livekit_stt(settings)
        tts_plugin = build_livekit_tts(settings)

        # 6. Start AgentSession
        session = AgentSession(
            stt=stt_plugin,
            llm=lg_llm,
            tts=tts_plugin,
            vad=vad_plugin,
            turn_handling=TurnHandlingOptions(
                turn_detection=inference.TurnDetector(),
            ),
        )

        logger.info("Starting AgentSession for room=%s (rss_mb=%s)", room_name, _get_process_rss_mb())
        await session.start(
            room=ctx.room,
            agent=Assistant(),
        )

        # 7. Trigger bounded initial greeting
        try:
            await asyncio.wait_for(
                session.generate_reply(
                    instructions="Welcome the candidate warmly to MockMate Hire, introduce yourself as the AI interviewer, and ask them to introduce themselves."
                ),
                timeout=30.0,
            )
            logger.info("Initial greeting spoken for room=%s", room_name)
        except asyncio.TimeoutError:
            logger.warning("Initial greeting timed out for room=%s", room_name)
        except Exception as exc:
            logger.error("Initial greeting failed for room=%s: %s", room_name, type(exc).__name__)
    except asyncio.CancelledError:
        logger.info("LiveKit job cancelled for room=%s", room_name)
        await _cleanup("cancelled")
        raise
    except Exception as exc:
        logger.error("LiveKit job failed for room=%s: %s", room_name, type(exc).__name__)
        await _cleanup("error")
        raise


def build_worker_options() -> WorkerOptions:
    return WorkerOptions(
        entrypoint_fnc=my_agent,
        request_fnc=request_fnc,
        job_executor_type=_resolve_job_executor(),
        num_idle_processes=settings.LIVEKIT_NUM_IDLE_PROCESSES,
        load_threshold=settings.LIVEKIT_LOAD_THRESHOLD,
        job_memory_warn_mb=settings.LIVEKIT_JOB_MEMORY_WARN_MB,
        job_memory_limit_mb=settings.LIVEKIT_JOB_MEMORY_LIMIT_MB,
        prewarm_fnc=None,
    )


if __name__ == "__main__":
    settings.validate_startup_config()
    logger.info(
        "Starting LiveKit worker (executor=%s max_concurrent=%d rag=%s rss_mb=%s) config=%s",
        settings.LIVEKIT_JOB_EXECUTOR,
        settings.LIVEKIT_MAX_CONCURRENT_JOBS,
        settings.ENABLE_COMPANY_RAG,
        _get_process_rss_mb(),
        settings.safe_summary(),
    )
    cli.run_app(build_worker_options())
