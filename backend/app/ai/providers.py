import logging
from dataclasses import dataclass
from typing import Optional

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderSelection:
    capability: str
    provider: str
    model: str
    uses_api_key: bool
    fallback_used: bool = False


def resolve_stt_config(cfg: Optional[Settings] = None) -> ProviderSelection:
    """Explicit STT provider resolution. Default: Deepgram."""
    active = cfg or settings
    if active.STT_PROVIDER == "deepgram":
        if not active.DEEPGRAM_API_KEY:
            raise ValueError(
                "STT_PROVIDER is set to 'deepgram' but DEEPGRAM_API_KEY is missing."
            )
        return ProviderSelection(
            capability="stt",
            provider="deepgram",
            model=active.DEEPGRAM_STT_MODEL,
            uses_api_key=True,
        )
    if active.STT_PROVIDER == "livekit_inference":
        return ProviderSelection(
            capability="stt",
            provider="livekit_inference",
            model=f"deepgram/{active.DEEPGRAM_STT_MODEL}",
            uses_api_key=False,
        )
    raise ValueError(f"Unsupported STT_PROVIDER: {active.STT_PROVIDER}")


def resolve_llm_config(cfg: Optional[Settings] = None) -> ProviderSelection:
    """Explicit LLM provider resolution. Default: Gemini."""
    active = cfg or settings
    if active.LLM_PROVIDER == "gemini":
        if not active.effective_google_api_key:
            raise ValueError(
                "LLM_PROVIDER is set to 'gemini' but GOOGLE_API_KEY/GEMINI_API_KEY is missing."
            )
        if not active.GEMINI_MODEL or not active.GEMINI_MODEL.strip():
            raise ValueError(
                "LLM_PROVIDER is set to 'gemini' but GEMINI_MODEL is not configured."
            )
        return ProviderSelection(
            capability="llm",
            provider="gemini",
            model=active.GEMINI_MODEL.strip(),
            uses_api_key=True,
        )
    if active.LLM_PROVIDER == "openai":
        if not active.OPENAI_API_KEY:
            raise ValueError(
                "LLM_PROVIDER is set to 'openai' but OPENAI_API_KEY is missing."
            )
        return ProviderSelection(
            capability="llm",
            provider="openai",
            model=active.OPENAI_MODEL,
            uses_api_key=True,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {active.LLM_PROVIDER}")


def resolve_tts_config(cfg: Optional[Settings] = None) -> ProviderSelection:
    """Explicit TTS provider resolution. Primary: Cartesia; optional fallback: Deepgram Aura.

    Never switches to Deepgram solely because DEEPGRAM_API_KEY exists.
    """
    active = cfg or settings
    primary = active.TTS_PROVIDER

    if primary == "cartesia":
        if active.CARTESIA_API_KEY:
            return ProviderSelection(
                capability="tts",
                provider="cartesia",
                model=active.CARTESIA_MODEL,
                uses_api_key=True,
            )
    elif primary == "deepgram":
        if active.DEEPGRAM_API_KEY:
            return ProviderSelection(
                capability="tts",
                provider="deepgram",
                model=active.DEEPGRAM_TTS_MODEL,
                uses_api_key=True,
            )
    elif primary == "livekit_inference":
        return ProviderSelection(
            capability="tts",
            provider="livekit_inference",
            model=f"cartesia/{active.CARTESIA_MODEL}",
            uses_api_key=False,
        )
    else:
        raise ValueError(f"Unsupported TTS_PROVIDER: {primary}")

    # Primary provider credentials missing: only use configured explicit fallback
    fallback = active.TTS_FALLBACK_PROVIDER
    if fallback == "deepgram" and active.DEEPGRAM_API_KEY:
        logger.warning(
            "Primary TTS provider '%s' missing credentials; using explicit fallback 'deepgram' (%s).",
            primary,
            active.DEEPGRAM_TTS_MODEL,
        )
        return ProviderSelection(
            capability="tts",
            provider="deepgram",
            model=active.DEEPGRAM_TTS_MODEL,
            uses_api_key=True,
            fallback_used=True,
        )
    if fallback == "livekit_inference":
        logger.warning(
            "Primary TTS provider '%s' missing credentials; using explicit fallback 'livekit_inference'.",
            primary,
        )
        return ProviderSelection(
            capability="tts",
            provider="livekit_inference",
            model=f"cartesia/{active.CARTESIA_MODEL}",
            uses_api_key=False,
            fallback_used=True,
        )

    raise ValueError(
        f"TTS_PROVIDER '{primary}' is not configured with required API key and no usable TTS_FALLBACK_PROVIDER is available."
    )


def build_livekit_stt(cfg: Optional[Settings] = None):
    """Instantiate configured LiveKit STT plugin using explicit Settings."""
    active = cfg or settings
    selection = resolve_stt_config(active)
    if selection.provider == "deepgram":
        from livekit.plugins import deepgram

        return deepgram.STT(model=selection.model, api_key=active.DEEPGRAM_API_KEY)
    from livekit.agents import inference

    return inference.STT(model=selection.model)


def build_livekit_tts(cfg: Optional[Settings] = None):
    """Instantiate configured LiveKit TTS plugin using explicit Settings."""
    active = cfg or settings
    selection = resolve_tts_config(active)
    if selection.provider == "cartesia":
        from livekit.plugins import cartesia

        return cartesia.TTS(
            api_key=active.CARTESIA_API_KEY,
            model=selection.model,
            voice=active.CARTESIA_VOICE_ID,
            language="en",
        )
    if selection.provider == "deepgram":
        from livekit.plugins import deepgram

        return deepgram.TTS(model=selection.model, api_key=active.DEEPGRAM_API_KEY)
    from livekit.agents import inference

    return inference.TTS(model=selection.model)
