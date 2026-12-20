import pytest
from httpx import AsyncClient
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.interview import Interview
from app.models.practice import PracticeSession
from app.models.session import InterviewSession


@pytest.mark.asyncio
async def test_livekit_token_authorization_and_identity_integrity(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    interview = Interview(
        id="int-lk-1",
        title="Backend",
        role="Backend",
        experience_level="mid",
        duration_minutes=30,
        status="active",
        recruiter_id=seeded_users["rec_a"].id,
    )
    sess = InterviewSession(id="sess-lk-1", interview_id=interview.id, candidate_id=seeded_users["cand_a"].id)
    practice = PracticeSession(id="prac-lk-1", candidate_id=seeded_users["cand_a"].id, topic="Python Backend")
    db_session.add_all([interview, sess, practice])
    await db_session.commit()

    # Unauthenticated rejected
    unauth = await api_client.post(
        "/api/livekit/token",
        json={"mode": "practice", "practice_session_id": practice.id, "identity": "ai-agent", "room_name": practice.id},
    )
    assert unauth.status_code == 401

    # Candidate B cannot get token for Candidate A's practice or interview session
    set_auth_user(seeded_users["cand_b"])
    assert (
        await api_client.post(
            "/api/livekit/token",
            json={"mode": "practice", "practice_session_id": practice.id, "identity": "ai-agent", "room_name": practice.id},
        )
    ).status_code == 403
    assert (
        await api_client.post(
            "/api/livekit/token",
            json={"mode": "interview", "interview_id": interview.id, "identity": "ai-agent", "room_name": sess.id},
        )
    ).status_code == 403

    # Candidate A gets scoped token with server-controlled identity & TTL (ignores spoofed "ai-agent")
    set_auth_user(seeded_users["cand_a"])
    res = await api_client.post(
        "/api/livekit/token",
        json={"mode": "interview", "interview_id": interview.id, "identity": "ai-agent", "room_name": sess.id},
    )
    assert res.status_code == 200
    token = res.json()["token"]
    claims = jwt.get_unverified_claims(token)
    assert claims["sub"] == f"candidate-{seeded_users['cand_a'].id}"
    assert claims["video"]["room"] == f"{sess.id}-{interview.id}"
    assert claims["exp"] - claims["nbf"] == settings.LIVEKIT_TOKEN_TTL_MINUTES * 60
