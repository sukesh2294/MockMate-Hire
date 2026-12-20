"""Optional live external API smoke tests.

Run manually with:
    pytest -m live
Skipped automatically in offline CI and default pytest runs.
Never logs or prints API key values.
"""
import pytest

from app.ai.providers import resolve_llm_config, resolve_stt_config, resolve_tts_config
from app.core.config import settings


@pytest.mark.live
def test_live_provider_config_presence_only():
    stt = resolve_stt_config(settings)
    llm = resolve_llm_config(settings)
    tts = resolve_tts_config(settings)
    assert stt.provider in {"deepgram", "livekit_inference"}
    assert llm.provider in {"gemini", "openai"}
    assert tts.provider in {"cartesia", "deepgram", "livekit_inference"}
