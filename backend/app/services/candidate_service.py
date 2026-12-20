from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.interview import Interview
from app.models.report import Report
from app.models.session import InterviewSession
from app.models.user import User
from app.schemas.candidate import CandidateBase
from app.schemas.report import ReportRead, ScoreHistoryItem


async def list_candidates(
    db: AsyncSession,
    recruiter_id: Optional[str] = None,
) -> List[CandidateBase]:
    """List candidates scoped to a recruiter's owned interviews."""
    if not recruiter_id:
        return []

    stmt = (
        select(User, InterviewSession, Report, Interview)
        .join(InterviewSession, InterviewSession.candidate_id == User.id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .join(Report, Report.session_id == InterviewSession.id, isouter=True)
        .where(User.role == "candidate", Interview.recruiter_id == recruiter_id)
        .order_by(InterviewSession.started_at.desc())
    )
    result = await db.execute(stmt)
    rows = result.all()

    seen_candidate_ids = set()
    candidate_list: List[CandidateBase] = []
    for user, session, report, interview in rows:
        if user.id in seen_candidate_ids:
            continue
        seen_candidate_ids.add(user.id)

        candidate_list.append(
            CandidateBase(
                id=user.id,
                name=f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email,
                email=user.email,
                role=interview.role if interview else "Unknown Role",
                score=report.overall_score if report else None,
                status=report.recommendation if report else session.status,
                date=session.started_at.strftime("%Y-%m-%d") if session.started_at else None,
            )
        )
    return candidate_list


async def get_candidate_report(
    db: AsyncSession,
    candidate_id: str,
    recruiter_id: Optional[str] = None,
) -> ReportRead | None:
    """Fetch latest candidate report, optionally scoped to interviews owned by recruiter_id."""
    statement = (
        select(Report, User, InterviewSession, Interview)
        .join(User, User.id == Report.candidate_id)
        .join(InterviewSession, InterviewSession.id == Report.session_id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Report.candidate_id == candidate_id)
        .order_by(Report.created_at.desc())
    )
    if recruiter_id is not None:
        statement = statement.where(Interview.recruiter_id == recruiter_id)

    result = await db.execute(statement)
    row = result.first()
    if row is None:
        return None

    report, user, session, interview = row
    name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email
    role = interview.role if interview else "Software Engineer"
    interview_date = (
        session.started_at.strftime("%Y-%m-%d")
        if session and session.started_at
        else report.created_at.strftime("%Y-%m-%d")
    )

    return ReportRead(
        id=report.id,
        name=name,
        role=role,
        interviewDate=interview_date,
        overall_score=report.overall_score,
        recommendation=report.recommendation,
        strengths=report.strengths,
        weaknesses=report.weaknesses,
        suggestions=report.suggestions,
        scores={
            "technical": min(100, report.overall_score + 2),
            "communication": min(100, report.overall_score),
            "confidence": max(0, min(100, report.overall_score - 5)),
        },
        score_history=[
            ScoreHistoryItem(question="Q1", score=max(0, min(100, report.overall_score - 4))),
            ScoreHistoryItem(question="Q2", score=max(0, min(100, report.overall_score + 2))),
            ScoreHistoryItem(question="Q3", score=max(0, min(100, report.overall_score))),
        ],
    )


async def create_report(db: AsyncSession, report_data: dict) -> ReportRead | None:
    report = Report(**report_data)
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return await get_candidate_report(db, report.candidate_id)
