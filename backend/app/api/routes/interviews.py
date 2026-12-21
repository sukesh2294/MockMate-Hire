from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db_session, require_candidate, require_recruiter
from app.models.interview import Interview
from app.models.report import Report
from app.models.session import InterviewSession
from app.models.user import User
from app.schemas.interview import InterviewCreate, InterviewRead
from app.schemas.user import UserRead
from app.services.analysis_service import evaluate_answer
from app.services.interview_service import (
    create_interview,
    get_dashboard_stats,
    get_interview_by_id,
    list_interviews_for_recruiter,
    list_open_interviews,
)
from app.services.resume_service import get_active_resume_skills_and_text

router = APIRouter()


@router.get("/", response_model=List[InterviewRead])
async def list_interviews(
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> List[InterviewRead]:
    if current_user.role == "recruiter":
        interviews = await list_interviews_for_recruiter(db, current_user.id)
    else:
        interviews = await list_open_interviews(db)
    return [
        InterviewRead(
            id=item.id,
            title=item.title,
            role=item.role,
            experience_level=item.experience_level,
            duration_minutes=item.duration_minutes,
            status=item.status,
            questions=item.questions,
        )
        for item in interviews
    ]


@router.post("/", response_model=InterviewRead, status_code=status.HTTP_201_CREATED)
async def create_new_interview(
    payload: InterviewCreate,
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
) -> InterviewRead:
    interview = await create_interview(db, current_user.id, payload)
    return InterviewRead(
        id=interview.id,
        title=interview.title,
        role=interview.role,
        experience_level=interview.experience_level,
        duration_minutes=interview.duration_minutes,
        status=interview.status,
        questions=interview.questions,
    )


@router.get("/dashboard/stats", response_model=dict)
async def get_dashboard_stats_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    stats = await get_dashboard_stats(db, current_user.id)

    screened_stmt = (
        select(func.count(Report.id))
        .join(InterviewSession, InterviewSession.id == Report.session_id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Interview.recruiter_id == current_user.id)
    )
    screened = await db.scalar(screened_stmt) or 0

    avg_score_stmt = (
        select(func.avg(Report.overall_score))
        .join(InterviewSession, InterviewSession.id == Report.session_id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Interview.recruiter_id == current_user.id)
    )
    avg_score = await db.scalar(avg_score_stmt) or 0.0

    rec_stmt = (
        select(func.count(Report.id))
        .join(InterviewSession, InterviewSession.id == Report.session_id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Interview.recruiter_id == current_user.id, Report.overall_score >= 85)
    )
    recommended = await db.scalar(rec_stmt) or 0

    stats["candidates_screened"] = screened
    stats["average_score"] = round(float(avg_score), 1)
    stats["recommended_candidates"] = recommended
    stats["trends"] = {
        "interviews": 0,
        "screened": 0,
        "score": 0,
        "recommended": 0,
    }
    return stats


@router.get("/dashboard/activity")
async def get_activity_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    """Aggregate real interview & completion counts by month (no mock data)."""
    interview_stmt = select(Interview.created_at).where(Interview.recruiter_id == current_user.id)
    interview_rows = (await db.execute(interview_stmt)).scalars().all()

    completed_stmt = (
        select(InterviewSession.started_at)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(
            Interview.recruiter_id == current_user.id,
            InterviewSession.status == "completed",
        )
    )
    completed_rows = (await db.execute(completed_stmt)).scalars().all()

    buckets: dict[str, dict] = {}
    for dt in interview_rows:
        if dt is None:
            continue
        key = dt.strftime("%Y-%m")
        entry = buckets.setdefault(
            key, {"month": dt.strftime("%b %Y"), "interviews": 0, "completed": 0}
        )
        entry["interviews"] += 1

    for dt in completed_rows:
        if dt is None:
            continue
        key = dt.strftime("%Y-%m")
        entry = buckets.setdefault(
            key, {"month": dt.strftime("%b %Y"), "interviews": 0, "completed": 0}
        )
        entry["completed"] += 1

    return [buckets[key] for key in sorted(buckets.keys())[-6:]]


@router.get("/dashboard/performance")
async def get_performance_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    """Aggregate real candidate report scores by role (no mock category scores)."""
    stmt = (
        select(Interview.role, func.avg(Report.overall_score))
        .join(InterviewSession, InterviewSession.interview_id == Interview.id)
        .join(Report, Report.session_id == InterviewSession.id)
        .where(Interview.recruiter_id == current_user.id)
        .group_by(Interview.role)
        .order_by(func.avg(Report.overall_score).desc())
        .limit(8)
    )
    rows = (await db.execute(stmt)).all()
    return [
        {"category": role, "score": round(float(avg_score), 1)}
        for role, avg_score in rows
        if avg_score is not None
    ]


@router.get("/dashboard/recent-interviews")
async def get_recent_interviews_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(Interview)
        .where(Interview.recruiter_id == current_user.id)
        .order_by(Interview.created_at.desc())
        .limit(5)
    )
    res = await db.execute(stmt)
    items = res.scalars().all()
    results = []
    for item in items:
        avg_score_stmt = (
            select(func.avg(Report.overall_score))
            .join(InterviewSession, InterviewSession.id == Report.session_id)
            .where(InterviewSession.interview_id == item.id)
        )
        avg_score = await db.scalar(avg_score_stmt)
        results.append(
            {
                "id": item.id,
                "role": item.role,
                "status": item.status,
                "avgScore": round(float(avg_score), 1) if avg_score is not None else None,
            }
        )
    return results


