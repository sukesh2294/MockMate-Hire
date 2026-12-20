import asyncio
import hashlib
import os
import re
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.resume import ResumeData, ResumeVersion
from app.models.user import User

ALLOWED_PDF_MIME_TYPES = {"application/pdf", "application/x-pdf"}
PDF_MAGIC_BYTES = b"%PDF-"

SKILL_KEYWORDS = [
    "react",
    "javascript",
    "python",
    "sql",
    "docker",
    "kubernetes",
    "design",
    "communication",
    "leadership",
    "cloud",
    "node",
    "typescript",
    "team",
    "product",
]


def ensure_resume_storage() -> Path:
    root = Path(settings.RESUME_STORAGE_DIR).resolve()
    os.makedirs(root, exist_ok=True)
    return root


def validate_resume_upload(filename: str | None, content_type: str | None, content: bytes) -> str:
    """Validate extension, MIME type, size limit, and PDF signature.

    Returns the normalized lowercase extension.
    """
    if not filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume filename is required")

    # Strip any path components before checking extension
    base_name = os.path.basename(filename)
    ext = Path(base_name).suffix.lower()
    allowed_exts = {e.lower() for e in settings.ALLOWED_RESUME_EXTENSIONS}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension. Allowed: {', '.join(sorted(allowed_exts))}",
        )

    normalized_mime = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized_mime not in ALLOWED_PDF_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF MIME types (application/pdf) are allowed",
        )

    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded resume file is empty")

    if len(content) > settings.MAX_RESUME_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Resume exceeds maximum allowed size of {settings.MAX_RESUME_SIZE_BYTES} bytes",
        )

    if not content.startswith(PDF_MAGIC_BYTES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file signature",
        )

    return ext


def resolve_safe_resume_path(storage_root: Path, server_filename: str) -> Path:
    """Ensure resolved target path remains strictly inside storage_root."""
    resolved_root = storage_root.resolve()
    destination = (resolved_root / server_filename).resolve()
    if not destination.is_relative_to(resolved_root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage destination path",
        )
    return destination


def _extract_text_from_pdf_bytes(content: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to parse PDF resume",
        ) from exc


def _write_bytes(destination: Path, content: bytes) -> None:
    with open(destination, "wb") as out_file:
        out_file.write(content)


def parse_skills(text: str) -> List[str]:
    normalized = text.lower()
    found: List[str] = []
    for keyword in SKILL_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}\b", normalized) and keyword.capitalize() not in found:
            found.append(keyword.capitalize())
    return found


def build_personalized_question(skills: List[str], text: str) -> str:
    if skills:
        return f"Your resume highlights {', '.join(skills[:3])}. Can you tell me how you applied these skills in a recent project?"

    if "react" in text.lower():
        return "I noticed a strong React background in your resume. Can you explain how you structure reusable components in a large application?"

    return "Tell me about a project where you solved a difficult technical problem. What was your approach and outcome?"


async def analyze_resume(candidate_name: str, file: UploadFile) -> Dict[str, Any]:
    # Read capped at max + 1 bytes to prevent unbounded memory consumption
    max_bytes = settings.MAX_RESUME_SIZE_BYTES
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Resume exceeds maximum allowed size of {max_bytes} bytes",
        )

    ext = validate_resume_upload(file.filename, file.content_type, content)
    sanitized_original = os.path.basename(file.filename or "resume.pdf")
    normalized_mime = (file.content_type or "application/pdf").split(";", 1)[0].strip().lower()
    digest = hashlib.sha256(content).hexdigest()

    storage_root = ensure_resume_storage()
    server_file_name = f"{uuid.uuid4().hex}{ext}"
    destination = resolve_safe_resume_path(storage_root, server_file_name)

    text = await asyncio.to_thread(_extract_text_from_pdf_bytes, content)
    await asyncio.to_thread(_write_bytes, destination, content)

    skills = parse_skills(text)
    return {
        "candidate_name": candidate_name,
        "skills": skills,
        "personalized_question": build_personalized_question(skills, text),
        "insight": "Resume parsing completed successfully.",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "file_name": server_file_name,
        "original_filename": sanitized_original,
        "storage_filename": server_file_name,
        "storage_path": f"resumes/{server_file_name}",
        "storage_provider": "local",
        "mime_type": normalized_mime,
        "file_size_bytes": len(content),
        "sha256": digest,
        "processing_status": "completed",
        "text": text,
    }


async def _sync_legacy_resume_projection(
    db: AsyncSession,
    candidate_id: str,
    *,
    file_name: str,
    text: str,
    skills: List[str],
    personalized_question: Optional[str],
) -> None:
    """Keep legacy `resume_data` table synchronized with the active resume version."""
    existing = await db.execute(select(ResumeData).where(ResumeData.candidate_id == candidate_id))
    resume_data = existing.scalars().first()
    if resume_data is None:
        resume_data = ResumeData(
            candidate_id=candidate_id,
            file_name=file_name,
            text=text,
            skills=skills,
            personalized_question=personalized_question,
        )
        db.add(resume_data)
    else:
        resume_data.file_name = file_name
        resume_data.text = text
        resume_data.skills = skills
        resume_data.personalized_question = personalized_question


MAX_VERSION_WRITE_RETRIES = 3


async def _lock_candidate_row_if_postgres(db: AsyncSession, candidate_id: str) -> None:
    """Serialize per-candidate resume version writes on PostgreSQL using FOR UPDATE.

    SQLite ignores row locks (it serializes writers at file level); concurrent
    conflicts on both engines are additionally guarded by bounded retry + DB
    unique constraints.
    """
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        await db.execute(
            select(User.id).where(User.id == candidate_id).with_for_update()
        )


