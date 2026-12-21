"""Controlled live integration tests for external AI/realtime providers.

All tests are marked `@pytest.mark.live` and skipped during default offline runs.
Run explicitly only with real credentials present in backend/.env:
    pytest -m live -v

Uses strict timeouts and max_retries=0 so live tests never hang indefinitely.
Never prints secret values or candidate PII.
"""
import asyncio
import uuid

import httpx
import pytest
from jose import jwt

from app.ai.client import AIClient
from app.ai.providers import resolve_llm_config, resolve_stt_config, resolve_tts_config
from app.core.config import Settings, get_settings
from app.services.livekit_service import create_livekit_token


def _live_settings() -> Settings:
    """Reload settings directly from environment and backend/.env."""
    get_settings.cache_clear()
    return Settings()


@pytest.mark.live
def test_live_provider_configuration_summary():
    cfg = _live_settings()
    stt = resolve_stt_config(cfg)
    llm = resolve_llm_config(cfg)
    tts = resolve_tts_config(cfg)
    assert stt.provider == "deepgram"
    assert llm.provider == "gemini"
    assert tts.provider in {"cartesia", "deepgram"}


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_gemini_llm_connectivity():
    """Tests configured GEMINI_MODEL with strict 15s timeout and zero retries (no substitution)."""
    cfg = _live_settings()
    llm_cfg = resolve_llm_config(cfg)
    assert llm_cfg.provider == "gemini"

    # Warm one-time SDK import so timeout measures actual provider HTTP latency
    import langchain_google_genai  # noqa: F401
    from langchain_core.messages import HumanMessage

    client = AIClient(cfg=cfg, selection=llm_cfg)
    res = await client.generate_text(
        [HumanMessage(content="Reply with the single word READY.")],
        temperature=0.0,
        timeout_seconds=15.0,
        max_retries=0,
        operation="live_gemini_smoke",
    )
    assert len(res.text.strip()) > 0


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_gemini_embedding_connectivity():
    """Tests configured GEMINI_EMBEDDING_MODEL with bounded timeout (no substitution)."""
    cfg = _live_settings()
    if not cfg.effective_google_api_key:
        pytest.skip("GOOGLE_API_KEY not configured")

    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    emb = GoogleGenerativeAIEmbeddings(
        model=cfg.GEMINI_EMBEDDING_MODEL,
        google_api_key=cfg.effective_google_api_key,
    )
    vec = await asyncio.wait_for(
        asyncio.to_thread(emb.embed_query, "software engineering interview evaluation"),
        timeout=15.0,
    )
    assert len(vec) > 0


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_deepgram_stt_connectivity():
    cfg = _live_settings()
    stt_cfg = resolve_stt_config(cfg)
    assert stt_cfg.provider == "deepgram"

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.get(
            "https://api.deepgram.com/v1/projects",
            headers={"Authorization": f"Token {cfg.DEEPGRAM_API_KEY}"},
        )
    assert res.status_code == 200, f"Deepgram auth check failed with HTTP {res.status_code}"


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_cartesia_tts_connectivity():
    cfg = _live_settings()
    if not cfg.CARTESIA_API_KEY:
        pytest.skip("CARTESIA_API_KEY not configured")

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            "https://api.cartesia.ai/tts/bytes",
            headers={
                "X-API-Key": cfg.CARTESIA_API_KEY,
                "Cartesia-Version": "2025-04-16",
                "Content-Type": "application/json",
            },
            json={
                "model_id": cfg.CARTESIA_MODEL,
                "transcript": "Audio check.",
                "voice": {"mode": "id", "id": cfg.CARTESIA_VOICE_ID},
                "output_format": {"container": "raw", "encoding": "pcm_s16le", "sample_rate": 24000},
            },
        )
    assert res.status_code == 200, f"Cartesia TTS check failed with HTTP {res.status_code}"
    assert len(res.content) > 0


@pytest.mark.live
def test_live_uuid_session_room_token_and_parsing():
    _live_settings()
    session_id = str(uuid.uuid4())
    interview_id = str(uuid.uuid4())
    room_name = f"{session_id}-{interview_id}"

    token = create_livekit_token(
        identity="candidate-live-smoke",
        room_name=room_name,
        ttl_minutes=5,
        metadata={"mode": "interview", "session_id": session_id, "interview_id": interview_id},
    )
    claims = jwt.get_unverified_claims(token)
    assert claims["video"]["room"] == room_name
    extracted = room_name[:36] if len(room_name) >= 73 and room_name[36] == "-" else room_name
    assert extracted == session_id
