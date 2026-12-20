import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.interview import Interview
from app.models.report import Report
from app.models.session import InterviewSession
from app.schemas.report import ReportRead, ScoreHistoryItem
from app.services.candidate_service import get_candidate_report, list_candidates


def test_report_read_schema_serializes_string_question_labels():
    report = ReportRead(
        id="r1",
        name="Candidate A",
        role="Backend Engineer",
        interviewDate="2026-12-20",
        overall_score=84,
        recommendation="review",
        strengths=["Clear"],
        weaknesses=["Depth"],
        suggestions=["Add metrics"],
        scores={"technical": 86, "communication": 84, "confidence": 79},
        score_history=[ScoreHistoryItem(question="Q1", score=80), ScoreHistoryItem(question="Q2", score=86)],
    )
    payload = report.model_dump()
    assert payload["score_history"] == [{"question": "Q1", "score": 80}, {"question": "Q2", "score": 86}]


@pytest.mark.asyncio
async def test_candidate_service_and_report_ownership_isolation(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    int_a = Interview(
        id="int-rec-a",
        title="Role A",
        role="Role A",
        experience_level="mid",
        duration_minutes=30,
        status="active",
        recruiter_id=seeded_users["rec_a"].id,
    )
    sess_a = InterviewSession(id="sess-a", interview_id=int_a.id, candidate_id=seeded_users["cand_a"].id, status="completed")
    rep_a = Report(
        id="rep-a",
        session_id=sess_a.id,
        candidate_id=seeded_users["cand_a"].id,
        overall_score=90,
        recommendation="recommended",
        strengths=["Great"],
        weaknesses=["Minor"],
        suggestions=["Ship"],
    )
    db_session.add_all([int_a, sess_a, rep_a])
    await db_session.commit()

    # Service-level ownership checks
    rec_a_candidates = await list_candidates(db_session, recruiter_id=seeded_users["rec_a"].id)
    rec_b_candidates = await list_candidates(db_session, recruiter_id=seeded_users["rec_b"].id)
    assert [c.id for c in rec_a_candidates] == [seeded_users["cand_a"].id]
    assert rec_b_candidates == []

    report_a = await get_candidate_report(db_session, seeded_users["cand_a"].id, recruiter_id=seeded_users["rec_a"].id)
    assert report_a is not None
    assert report_a.score_history[0].question == "Q1"

    assert await get_candidate_report(db_session, seeded_users["cand_a"].id, recruiter_id=seeded_users["rec_b"].id) is None

    # API-level checks
    set_auth_user(seeded_users["rec_a"])
    assert (await api_client.get("/api/candidates/")).status_code == 200
    assert (await api_client.get(f"/api/reports/{seeded_users['cand_a'].id}")).status_code == 200

    set_auth_user(seeded_users["rec_b"])
    assert (await api_client.get("/api/candidates/")).json() == []
    assert (await api_client.get(f"/api/reports/{seeded_users['cand_a'].id}")).status_code == 404

    set_auth_user(seeded_users["cand_a"])
    assert (await api_client.get(f"/api/reports/{seeded_users['cand_a'].id}")).status_code == 200

    set_auth_user(seeded_users["cand_b"])
    assert (await api_client.get(f"/api/reports/{seeded_users['cand_a'].id}")).status_code == 403
