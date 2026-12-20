from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_session
from app.core.config import settings
from app.models.interview import Interview
from app.models.practice import PracticeSession
from app.models.session import InterviewSession
from app.schemas.livekit import LiveKitRoomRequest, LiveKitTokenResponse
from app.schemas.user import UserRead
from app.services.livekit_service import build_livekit_url, create_livekit_token

router = APIRouter()


@router.post("/token", response_model=LiveKitTokenResponse)
async def create_livekit_session(
    payload: LiveKitRoomRequest,
    current_user: UserRead = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> LiveKitTokenResponse:
    display_name = (
        f"{current_user.first_name or ''} {current_user.last_name or ''}".strip()
        or current_user.email
    )
    server_identity = f"{current_user.role}-{current_user.id}"

    if payload.mode == "practice":
        if not payload.practice_session_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="practice_session_id is required for practice rooms",
            )
        res = await db.execute(
            select(PracticeSession).where(PracticeSession.id == payload.practice_session_id)
        )
        practice_session = res.scalars().first()
        if practice_session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Practice session not found",
            )
        if practice_session.candidate_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to practice session denied",
            )
        full_room_name = f"practice-{practice_session.id}"
        token = create_livekit_token(
            identity=server_identity,
            display_name=display_name,
            room_name=full_room_name,
            ttl_minutes=settings.LIVEKIT_TOKEN_TTL_MINUTES,
            allow_room_create=True,
            metadata={
                "mode": "practice",
                "session_id": practice_session.id,
                "user_id": current_user.id,
            },
        )
        return LiveKitTokenResponse(token=token, url=build_livekit_url())

    if payload.mode != "interview":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="mode must be 'interview' or 'practice'",
        )

    if not payload.interview_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="interview_id is required for interview rooms",
        )

    # Validate session ownership (existing frontend sends session_id in room_name)
    sess_res = await db.execute(
        select(InterviewSession, Interview)
        .join(Interview, Interview.id == InterviewSession.interview_id)
        .where(
            InterviewSession.id == payload.room_name,
            InterviewSession.interview_id == payload.interview_id,
        )
    )
    row = sess_res.first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found",
        )

    interview_session, interview = row
    is_owner_candidate = interview_session.candidate_id == current_user.id
    is_owner_recruiter = (
        current_user.role == "recruiter" and interview.recruiter_id == current_user.id
    )
    if not (is_owner_candidate or is_owner_recruiter):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access to interview session denied",
        )

    full_room_name = f"{interview_session.id}-{interview.id}"
    token = create_livekit_token(
        identity=server_identity,
        display_name=display_name,
        room_name=full_room_name,
        ttl_minutes=settings.LIVEKIT_TOKEN_TTL_MINUTES,
        allow_room_create=is_owner_candidate or is_owner_recruiter,
        metadata={
            "mode": "interview",
            "session_id": interview_session.id,
            "interview_id": interview.id,
            "user_id": current_user.id,
        },
    )
    return LiveKitTokenResponse(token=token, url=build_livekit_url())
