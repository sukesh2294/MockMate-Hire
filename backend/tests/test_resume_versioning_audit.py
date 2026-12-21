import asyncio
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from pypdf import PdfWriter
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.interview import Interview
from app.models.resume import ResumeData, ResumeVersion
from app.models.user import User
from app.services.practice_service import generate_practice_questions
from app.services.resume_service import (
    create_resume_version,
    get_active_resume_skills_and_text,
    set_active_resume_version,
)


def _valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _analysis(tag: str, skills: list[str], text: str) -> dict:
    return {
        "file_name": f"{tag}.pdf",
        "original_filename": f"orig_{tag}.pdf",
        "storage_filename": f"{tag}.pdf",
        "storage_path": f"resumes/{tag}.pdf",
        "storage_provider": "local",
        "mime_type": "application/pdf",
        "file_size_bytes": 128,
        "text": text,
        "skills": skills,
        "personalized_question": f"Ask about {tag}",
    }


@pytest.mark.asyncio
async def test_create_resume_version_rollback_keeps_projection_consistent(db_session: AsyncSession, seeded_users):
    cand_id = seeded_users["cand_a"].id
    v1 = await create_resume_version(db_session, cand_id, _analysis("v1", ["Python"], "Python backend"))
    v1_id = v1.id

    with patch(
        "app.services.resume_service._sync_legacy_resume_projection",
        new=AsyncMock(side_effect=RuntimeError("simulated sync failure")),
    ):
        with pytest.raises(RuntimeError, match="simulated sync failure"):
            await create_resume_version(db_session, cand_id, _analysis("v2", ["React"], "React frontend"))

    # Transaction rolled back: still only v1, still active, legacy projection untouched
    count = await db_session.scalar(
        select(func.count(ResumeVersion.id)).where(ResumeVersion.candidate_id == cand_id)
    )
    assert count == 1
    v1_reloaded = (await db_session.execute(select(ResumeVersion).where(ResumeVersion.id == v1_id))).scalars().first()
    assert v1_reloaded is not None and v1_reloaded.is_active is True

    rd = (await db_session.execute(select(ResumeData).where(ResumeData.candidate_id == cand_id))).scalars().first()
    assert rd is not None and rd.file_name == "v1.pdf"
    assert rd.skills == ["Python"]


@pytest.mark.asyncio
async def test_set_active_resume_version_rollback_keeps_state_consistent(db_session: AsyncSession, seeded_users):
    cand_id = seeded_users["cand_a"].id
    v1 = await create_resume_version(db_session, cand_id, _analysis("v1", ["Python"], "Python backend"))
    v2 = await create_resume_version(db_session, cand_id, _analysis("v2", ["Docker"], "Docker infra"))
    v1_id, v2_id = v1.id, v2.id

    with patch(
        "app.services.resume_service._sync_legacy_resume_projection",
        new=AsyncMock(side_effect=RuntimeError("simulated activation failure")),
    ):
        with pytest.raises(RuntimeError, match="simulated activation failure"):
            await set_active_resume_version(db_session, cand_id, v1_id)

    v1_reloaded = (await db_session.execute(select(ResumeVersion).where(ResumeVersion.id == v1_id))).scalars().first()
    v2_reloaded = (await db_session.execute(select(ResumeVersion).where(ResumeVersion.id == v2_id))).scalars().first()
    assert v1_reloaded is not None and v1_reloaded.is_active is False
    assert v2_reloaded is not None and v2_reloaded.is_active is True

    rd = (await db_session.execute(select(ResumeData).where(ResumeData.candidate_id == cand_id))).scalars().first()
    assert rd is not None and rd.file_name == "v2.pdf"
    assert rd.skills == ["Docker"]


@pytest.mark.asyncio
async def test_create_resume_version_bounded_retry_exhaustion_returns_409(db_session: AsyncSession, seeded_users):
    cand = seeded_users["cand_a"]
    mock_sync = AsyncMock(side_effect=IntegrityError("stmt", {}, Exception("unique violation")))

    with patch("app.services.resume_service._sync_legacy_resume_projection", new=mock_sync):
        with pytest.raises(HTTPException) as exc_info:
            await create_resume_version(db_session, cand.id, _analysis("race", ["Python"], "text"), max_retries=3)

    assert exc_info.value.status_code == 409
    assert mock_sync.await_count == 3


@pytest.mark.asyncio
async def test_concurrent_resume_uploads_on_disposable_sqlite(tmp_path: Path):
    db_file = tmp_path / "concurrent_resumes.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as seed_db:
        seed_db.add(User(id="cand-race", clerk_id="clerk-race", email="race@example.com", role="candidate"))
        await seed_db.commit()

    async def _upload_worker(tag: str):
        async with factory() as worker_db:
            return await create_resume_version(
                worker_db,
                "cand-race",
                _analysis(tag, ["Python"], f"Resume content {tag}"),
                max_retries=5,
            )

    results = await asyncio.gather(_upload_worker("a"), _upload_worker("b"), return_exceptions=True)
    # Any conflict must be a clean HTTP 409 (never unhandled IntegrityError)
    for res in results:
        if isinstance(res, BaseException):
            assert isinstance(res, HTTPException) and res.status_code == 409

    async with factory() as check_db:
        versions = (
            await check_db.execute(
                select(ResumeVersion).where(ResumeVersion.candidate_id == "cand-race").order_by(ResumeVersion.version_number)
            )
        ).scalars().all()
        assert len(versions) >= 1
        version_numbers = [v.version_number for v in versions]
        assert len(version_numbers) == len(set(version_numbers))
        active_versions = [v for v in versions if v.is_active]
        assert len(active_versions) == 1

        rd = (
            await check_db.execute(select(ResumeData).where(ResumeData.candidate_id == "cand-race"))
        ).scalars().first()
        assert rd is not None and rd.file_name == active_versions[0].storage_filename

    await engine.dispose()