def _is_retryable_sqlite_lock(exc: OperationalError) -> bool:
    return "database is locked" in str(exc).lower() or "database table is locked" in str(exc).lower()


async def create_resume_version(
    db: AsyncSession,
    candidate_id: str,
    analysis: Dict[str, Any],
    *,
    max_retries: int = MAX_VERSION_WRITE_RETRIES,
) -> ResumeVersion:
    """Create a new active resume version atomically and sync legacy `resume_data`.

    Uses a per-candidate PostgreSQL row lock plus bounded retry on
    IntegrityError / SQLite write-lock contention so concurrent uploads never
    leave duplicate versions or inconsistent `resume_data` projections.
    """
    storage_filename = analysis.get("storage_filename") or analysis["file_name"]
    attempts = max(1, max_retries)

    for attempt in range(1, attempts + 1):
        try:
            await _lock_candidate_row_if_postgres(db, candidate_id)

            current_max = await db.scalar(
                select(func.max(ResumeVersion.version_number)).where(
                    ResumeVersion.candidate_id == candidate_id
                )
            )
            next_version = (current_max or 0) + 1

            # Deactivate existing active version BEFORE inserting to satisfy partial unique index
            await db.execute(
                update(ResumeVersion)
                .where(
                    ResumeVersion.candidate_id == candidate_id,
                    ResumeVersion.is_active.is_(True),
                )
                .values(is_active=False)
            )
            await db.flush()

            version = ResumeVersion(
                candidate_id=candidate_id,
                version_number=next_version,
                is_active=True,
                original_filename=analysis.get("original_filename") or storage_filename,
                storage_filename=storage_filename,
                storage_path=analysis.get("storage_path") or f"resumes/{storage_filename}",
                storage_provider=analysis.get("storage_provider") or "local",
                mime_type=analysis.get("mime_type") or "application/pdf",
                file_size_bytes=analysis.get("file_size_bytes", 0),
                sha256=analysis.get("sha256"),
                extracted_text=analysis.get("text") or "",
                skills=list(analysis.get("skills") or []),
                personalized_question=analysis.get("personalized_question"),
                processing_status=analysis.get("processing_status") or "completed",
            )
            db.add(version)
            await _sync_legacy_resume_projection(
                db,
                candidate_id,
                file_name=storage_filename,
                text=version.extracted_text,
                skills=version.skills,
                personalized_question=version.personalized_question,
            )
            await db.commit()
            await db.refresh(version)
            return version
        except IntegrityError as exc:
            await db.rollback()
            if attempt >= attempts:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Concurrent resume upload conflict; please retry.",
                ) from exc
            await asyncio.sleep(0.02 * attempt)
        except OperationalError as exc:
            await db.rollback()
            if not _is_retryable_sqlite_lock(exc) or attempt >= attempts:
                raise
            await asyncio.sleep(0.02 * attempt)
        except Exception:
            await db.rollback()
            raise

    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Concurrent resume upload conflict; please retry.",
    )


async def list_resume_versions(db: AsyncSession, candidate_id: str) -> List[ResumeVersion]:
    result = await db.execute(
        select(ResumeVersion)
        .where(ResumeVersion.candidate_id == candidate_id)
        .order_by(ResumeVersion.version_number.desc())
    )
    return list(result.scalars().all())


async def get_resume_version_by_id(
    db: AsyncSession,
    candidate_id: str,
    version_id: str,
) -> Optional[ResumeVersion]:
    """Fetch a resume version strictly owned by candidate_id."""
    result = await db.execute(
        select(ResumeVersion).where(
            ResumeVersion.id == version_id,
            ResumeVersion.candidate_id == candidate_id,
        )
    )
    return result.scalars().first()


async def get_active_resume_version(
    db: AsyncSession,
    candidate_id: str,
) -> Optional[ResumeVersion]:
    """Deterministic active resume lookup for a candidate."""
    result = await db.execute(
        select(ResumeVersion)
        .where(
            ResumeVersion.candidate_id == candidate_id,
            ResumeVersion.is_active.is_(True),
        )
        .order_by(ResumeVersion.version_number.desc())
        .limit(1)
    )
    return result.scalars().first()


async def set_active_resume_version(
    db: AsyncSession,
    candidate_id: str,
    version_id: str,
) -> Optional[ResumeVersion]:
    """Switch the active resume version owned by candidate_id and sync `resume_data` atomically."""
    try:
        await _lock_candidate_row_if_postgres(db, candidate_id)
        target = await get_resume_version_by_id(db, candidate_id, version_id)
        if target is None:
            return None

        if not target.is_active:
            await db.execute(
                update(ResumeVersion)
                .where(
                    ResumeVersion.candidate_id == candidate_id,
                    ResumeVersion.is_active.is_(True),
                )
                .values(is_active=False)
            )
            await db.flush()
            target.is_active = True

        await _sync_legacy_resume_projection(
            db,
            candidate_id,
            file_name=target.storage_filename,
            text=target.extracted_text,
            skills=list(target.skills or []),
            personalized_question=target.personalized_question,
        )
        await db.commit()
        await db.refresh(target)
        return target
    except Exception:
        await db.rollback()
        raise


async def get_active_resume_skills_and_text(
    db: AsyncSession,
    candidate_id: str,
) -> Tuple[List[str], str]:
    """Backward-compatible active resume reader: prefers ResumeVersion, falls back to ResumeData."""
    active_version = await get_active_resume_version(db, candidate_id)
    if active_version is not None:
        return list(active_version.skills or []), active_version.extracted_text or ""

    res = await db.execute(select(ResumeData).where(ResumeData.candidate_id == candidate_id))
    legacy = res.scalars().first()
    if legacy is not None:
        return list(legacy.skills or []), legacy.text or ""
    return [], ""
