from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.auth_service import (
    clear_jwks_cache,
    extract_trusted_role,
    fetch_clerk_jwk_set,
    get_or_create_user,
)


def test_extract_trusted_role_ignores_unsafe_metadata_and_top_level_role():
    assert extract_trusted_role({"unsafe_metadata": {"role": "recruiter"}}) == "candidate"
    assert extract_trusted_role({"metadata": {"role": "recruiter"}}) == "candidate"
    assert extract_trusted_role({"role": "recruiter"}) == "candidate"
    assert extract_trusted_role({"public_metadata": {"role": "admin"}}) == "candidate"


def test_extract_trusted_role_accepts_public_metadata():
    assert extract_trusted_role({"public_metadata": {"role": "recruiter"}}) == "recruiter"
    assert extract_trusted_role({"public_metadata": {"role": "candidate"}}) == "candidate"


@pytest.mark.asyncio
async def test_get_or_create_user_blocks_self_promotion_via_unsafe_metadata(db_session: AsyncSession):
    created = await get_or_create_user(
        db_session,
        {"sub": "clerk-u1", "email": "u1@example.com", "unsafe_metadata": {"role": "recruiter"}},
    )
    assert created.role == "candidate"

    # Subsequent login carrying recruiter claim still cannot self-promote
    updated = await get_or_create_user(
        db_session,
        {"sub": "clerk-u1", "email": "u1@example.com", "public_metadata": {"role": "recruiter"}},
    )
    assert updated.role == "candidate"


@pytest.mark.asyncio
async def test_jwks_fetch_returns_503_on_provider_error():
    clear_jwks_cache()
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.side_effect = httpx.ConnectError("network down")
    with patch("app.services.auth_service.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(HTTPException) as exc_info:
            await fetch_clerk_jwk_set(force_refresh=True)
    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_no_public_recruiter_promotion_endpoint(api_client: AsyncClient, seeded_users):
    res = await api_client.post(
        "/api/auth/provision-recruiter",
        json={"user_id": seeded_users["cand_a"].id},
        headers={"X-Provisioning-Secret": "anything"},
    )
    assert res.status_code in {404, 405}