@pytest.mark.asyncio
async def test_interview_and_practice_read_switched_active_resume(
    api_client: AsyncClient, db_session: AsyncSession, seeded_users, set_auth_user
):
    from unittest.mock import AsyncMock, MagicMock, patch

    from app.services import practice_service
    from app.services.practice_service import _GeneratedQuestionsSchema

    cand = seeded_users["cand_a"]
    rec = seeded_users["rec_a"]
    interview = Interview(
        id="int-resume-check",
        title="Backend Role",
        role="Backend",
        experience_level="mid",
        duration_minutes=30,
        status="active",
        recruiter_id=rec.id,
    )
    db_session.add(interview)
    await db_session.commit()

    v1 = await create_resume_version(db_session, cand.id, _analysis("v1", ["Kubernetes"], "Built Kubernetes clusters"))
    await create_resume_version(db_session, cand.id, _analysis("v2", ["Rust"], "Built Rust engines"))

    captured_prompts: list[str] = []

    async def _fake_generate(messages, schema_cls, **_kwargs):
        prompt_text = "\n".join(str(m.content) for m in messages)
        captured_prompts.append(prompt_text)
        skill = "Rust" if "Rust" in prompt_text else "Kubernetes"
        res = MagicMock()
        res.data = _GeneratedQuestionsSchema(
            questions=[f"Tell me about {skill}.", "Q2", "Q3"]
        )
        return res

    fake_client = MagicMock()
    fake_client.generate_structured = AsyncMock(side_effect=_fake_generate)

    with patch.object(practice_service, "_get_practice_ai_client", return_value=fake_client):
        # Active is v2 -> practice prompt & generated question receive Rust
        qs_v2 = await generate_practice_questions(db_session, cand.id, topic="Python Backend", use_resume_context=True, total_questions=3)
        assert "Rust" in captured_prompts[-1]
        assert "Rust" in qs_v2[0].question_text

        # Switch back to v1 -> both practice and interview analysis see Kubernetes
        await set_active_resume_version(db_session, cand.id, v1.id)
        skills, _ = await get_active_resume_skills_and_text(db_session, cand.id)
        assert skills == ["Kubernetes"]

        qs_v1 = await generate_practice_questions(db_session, cand.id, topic="Python Backend", use_resume_context=True, total_questions=3)
        assert "Kubernetes" in captured_prompts[-1]
        assert "Kubernetes" in qs_v1[0].question_text

    set_auth_user(cand)
    analysis_res = await api_client.post(
        f"/api/interviews/{interview.id}/analysis",
        json={"answer_text": "I confidently led a project to deliver reliable systems."},
    )
    assert analysis_res.status_code == 200
    assert isinstance(analysis_res.json(), list) and len(analysis_res.json()) > 0


@pytest.mark.asyncio
async def test_resume_routes_full_auth_matrix(
    api_client: AsyncClient, seeded_users, set_auth_user
):
    pdf = _valid_pdf_bytes()

    # Unauthenticated -> 401 across all 4 routes
    set_auth_user(None)
    assert (await api_client.post("/api/candidates/me/resume", files={"file": ("a.pdf", pdf, "application/pdf")})).status_code == 401
    assert (await api_client.get("/api/candidates/me/resumes")).status_code == 401
    assert (await api_client.get("/api/candidates/me/resumes/nonexistent")).status_code == 401
    assert (await api_client.put("/api/candidates/me/resumes/nonexistent/activate")).status_code == 401

    # Recruiter -> 403 across all 4 candidate-only routes
    set_auth_user(seeded_users["rec_a"])
    assert (await api_client.post("/api/candidates/me/resume", files={"file": ("a.pdf", pdf, "application/pdf")})).status_code == 403
    assert (await api_client.get("/api/candidates/me/resumes")).status_code == 403
    assert (await api_client.get("/api/candidates/me/resumes/nonexistent")).status_code == 403
    assert (await api_client.put("/api/candidates/me/resumes/nonexistent/activate")).status_code == 403

    # Candidate missing version ID -> 404, invalid upload -> 400
    set_auth_user(seeded_users["cand_a"])
    assert (await api_client.get("/api/candidates/me/resumes/missing-id")).status_code == 404
    assert (await api_client.put("/api/candidates/me/resumes/missing-id/activate")).status_code == 404
    assert (await api_client.post("/api/candidates/me/resume", files={"file": ("bad.txt", b"hello", "text/plain")})).status_code == 400
