import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Single validated application configuration loaded from environment and backend/.env."""

    PROJECT_NAME: str = "MockMate Hire API"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"

    # Required core infrastructure settings
    DATABASE_URL: str = Field(..., min_length=1)

    CLERK_JWK_URL: str = Field(..., min_length=1)
    CLERK_ISSUER: str = Field(..., min_length=1)
    CLERK_AUDIENCE: Optional[str] = None
    CLERK_JWKS_TTL_SECONDS: int = Field(default=3600, ge=60, le=86400)

    LIVEKIT_API_KEY: str = Field(..., min_length=1)
    LIVEKIT_API_SECRET: str = Field(..., min_length=1)
    LIVEKIT_URL: str = Field(..., min_length=1)
    LIVEKIT_TOKEN_TTL_MINUTES: int = Field(default=30, ge=1, le=240)

    # Database pool configuration (applied for non-SQLite engines such as PostgreSQL)
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=5, ge=0, le=50)
    DB_POOL_RECYCLE_SECONDS: int = Field(default=1800, ge=60, le=86400)

    # LiveKit worker runtime tuning (defaults tuned for low-memory containers like Render 512 MB)
    LIVEKIT_JOB_EXECUTOR: Literal["thread", "process"] = "thread"
    LIVEKIT_NUM_IDLE_PROCESSES: int = Field(default=0, ge=0, le=8)
    LIVEKIT_LOAD_THRESHOLD: float = Field(default=0.85, ge=0.1, le=10.0)
    LIVEKIT_JOB_MEMORY_WARN_MB: float = Field(default=350.0, ge=100.0, le=16384.0)
    LIVEKIT_JOB_MEMORY_LIMIT_MB: float = Field(default=0.0, ge=0.0, le=16384.0)
    LIVEKIT_MAX_CONCURRENT_JOBS: int = Field(default=1, ge=1, le=16)
    ENABLE_COMPANY_RAG: bool = True

    # Storage & upload constraints
    RESUME_STORAGE_DIR: str = "./storage/resumes"
    MAX_RESUME_SIZE_BYTES: int = Field(default=5 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    ALLOWED_RESUME_EXTENSIONS: List[str] = [".pdf"]

    # Explicit AI provider selection (never inferred solely from API key presence)
    STT_PROVIDER: Literal["deepgram", "livekit_inference"] = "deepgram"
    LLM_PROVIDER: Literal["gemini", "openai"] = "gemini"
    TTS_PROVIDER: Literal["cartesia", "deepgram", "livekit_inference"] = "cartesia"
    TTS_FALLBACK_PROVIDER: Literal["deepgram", "livekit_inference", "none"] = "deepgram"

    # AI provider credentials & model settings
    # No unsupported hardcoded Gemini default; set GEMINI_MODEL explicitly in environment.
    GOOGLE_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: Optional[str] = None
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"

    # AI client timeout, concurrency & retry bounds (seconds / attempts)
    LLM_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0, le=120.0)
    VOICE_LLM_TIMEOUT_SECONDS: float = Field(default=12.0, ge=1.0, le=60.0)
    LLM_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    LLM_RETRY_BACKOFF_SECONDS: float = Field(default=0.5, ge=0.0, le=10.0)
    AI_MAX_CONCURRENCY: int = Field(default=4, ge=1, le=32)

    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    DEEPGRAM_API_KEY: Optional[str] = None
    DEEPGRAM_STT_MODEL: str = "nova-3"
    DEEPGRAM_TTS_MODEL: str = "aura-helios-en"

    CARTESIA_API_KEY: Optional[str] = None
    CARTESIA_MODEL: str = "sonic-3"
    CARTESIA_VOICE_ID: str = "f786b574-daa5-4673-aa0c-cbe3e8534c02"

    # RAG optional path overrides
    COMPANY_PDF_PATH: Optional[str] = None
    CHROMA_DIR: Optional[str] = None

    # CORS configuration
    ALLOWED_HOSTS: List[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
    ]

    ALLOW_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:3000",
    ]
    ALLOW_ORIGIN_REGEX: Optional[str] = None

    @field_validator("ALLOW_ORIGINS", "ALLOWED_HOSTS", "ALLOWED_RESUME_EXTENSIONS", mode="before")
    @classmethod
    def parse_string_list(cls, value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            except Exception:
                pass
            return [v.strip() for v in stripped.split(",") if v.strip()]
        return value

    @field_validator(
        "DATABASE_URL",
        "CLERK_JWK_URL",
        "CLERK_ISSUER",
        "LIVEKIT_API_KEY",
        "LIVEKIT_API_SECRET",
        "LIVEKIT_URL",
        mode="after",
    )
    @classmethod
    def reject_blank_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Required setting cannot be blank")
        return cleaned

    @property
    def effective_google_api_key(self) -> Optional[str]:
        return self.GOOGLE_API_KEY or self.GEMINI_API_KEY

    def validate_startup_config(self) -> None:
        """Explicit startup validation hook that never prints secret values."""
        missing_required: List[str] = []
        for field_name in (
            "DATABASE_URL",
            "CLERK_JWK_URL",
            "CLERK_ISSUER",
            "LIVEKIT_API_KEY",
            "LIVEKIT_API_SECRET",
            "LIVEKIT_URL",
        ):
            val = getattr(self, field_name, None)
            if not isinstance(val, str) or not val.strip():
                missing_required.append(field_name)
        if missing_required:
            raise ValueError(f"Missing required environment settings: {', '.join(missing_required)}")

    def safe_summary(self) -> Dict[str, Any]:
        """Returns non-secret operational metadata safe for structured startup logs."""
        return {
            "project": self.PROJECT_NAME,
            "environment": self.ENVIRONMENT,
            "stt_provider": self.STT_PROVIDER,
            "llm_provider": self.LLM_PROVIDER,
            "tts_provider": self.TTS_PROVIDER,
            "tts_fallback_provider": self.TTS_FALLBACK_PROVIDER,
            "gemini_model": self.GEMINI_MODEL or "<unset>",
            "gemini_embedding_model": self.GEMINI_EMBEDDING_MODEL,
            "llm_timeout_seconds": self.LLM_TIMEOUT_SECONDS,
            "llm_max_retries": self.LLM_MAX_RETRIES,
            "deepgram_stt_model": self.DEEPGRAM_STT_MODEL,
            "deepgram_tts_model": self.DEEPGRAM_TTS_MODEL,
            "cartesia_model": self.CARTESIA_MODEL,
            "keys_present": {
                "google_api_key": bool(self.effective_google_api_key),
                "openai_api_key": bool(self.OPENAI_API_KEY),
                "deepgram_api_key": bool(self.DEEPGRAM_API_KEY),
                "cartesia_api_key": bool(self.CARTESIA_API_KEY),
                "clerk_audience": bool(self.CLERK_AUDIENCE),
            },
            "allow_origins_count": len(self.ALLOW_ORIGINS),
            "allow_origin_regex_enabled": bool(self.ALLOW_ORIGIN_REGEX),
            "max_resume_size_bytes": self.MAX_RESUME_SIZE_BYTES,
        }

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
