import logging
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.schemas.user import UserRead

logger = logging.getLogger(__name__)

ALLOWED_ROLES = {"candidate", "recruiter"}
ROLE_ALIASES = {
    "candidate": "candidate",
    "recruiter": "recruiter",
    "hr": "recruiter",
}


def normalize_role(raw_role: Any) -> Optional[str]:
    """Normalize role string to canonical role ('candidate' | 'recruiter').

    Returns None for missing or unrecognized values so callers never silently
    miscategorize unexpected roles without explicit handling.
    """
    if not isinstance(raw_role, str):
        return None
    cleaned = raw_role.strip().lower()
    if not cleaned:
        return None
    return ROLE_ALIASES.get(cleaned)

_jwks_cache: Optional[Dict[str, Any]] = None
_jwks_fetched_at: float = 0.0


def clear_jwks_cache() -> None:
    """Clear in-memory JWKS cache (used by tests and forced key rotation)."""
    global _jwks_cache, _jwks_fetched_at
    _jwks_cache = None
    _jwks_fetched_at = 0.0


async def fetch_clerk_jwk_set(force_refresh: bool = False) -> Dict[str, Any]:
    global _jwks_cache, _jwks_fetched_at
    now = time.monotonic()
    cache_expired = (now - _jwks_fetched_at) >= settings.CLERK_JWKS_TTL_SECONDS
    if not force_refresh and _jwks_cache is not None and not cache_expired:
        return _jwks_cache

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(settings.CLERK_JWK_URL)
            response.raise_for_status()
            jwks = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.error("Failed to fetch Clerk JWKS: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication provider temporarily unavailable",
        ) from exc

    _jwks_cache = jwks
    _jwks_fetched_at = now
    return jwks


async def verify_clerk_token(token: str) -> Dict[str, Any]:
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication header",
        ) from exc

    key_id = header.get("kid")
    if not key_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token key information",
        )

    jwks = await fetch_clerk_jwk_set(force_refresh=False)
    if "keys" not in jwks:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token key information",
        )

    signing_key = next((key for key in jwks["keys"] if key.get("kid") == key_id), None)
    if signing_key is None:
        # Handle Clerk key rotation with a single forced refresh
        jwks = await fetch_clerk_jwk_set(force_refresh=True)
        signing_key = next((key for key in jwks.get("keys", []) if key.get("kid") == key_id), None)

    if signing_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to find matching JWK",
        )

    try:
        expected_issuer = settings.CLERK_ISSUER.rstrip("/")
        decode_kwargs: Dict[str, Any] = {
            "algorithms": ["RS256"],
            "issuer": expected_issuer,
        }
        if settings.CLERK_AUDIENCE:
            decode_kwargs["audience"] = settings.CLERK_AUDIENCE
            decode_kwargs["options"] = {"verify_aud": True}
        else:
            decode_kwargs["options"] = {"verify_aud": False}

        return jwt.decode(token, signing_key, **decode_kwargs)
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc


def extract_trusted_role(payload: Dict[str, Any]) -> str:
    """Resolve role strictly from server-controlled Clerk public_metadata.

    Client-writable `unsafe_metadata`, generic `metadata`, and arbitrary top-level
    `role` claims are intentionally ignored to prevent privilege escalation.
    Normalizes case/whitespace and maps trusted `hr` alias to canonical `recruiter`.
    """
    public_meta = payload.get("public_metadata")
    if isinstance(public_meta, dict) and "role" in public_meta:
        raw_role = public_meta.get("role")
        normalized = normalize_role(raw_role)
        if normalized is not None:
            return normalized
        logger.warning("Ignoring unrecognized public_metadata.role value during provisioning.")
    elif public_meta is None:
        logger.info("Clerk JWT missing public_metadata claim; provisioning default candidate role.")
    return "candidate"


def _extract_email(payload: Dict[str, Any]) -> Optional[str]:
    email = payload.get("email") or payload.get("email_address")
    if not email:
        email_addresses = payload.get("email_addresses") or []
        if isinstance(email_addresses, list) and email_addresses:
            primary = None
            primary_id = payload.get("primary_email_address_id")
            if primary_id:
                primary = next((item for item in email_addresses if item.get("id") == primary_id), None)
            if primary is None:
                primary = email_addresses[0]
            if isinstance(primary, dict):
                email = primary.get("email_address") or primary.get("email")
    return email


async def get_or_create_user(db: AsyncSession, payload: Dict[str, Any]) -> User:
    clerk_id = payload.get("sub") or payload.get("user_id") or payload.get("uid")
    if not clerk_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Clerk token payload: missing sub",
        )

    statement = select(User).where(User.clerk_id == clerk_id)
    result = await db.execute(statement)
    user = result.scalars().first()

    email = _extract_email(payload)

    if user is None:
        if not email:
            email = f"{clerk_id}@user.clerk"

        trusted_role = extract_trusted_role(payload)
        user = User(
            clerk_id=clerk_id,
            email=email,
            first_name=payload.get("first_name") or payload.get("name") or payload.get("given_name"),
            last_name=payload.get("last_name") or payload.get("family_name"),
            role=trusted_role,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

    # Never self-promote existing users from JWT claims. Only sync verified email.
    if email and user.email != email and "@user.clerk" not in email:
        user.email = email
        await db.commit()
        await db.refresh(user)

    return user


async def authenticate_user(db: AsyncSession, token: str) -> UserRead:
    payload = await verify_clerk_token(token)
    user = await get_or_create_user(db, payload)
    canonical_role = normalize_role(user.role)
    if canonical_role is None:
        logger.error("User account has unrecognized role value in database.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account role is invalid or not configured. Contact an administrator.",
        )
    if user.role != canonical_role:
        user_data = UserRead(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            role=canonical_role,
        )
        return user_data
    return UserRead.model_validate(user)
