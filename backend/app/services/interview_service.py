from typing import List

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.interview import Interview
from app.models.question import Question
from app.schemas.interview import InterviewCreate

DEFAULT_QUESTIONS = [
    {"text": "Tell me about yourself.", "type": "behavioral", "difficulty": "easy"},
    {"text": "Describe a challenging problem you solved.", "type": "technical", "difficulty": "medium"},
    {"text": "How do you ensure quality in your work?", "type": "behavioral", "difficulty": "medium"},
    {"text": "Explain a technology you recently used and why.", "type": "technical", "difficulty": "hard"},
    {"text": "How do you prioritize tasks during an interview?", "type": "behavioral", "difficulty": "easy"},
    {"text": "Walk through a system or feature you designed from scratch.", "type": "technical", "difficulty": "hard"},
    {"text": "How do you debug a production issue under time pressure?", "type": "technical", "difficulty": "medium"},
    {"text": "Describe a time you collaborated across teams to ship a project.", "type": "behavioral", "difficulty": "medium"},
    {"text": "What trade-offs do you evaluate when optimizing performance?", "type": "technical", "difficulty": "hard"},
    {"text": "How do you handle conflicting feedback or changing requirements?", "type": "behavioral", "difficulty": "medium"},
]


async def create_interview(db: AsyncSession, recruiter_id: str, payload: InterviewCreate) -> Interview:
    interview = Interview(
        title=payload.title,
        role=payload.role,
        experience_level=payload.experience_level,
        duration_minutes=payload.duration_minutes,
        recruiter_id=recruiter_id,
    )
    db.add(interview)
    await db.flush()

    questions = []
    for index in range(1, payload.question_count + 1):
        if index <= len(DEFAULT_QUESTIONS):
            question_source = DEFAULT_QUESTIONS[index - 1]
            text = question_source["text"]
            q_type = question_source["type"]
            difficulty = question_source["difficulty"]
        else:
            text = f"Share an additional example relevant to {payload.role} ({payload.experience_level}) demonstrating ownership and measurable impact (#{index})."
            q_type = "technical" if index % 2 == 0 else "behavioral"
            difficulty = "medium"
        questions.append(
            Question(
                interview_id=interview.id,
                text=text,
                type=q_type,
                difficulty=difficulty,
                position=index,
            )
        )
    db.add_all(questions)
    await db.commit()
    refreshed = await db.execute(
        select(Interview)
        .options(selectinload(Interview.questions))
        .where(Interview.id == interview.id)
    )
    return refreshed.scalars().one()


async def get_interview_by_id(db: AsyncSession, interview_id: str) -> Interview | None:
    """Fetch an interview by ID without side-effect auto-seeding."""
    statement = (
        select(Interview)
        .options(selectinload(Interview.questions))
        .where(Interview.id == interview_id)
    )
    result = await db.execute(statement)
    return result.scalars().first()


async def list_interviews_for_recruiter(db: AsyncSession, recruiter_id: str) -> List[Interview]:
    statement = (
        select(Interview)
        .options(selectinload(Interview.questions))
        .where(Interview.recruiter_id == recruiter_id)
        .order_by(Interview.created_at.desc())
    )
    result = await db.execute(statement)
    return result.scalars().all()


async def list_open_interviews(db: AsyncSession) -> List[Interview]:
    statement = (
        select(Interview)
        .options(selectinload(Interview.questions))
        .where(Interview.status == "active")
        .order_by(Interview.created_at.desc())
    )
    result = await db.execute(statement)
    return result.scalars().all()


async def get_dashboard_stats(db: AsyncSession, recruiter_id: str) -> dict:
    total = await db.scalar(
        select(func.count(Interview.id)).where(Interview.recruiter_id == recruiter_id)
    )
    return {
        "total_interviews": total or 0,
        "candidates_screened": 0,
        "average_score": 0.0,
        "recommended_candidates": 0,
    }
