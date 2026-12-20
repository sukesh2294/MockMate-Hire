import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.interview import Interview
from app.models.question import Question
from app.models.report import Report
from app.models.session import InterviewSession


@pytest.mark.asyncio
async def test_get_interview_requires_auth_and_does_not_autoseed(api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user):
    # Unauthenticated -> 401
    unauth = await api_client.get("/api/interviews/does-not-exist")
    assert unauth.status_code == 401

    # Authenticated unknown ID -> 404 and NO row inserted
    set_auth_user(seeded_users["rec_a"])
    missing = await api_client.get("/api/interviews/does-not-exist")
    assert missing.status_code == 404

    count = await db_session.scalar(select(func.count(Interview.id)))
    assert count == 0


@pytest.mark.asyncio
async def test_interview_ownership_and_session_creation_rules(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    interview_active = Interview(
        id="int-active-1",
        title="Backend Engineer",
        role="Backend Engineer",
        experience_level="mid",
        duration_minutes=30,
        status="active",
        recruiter_id=seeded_users["rec_a"].id,
    )
    interview_closed = Interview(
        id="int-closed-1",
        title="Closed Role",
        role="Data Engineer",
        experience_level="senior",
        duration_minutes=30,
        status="closed",
        recruiter_id=seeded_users["rec_a"].id,
    )
    db_session.add_all([interview_active, interview_closed])
    await db_session.commit()

    # Recruiter B cannot read Recruiter A's interview
    set_auth_user(seeded_users["rec_b"])
    assert (await api_client.get("/api/interviews/int-active-1")).status_code == 403

    # Recruiter A can read own interview
    set_auth_user(seeded_users["rec_a"])
    assert (await api_client.get("/api/interviews/int-active-1")).status_code == 200
    # Recruiter cannot start candidate session
    assert (await api_client.post("/api/interviews/int-active-1/sessions")).status_code == 403

    # Candidate can view active interview and create session
    set_auth_user(seeded_users["cand_a"])
    assert (await api_client.get("/api/interviews/int-active-1")).status_code == 200
    sess_res = await api_client.post("/api/interviews/int-active-1/sessions")
    assert sess_res.status_code == 201

    # Candidate cannot view or start closed interview (and status must NOT mutate)
    assert (await api_client.get("/api/interviews/int-closed-1")).status_code == 403
    closed_res = await api_client.post("/api/interviews/int-closed-1/sessions")
    assert closed_res.status_code == 409
    await db_session.refresh(interview_closed)
    assert interview_closed.status == "closed"


@pytest.mark.asyncio
async def test_dashboard_endpoints_regression_no_name_error(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    interview = Interview(
        id="int-dash-1",
        title="Platform Engineer",
        role="Platform Engineer",
        experience_level="mid",
        duration_minutes=30,
        status="active",
        recruiter_id=seeded_users["rec_a"].id,
    )
    q = Question(id="q-1", interview_id=interview.id, text="Explain async.", type="technical", difficulty="medium", position=1)
    sess = InterviewSession(id="sess-dash-1", interview_id=interview.id, candidate_id=seeded_users["cand_a"].id, status="completed")
    rep = Report(
        id="rep-dash-1",
        session_id=sess.id,
        candidate_id=seeded_users["cand_a"].id,
        overall_score=88,
        recommendation="recommended",
        strengths=["Solid"],
        weaknesses=["None"],
        suggestions=["Keep going"],
    )
    db_session.add_all([interview, q, sess, rep])
    await db_session.commit()

    set_auth_user(seeded_users["rec_a"])
    for path in (
        "/api/interviews/dashboard/stats",
        "/api/interviews/dashboard/recent-interviews",
        "/api/interviews/dashboard/recent-candidates",
        "/api/interviews/dashboard/interview-candidates",
        "/api/interviews/dashboard/ranking",
    ):
        res = await api_client.get(path)
        assert res.status_code == 200, f"{path} failed: {res.text}"

    stats = (await api_client.get("/api/interviews/dashboard/stats")).json()
    assert stats["total_interviews"] == 1
    assert stats["candidates_screened"] == 1
    assert stats["average_score"] == 88.0
    assert stats["recommended_candidates"] == 1
