import json
from datetime import timedelta
from typing import Any, Dict, Optional

from livekit.api import AccessToken, VideoGrants

from app.core.config import settings


def create_livekit_token(
    identity: str,
    room_name: str,
    ttl_minutes: Optional[int] = None,
    display_name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    allow_room_create: bool = False,
) -> str:
    """Create a scoped, expiring LiveKit JWT token."""
    effective_ttl = ttl_minutes if ttl_minutes is not None else settings.LIVEKIT_TOKEN_TTL_MINUTES

    grant = VideoGrants(
        room_join=True,
        room=room_name,
        room_create=allow_room_create,
        can_publish=True,
        can_subscribe=True,
    )

    token = (
        AccessToken(
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        )
        .with_identity(identity)
        .with_name(display_name or identity)
        .with_ttl(timedelta(minutes=effective_ttl))
        .with_grants(grant)
    )
    if metadata is not None:
        token = token.with_metadata(json.dumps(metadata))

    return token.to_jwt()


def build_livekit_url() -> str:
    return settings.LIVEKIT_URL