@router.get("/dashboard/recent-candidates")
async def get_recent_candidates_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(User, Report, InterviewSession, Interview)
        .join(InterviewSession, InterviewSession.candidate_id == User.id)
        .join(Report, Report.session_id == InterviewSession.id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Interview.recruiter_id == current_user.id)
        .order_by(InterviewSession.started_at.desc())
        .limit(5)
    )
    res = await db.execute(stmt)
    rows = res.all()
    return [
        {
            "id": user.id,
            "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email,
            "role": interview.role,
            "score": report.overall_score,
            "status": report.recommendation,
            "date": session.started_at.strftime("%Y-%m-%d") if session.started_at else None,
        }
        for user, report, session, interview in rows
    ]


@router.get("/dashboard/interview-candidates")
async def get_interview_candidates_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(User, InterviewSession, Report, Interview)
        .join(InterviewSession, InterviewSession.candidate_id == User.id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .join(Report, Report.session_id == InterviewSession.id, isouter=True)
        .where(Interview.recruiter_id == current_user.id)
        .order_by(InterviewSession.started_at.desc())
    )
    res = await db.execute(stmt)
    rows = res.all()
    return [
        {
            "id": user.id,
            "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email,
            "role": interview.role,
            "status": session.status,
            "score": report.overall_score if report else None,
            "date": session.started_at.strftime("%Y-%m-%d") if session.started_at else None,
        }
        for user, session, report, interview in rows
    ]


@router.get("/dashboard/ranking")
async def get_ranking_endpoint(
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(User, Report)
        .join(InterviewSession, InterviewSession.candidate_id == User.id)
        .join(Report, Report.session_id == InterviewSession.id)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(Interview.recruiter_id == current_user.id)
        .order_by(Report.overall_score.desc())
    )
    res = await db.execute(stmt)
    rows = res.all()
    results = []
    for rank, (user, report) in enumerate(rows, start=1):
        results.append(
            {
                "rank": rank,
                "id": user.id,
                "name": f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email,
                "score": report.overall_score,
            }
        )
    return results


@router.get("/{interview_id}", response_model=InterviewRead)
async def get_interview(
    interview_id: str,
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> InterviewRead:
    interview = await get_interview_by_id(db, interview_id)
    if interview is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    if current_user.role == "recruiter":
        if interview.recruiter_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    elif interview.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Interview is not active")

    return InterviewRead(
        id=interview.id,
        title=interview.title,
        role=interview.role,
        experience_level=interview.experience_level,
        duration_minutes=interview.duration_minutes,
        status=interview.status,
        questions=interview.questions,
    )


class AnswerAnalysisRequest(BaseModel):
    answer_text: str = Field(..., min_length=1, max_length=10000)


@router.post("/{interview_id}/analysis")
async def analyze_interview_answer(
    interview_id: str,
    payload: AnswerAnalysisRequest,
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    interview = await get_interview_by_id(db, interview_id)
    if interview is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    if current_user.role == "recruiter":
        if interview.recruiter_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    elif interview.status != "active":
        sess_stmt = select(InterviewSession).where(
            InterviewSession.interview_id == interview_id,
            InterviewSession.candidate_id == current_user.id,
        )
        sess_res = await db.execute(sess_stmt)
        if sess_res.scalars().first() is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    skills, _ = await get_active_resume_skills_and_text(db, current_user.id)
    if not skills:
        skills = ["communication", "technical"]

    return evaluate_answer(payload.answer_text, skills)


@router.put("/{interview_id}", response_model=InterviewRead)
async def update_interview_endpoint(
    interview_id: str,
    payload: InterviewCreate,
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
) -> InterviewRead:
    interview = await get_interview_by_id(db, interview_id)
    if interview is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
    if interview.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    interview.title = payload.title
    interview.role = payload.role
    interview.experience_level = payload.experience_level
    interview.duration_minutes = payload.duration_minutes
    await db.commit()
    refreshed = await db.execute(
        select(Interview).options(selectinload(Interview.questions)).where(Interview.id == interview.id)
    )
    interview = refreshed.scalars().first()
    return InterviewRead(
        id=interview.id,
        title=interview.title,
        role=interview.role,
        experience_level=interview.experience_level,
        duration_minutes=interview.duration_minutes,
        status=interview.status,
        questions=interview.questions,
    )


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview_endpoint(
    interview_id: str,
    current_user: UserRead = Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
):
    interview = await get_interview_by_id(db, interview_id)
    if interview is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
    if interview.recruiter_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    await db.delete(interview)
    await db.commit()
    return None


@router.post("/{interview_id}/sessions", status_code=status.HTTP_201_CREATED)
async def create_interview_session(
    interview_id: str,
    current_user: UserRead = Depends(require_candidate),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    interview = await get_interview_by_id(db, interview_id)
    if interview is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview is not available")

    if interview.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Interview is not open for new sessions",
        )

    session = InterviewSession(interview_id=interview_id, candidate_id=current_user.id)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return {"session_id": session.id, "interview_id": interview_id, "status": session.status}
