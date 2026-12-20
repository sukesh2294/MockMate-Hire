from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_session, require_candidate, require_recruiter
from app.schemas.candidate import CandidateBase
from app.schemas.resume import (
    ResumeAnalysisResponse,
    ResumeUploadResponse,
    ResumeVersionListResponse,
    ResumeVersionRead,
)
from app.services.candidate_service import list_candidates
from app.services.resume_service import (
    analyze_resume,
    create_resume_version,
    get_resume_version_by_id,
    list_resume_versions,
    set_active_resume_version,
)

router = APIRouter()


@router.get("/", response_model=List[CandidateBase])
async def read_candidates(
    current_user=Depends(require_recruiter),
    db: AsyncSession = Depends(get_db_session),
) -> List[CandidateBase]:
    return await list_candidates(db, recruiter_id=current_user.id)


@router.post("/me/resume", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user=Depends(require_candidate),
    db: AsyncSession = Depends(get_db_session),
) -> ResumeUploadResponse:
    candidate_name = (
        f"{current_user.first_name or ''} {current_user.last_name or ''}".strip()
        or current_user.email
    )
    analysis = await analyze_resume(candidate_name, file)
    version = await create_resume_version(db, current_user.id, analysis)
    return ResumeUploadResponse(
        resume=ResumeAnalysisResponse(
            candidate_name=analysis["candidate_name"],
            skills=analysis["skills"],
            personalized_question=analysis["personalized_question"],
            insight=analysis["insight"],
            uploaded_at=analysis["uploaded_at"],
            resume_version_id=version.id,
            version_number=version.version_number,
            is_active=version.is_active,
            processing_status=version.processing_status,
        )
    )


@router.get("/me/resumes", response_model=ResumeVersionListResponse)
async def read_my_resume_versions(
    current_user=Depends(require_candidate),
    db: AsyncSession = Depends(get_db_session),
) -> ResumeVersionListResponse:
    versions = await list_resume_versions(db, current_user.id)
    return ResumeVersionListResponse(
        versions=[ResumeVersionRead.model_validate(v) for v in versions]
    )


@router.get("/me/resumes/{version_id}", response_model=ResumeVersionRead)
async def read_my_resume_version(
    version_id: str,
    current_user=Depends(require_candidate),
    db: AsyncSession = Depends(get_db_session),
) -> ResumeVersionRead:
    version = await get_resume_version_by_id(db, current_user.id, version_id)
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume version not found")
    return ResumeVersionRead.model_validate(version)


@router.put("/me/resumes/{version_id}/activate", response_model=ResumeVersionRead)
async def activate_my_resume_version(
    version_id: str,
    current_user=Depends(require_candidate),
    db: AsyncSession = Depends(get_db_session),
) -> ResumeVersionRead:
    version = await set_active_resume_version(db, current_user.id, version_id)
    if version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume version not found")
    return ResumeVersionRead.model_validate(version)
