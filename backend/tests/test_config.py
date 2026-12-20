import json

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def _base_kwargs(**overrides):
    data = {
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "CLERK_JWK_URL": "https://example.clerk.test/.well-known/jwks.json",
        "CLERK_ISSUER": "https://example.clerk.test",
        "LIVEKIT_API_KEY": "lk-super-secret-key",
        "LIVEKIT_API_SECRET": "lk-super-secret-value-1234567890",
        "LIVEKIT_URL": "wss://example.livekit.test",
        "GOOGLE_API_KEY": "google-secret-value",
        "DEEPGRAM_API_KEY": "deepgram-secret-value",
        "CARTESIA_API_KEY": "cartesia-secret-value",
    }
    data.update(overrides)
    return data


def test_settings_rejects_blank_required_value():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **_base_kwargs(DATABASE_URL="   "))


def test_settings_parses_json_and_csv_origins():
    s_json = Settings(_env_file=None, **_base_kwargs(ALLOW_ORIGINS='["https://a.example", "https://b.example"]'))
    assert s_json.ALLOW_ORIGINS == ["https://a.example", "https://b.example"]

    s_csv = Settings(_env_file=None, **_base_kwargs(ALLOW_ORIGINS="https://a.example, https://b.example"))
    assert s_csv.ALLOW_ORIGINS == ["https://a.example", "https://b.example"]


def test_settings_safe_summary_never_exposes_secrets():
    s = Settings(_env_file=None, **_base_kwargs())
    summary_text = json.dumps(s.safe_summary())
    assert "lk-super-secret-key" not in summary_text
    assert "lk-super-secret-value" not in summary_text
    assert "google-secret-value" not in summary_text
    assert "deepgram-secret-value" not in summary_text
    assert "cartesia-secret-value" not in summary_text
    assert s.safe_summary()["keys_present"]["google_api_key"] is True


def test_settings_effective_google_api_key_alias():
    s = Settings(_env_file=None, **_base_kwargs(GOOGLE_API_KEY=None, GEMINI_API_KEY="alias-key"))
    assert s.effective_google_api_key == "alias-key"
