import pytest

from app.ai.providers import resolve_llm_config, resolve_stt_config, resolve_tts_config
from app.core.config import Settings


def _make_settings(**overrides) -> Settings:
    data = {
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "CLERK_JWK_URL": "https://example.clerk.test/.well-known/jwks.json",
        "CLERK_ISSUER": "https://example.clerk.test",
        "LIVEKIT_API_KEY": "lk-key",
        "LIVEKIT_API_SECRET": "lk-secret-123456789012345678901234",
        "LIVEKIT_URL": "wss://example.livekit.test",
    }
    data.update(overrides)
    return Settings(_env_file=None, **data)


def test_tts_selects_cartesia_even_when_deepgram_key_present():
    cfg = _make_settings(
        TTS_PROVIDER="cartesia",
        CARTESIA_API_KEY="cartesia-key",
        DEEPGRAM_API_KEY="deepgram-key",
        CARTESIA_MODEL="sonic-3",
    )
    sel = resolve_tts_config(cfg)
    assert sel.provider == "cartesia"
    assert sel.model == "sonic-3"
    assert sel.fallback_used is False


def test_tts_uses_explicit_deepgram_fallback_when_cartesia_key_missing():
    cfg = _make_settings(
        TTS_PROVIDER="cartesia",
        TTS_FALLBACK_PROVIDER="deepgram",
        CARTESIA_API_KEY=None,
        DEEPGRAM_API_KEY="deepgram-key",
        DEEPGRAM_TTS_MODEL="aura-helios-en",
    )
    sel = resolve_tts_config(cfg)
    assert sel.provider == "deepgram"
    assert sel.model == "aura-helios-en"
    assert sel.fallback_used is True


def test_tts_raises_when_primary_missing_and_fallback_disabled():
    cfg = _make_settings(
        TTS_PROVIDER="cartesia",
        TTS_FALLBACK_PROVIDER="none",
        CARTESIA_API_KEY=None,
        DEEPGRAM_API_KEY="deepgram-key",
    )
    with pytest.raises(ValueError, match="TTS_PROVIDER"):
        resolve_tts_config(cfg)


def test_stt_requires_deepgram_key_when_explicitly_selected():
    cfg = _make_settings(STT_PROVIDER="deepgram", DEEPGRAM_API_KEY=None)
    with pytest.raises(ValueError, match="DEEPGRAM_API_KEY"):
        resolve_stt_config(cfg)


def test_llm_requires_google_key_for_gemini():
    cfg = _make_settings(LLM_PROVIDER="gemini", GOOGLE_API_KEY=None, GEMINI_API_KEY=None, GEMINI_MODEL="gemini-3.5-flash-lite")
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        resolve_llm_config(cfg)


def test_llm_requires_gemini_model_when_gemini_selected():
    cfg = _make_settings(LLM_PROVIDER="gemini", GOOGLE_API_KEY="gk", GEMINI_MODEL=None)
    with pytest.raises(ValueError, match="GEMINI_MODEL"):
        resolve_llm_config(cfg)


def test_llm_gemini_selected_explicitly():
    cfg = _make_settings(LLM_PROVIDER="gemini", GOOGLE_API_KEY="gk", OPENAI_API_KEY="ok", GEMINI_MODEL="gemini-3.5-flash-lite")
    sel = resolve_llm_config(cfg)
    assert sel.provider == "gemini"
    assert sel.model == "gemini-3.5-flash-lite"
