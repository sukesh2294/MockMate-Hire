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


@pytest.mark.asyncio
async def test_unprefixed_me_route_is_not_exposed(api_client: AsyncClient):
    res = await api_client.get("/me")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_health_ping_routes(api_client: AsyncClient):
    assert (await api_client.get("/api/health/ping")).status_code == 200
    assert (await api_client.get("/health/ping")).status_code == 200


@pytest.mark.asyncio
async def test_me_requires_authentication(api_client: AsyncClient):
    res = await api_client.get("/api/me")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_rejects_invalid_jwt(api_client: AsyncClient):
    res = await api_client.get("/api/me", headers={"Authorization": "Bearer not-a-valid-jwt"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_authenticated_candidate_and_recruiter(
    api_client: AsyncClient, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["cand_a"])
    cand_res = await api_client.get("/api/me")
    assert cand_res.status_code == 200
    assert cand_res.json()["id"] == seeded_users["cand_a"].id
    assert cand_res.json()["role"] == "candidate"

    set_auth_user(seeded_users["rec_a"])
    rec_res = await api_client.get("/api/me")
    assert rec_res.status_code == 200
    assert rec_res.json()["id"] == seeded_users["rec_a"].id
    assert rec_res.json()["role"] == "recruiter"


@pytest.mark.asyncio
async def test_me_provisions_missing_user_with_trusted_role(api_client: AsyncClient):
    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-new-candidate",
                "email": "new.candidate@example.com",
                "first_name": "New",
                "last_name": "Candidate",
                "unsafe_metadata": {"role": "recruiter"},
            }
        ),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == "new.candidate@example.com"
    assert body["role"] == "candidate"


@pytest.mark.asyncio
async def test_me_rejects_token_missing_sub(api_client: AsyncClient):
    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(return_value={"email": "no-sub@example.com"}),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_role_protected_endpoints_enforce_role(
    api_client: AsyncClient, seeded_users, set_auth_user
):
    set_auth_user(seeded_users["cand_a"])
    cand_hitting_recruiter = await api_client.get("/api/candidates/")
    assert cand_hitting_recruiter.status_code == 403

    set_auth_user(seeded_users["rec_a"])
    rec_hitting_candidate = await api_client.get("/api/candidates/me/resumes")
    assert rec_hitting_candidate.status_code == 403


@pytest.mark.asyncio
async def test_me_provisions_recruiter_when_public_metadata_role_present(api_client: AsyncClient):
    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-new-recruiter",
                "email": "new.recruiter@example.com",
                "public_metadata": {"role": "recruiter"},
            }
        ),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 200
    assert res.json()["role"] == "recruiter"


@pytest.mark.asyncio
async def test_me_defaults_to_candidate_when_public_metadata_absent_or_invalid(api_client: AsyncClient):
    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-no-meta-recruiter",
                "email": "nometa@example.com",
            }
        ),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 200
    assert res.json()["role"] == "candidate"

    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-invalid-role",
                "email": "badrole@example.com",
                "public_metadata": {"role": "superadmin"},
            }
        ),
    ):
        res2 = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res2.status_code == 200
    assert res2.json()["role"] == "candidate"


@pytest.mark.asyncio
async def test_me_handles_provisioning_failure_without_fake_user(api_client: AsyncClient):
    from fastapi import HTTPException, status

    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(return_value={"sub": "clerk-fail", "email": "fail@example.com"}),
    ), patch(
        "app.services.auth_service.get_or_create_user",
        new=AsyncMock(
            side_effect=HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable",
            )
        ),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 503


def test_normalize_role_handles_hr_and_case_variants_without_defaulting():
    from app.services.auth_service import normalize_role

    assert normalize_role("candidate") == "candidate"
    assert normalize_role(" Candidate ") == "candidate"
    assert normalize_role("recruiter") == "recruiter"
    assert normalize_role("Recruiter") == "recruiter"
    assert normalize_role("hr") == "recruiter"
    assert normalize_role(" HR ") == "recruiter"
    assert normalize_role("") is None
    assert normalize_role(None) is None
    assert normalize_role("admin") is None
    assert normalize_role("superadmin") is None


@pytest.mark.asyncio
async def test_me_provisions_hr_alias_as_recruiter_and_blocks_unsafe_hr(api_client: AsyncClient):
    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-hr-user",
                "email": "hr@example.com",
                "public_metadata": {"role": "HR"},
            }
        ),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 200
    assert res.json()["role"] == "recruiter"

    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(
            return_value={
                "sub": "clerk-unsafe-hr",
                "email": "unsafehr@example.com",
                "unsafe_metadata": {"role": "HR"},
            }
        ),
    ):
        res2 = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res2.status_code == 200
    assert res2.json()["role"] == "candidate"


@pytest.mark.asyncio
async def test_authenticate_user_normalizes_legacy_db_hr_and_rejects_invalid_db_role(
    api_client: AsyncClient, db_session: AsyncSession
):
    from app.models.user import User

    hr_user = User(id="hr-legacy", clerk_id="clerk-hr-legacy", email="hr.legacy@example.com", role="HR")
    bad_user = User(id="bad-role", clerk_id="clerk-bad-role", email="bad.role@example.com", role="unknown")
    db_session.add_all([hr_user, bad_user])
    await db_session.commit()

    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(return_value={"sub": "clerk-hr-legacy", "email": "hr.legacy@example.com"}),
    ):
        res = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res.status_code == 200
    assert res.json()["role"] == "recruiter"

    with patch(
        "app.services.auth_service.verify_clerk_token",
        new=AsyncMock(return_value={"sub": "clerk-bad-role", "email": "bad.role@example.com"}),
    ):
        res_bad = await api_client.get("/api/me", headers={"Authorization": "Bearer mocked-token"})
    assert res_bad.status_code == 403
