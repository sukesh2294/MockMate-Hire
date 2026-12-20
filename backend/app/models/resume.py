import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class ResumeData(Base):
    """Legacy active-resume projection (preserved for backward compatibility)."""

    __tablename__ = "resume_data"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id = Column(String, ForeignKey("users.id"), nullable=False, unique=True)
    file_name = Column(String, nullable=False)
    text = Column(String, nullable=False)
    skills = Column(JSON, nullable=False, default=list)
    personalized_question = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    candidate = relationship("User", back_populates="resume")


class ResumeVersion(Base):
    """Immutable versioned resume metadata & extracted text (no binary PDF blobs)."""

    __tablename__ = "resume_versions"
    __table_args__ = (
        UniqueConstraint("candidate_id", "version_number", name="uq_resume_versions_candidate_version"),
        CheckConstraint("version_number >= 1", name="ck_resume_versions_version_positive"),
        CheckConstraint("file_size_bytes >= 0", name="ck_resume_versions_size_nonnegative"),
        Index("ix_resume_versions_candidate_id", "candidate_id"),
        Index("ix_resume_versions_candidate_uploaded", "candidate_id", "uploaded_at"),
        Index(
            "uq_resume_versions_active_candidate",
            "candidate_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    candidate_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default=text("true"))

    # Storage metadata (relative key only — ready for future private object storage)
    original_filename = Column(String, nullable=False)
    storage_filename = Column(String, nullable=False)
    storage_path = Column(String, nullable=False)
    storage_provider = Column(String, nullable=False, default="local", server_default="local")
    mime_type = Column(String, nullable=False, default="application/pdf", server_default="application/pdf")
    file_size_bytes = Column(Integer, nullable=False, default=0, server_default="0")
    sha256 = Column(String, nullable=True)

    # Extracted text & analysis fields (no raw PDF bytes stored in DB)
    extracted_text = Column(String, nullable=False, default="", server_default="")
    skills = Column(JSON, nullable=False, default=list)
    personalized_question = Column(String, nullable=True)
    processing_status = Column(String, nullable=False, default="completed", server_default="completed")
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    candidate = relationship("User", back_populates="resume_versions")
