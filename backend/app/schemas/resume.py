from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class ResumeAnalysisResponse(BaseModel):
    candidate_name: str
    skills: List[str]
    personalized_question: Optional[str]
    insight: str
    uploaded_at: str
    # Additive versioning metadata (backward compatible)
    resume_version_id: Optional[str] = None
    version_number: Optional[int] = None
    is_active: Optional[bool] = None
    processing_status: Optional[str] = None


class ResumeUploadResponse(BaseModel):
    resume: ResumeAnalysisResponse


class ResumeVersionRead(BaseModel):
    """Public metadata for a candidate's resume version (never exposes server disk root)."""

    id: str
    version_number: int
    is_active: bool
    original_filename: str
    storage_provider: str
    mime_type: str
    file_size_bytes: int
    skills: List[str]
    personalized_question: Optional[str] = None
    processing_status: str
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResumeVersionListResponse(BaseModel):
    versions: List[ResumeVersionRead]
