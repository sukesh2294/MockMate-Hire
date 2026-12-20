import os
import sqlite3
import subprocess
import uuid
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import UploadFile
from httpx import AsyncClient
from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import Headers

from app.core.config import settings
from app.models.resume import ResumeData, ResumeVersion
from app.services.resume_service import (
    analyze_resume,
    create_resume_version,
    get_active_resume_skills_and_text,
    get_active_resume_version,
    set_active_resume_version,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_EXE = str(BACKEND_DIR / ".venv" / "Scripts" / "alembic.exe")


def _alembic_env(db_path: Path) -> dict:
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    env["CLERK_JWK_URL"] = "https://example.clerk.test/.well-known/jwks.json"
    env["CLERK_ISSUER"] = "https://example.clerk.test"
    env["LIVEKIT_API_KEY"] = "test-lk-key"
    env["LIVEKIT_API_SECRET"] = "test-lk-secret-1234567890123456"
    env["LIVEKIT_URL"] = "wss://example.livekit.test"
    return env


def _run_alembic(db_path: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [ALEMBIC_EXE, *args],
        cwd=str(BACKEND_DIR),
        env=_alembic_env(db_path),
        capture_output=True,
        text=True,
    )


def _valid_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_fresh_database_migration_upgrade_downgrade_reupgrade(tmp_path: Path):
    db_path = tmp_path / "fresh_mig.db"

    # 1. Fresh upgrade to head
    up = _run_alembic(db_path, "upgrade", "head")
    assert up.returncode == 0, up.stderr

    conn = sqlite3.connect(db_path)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "resume_data" in tables
    assert "resume_versions" in tables
    ver = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    assert ver == "0002_resume_versioning"

    # Check indexes exist
    idx_names = {r[1] for r in conn.execute("PRAGMA index_list('resume_versions')").fetchall()}
    assert "ix_resume_versions_candidate_id" in idx_names
    assert "ix_resume_versions_candidate_uploaded" in idx_names
    assert "uq_resume_versions_active_candidate" in idx_names
    conn.close()

    # 8. Downgrade to 0001_baseline drops resume_versions only
    down = _run_alembic(db_path, "downgrade", "0001_baseline")
    assert down.returncode == 0, down.stderr

    conn = sqlite3.connect(db_path)
    tables_after_down = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "resume_data" in tables_after_down
    assert "resume_versions" not in tables_after_down
    conn.close()

    # 9. Re-upgrade to head restores resume_versions cleanly
    reup = _run_alembic(db_path, "upgrade", "head")
    assert reup.returncode == 0, reup.stderr

    conn = sqlite3.connect(db_path)
    tables_after_reup = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert "resume_versions" in tables_after_reup
    conn.close()


def test_existing_baseline_backfill_fk_and_unique_constraints(tmp_path: Path):
    db_path = tmp_path / "baseline_backfill.db"

    # Start at 0001_baseline and seed a candidate + legacy resume_data row
    assert _run_alembic(db_path, "upgrade", "0001_baseline").returncode == 0

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        "INSERT INTO users (id, clerk_id, email, role) VALUES (?, ?, ?, ?)",
        ("u-1", "clerk-u1", "u1@example.com", "candidate"),
    )
    conn.execute(
        "INSERT INTO resume_data (id, candidate_id, file_name, text, skills, personalized_question) VALUES (?, ?, ?, ?, ?, ?)",
        ("rd-1", "u-1", "legacy.pdf", "Python FastAPI SQL", '["Python", "Sql"]', "Tell me about Python."),
    )
    conn.commit()
    conn.close()

    # Upgrade to 0002 -> preserves resume_data & backfills resume_versions v1 active
    up = _run_alembic(db_path, "upgrade", "head")
    assert up.returncode == 0, up.stderr

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")

    rd_row = conn.execute("SELECT id, file_name FROM resume_data WHERE candidate_id='u-1'").fetchone()
    assert rd_row == ("rd-1", "legacy.pdf")

    rv_rows = conn.execute(
        "SELECT candidate_id, version_number, is_active, storage_filename, extracted_text FROM resume_versions"
    ).fetchall()
    assert rv_rows == [("u-1", 1, 1, "legacy.pdf", "Python FastAPI SQL")]

    # 6. Foreign-key enforcement rejects unknown candidate_id
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO resume_versions
               (id, candidate_id, version_number, is_active, original_filename, storage_filename, storage_path, skills)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), "missing-user", 1, 1, "a.pdf", "a.pdf", "resumes/a.pdf", "[]"),
        )

    # 7a. Unique constraint rejects duplicate (candidate_id, version_number)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO resume_versions
               (id, candidate_id, version_number, is_active, original_filename, storage_filename, storage_path, skills)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), "u-1", 1, 0, "dup.pdf", "dup.pdf", "resumes/dup.pdf", "[]"),
        )

    # 7b. Partial unique index rejects second active version for same candidate
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO resume_versions
               (id, candidate_id, version_number, is_active, original_filename, storage_filename, storage_path, skills)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), "u-1", 2, 1, "dup_active.pdf", "dup_active.pdf", "resumes/dup_active.pdf", "[]"),
        )

    # 7c. Check constraint rejects version_number < 1
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO resume_versions
               (id, candidate_id, version_number, is_active, original_filename, storage_filename, storage_path, skills)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), "u-1", 0, 0, "bad_v.pdf", "bad_v.pdf", "resumes/bad_v.pdf", "[]"),
        )

    # Inactive v2 insert succeeds cleanly
    conn.execute(
        """INSERT INTO resume_versions
           (id, candidate_id, version_number, is_active, original_filename, storage_filename, storage_path, skills)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        ("rv-2", "u-1", 2, 0, "v2.pdf", "v2.pdf", "resumes/v2.pdf", "[]"),
    )
    conn.commit()
    conn.close()

    # Downgrade -> resume_data still preserved; re-upgrade -> re-backfills v1 cleanly
    assert _run_alembic(db_path, "downgrade", "0001_baseline").returncode == 0
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM resume_data").fetchone()[0] == 1
    conn.close()

    assert _run_alembic(db_path, "upgrade", "head").returncode == 0
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM resume_versions").fetchone()[0] == 1
    conn.close()


@pytest.mark.asyncio
async def test_multiple_versions_active_selection_and_legacy_sync(db_session: AsyncSession, seeded_users):
    cand = seeded_users["cand_a"]
    v1 = await create_resume_version(
        db_session,
        cand.id,
        {
            "file_name": "v1.pdf",
            "original_filename": "resume_v1.pdf",
            "storage_filename": "v1.pdf",
            "storage_path": "resumes/v1.pdf",
            "storage_provider": "local",
            "mime_type": "application/pdf",
            "file_size_bytes": 100,
            "text": "Python SQL",
            "skills": ["Python", "Sql"],
            "personalized_question": "Q1",
        },
    )
    v2 = await create_resume_version(
        db_session,
        cand.id,
        {
            "file_name": "v2.pdf",
            "original_filename": "resume_v2.pdf",
            "storage_filename": "v2.pdf",
            "storage_path": "resumes/v2.pdf",
            "storage_provider": "local",
            "mime_type": "application/pdf",
            "file_size_bytes": 200,
            "text": "React Typescript",
            "skills": ["React", "Typescript"],
            "personalized_question": "Q2",
        },
    )

    assert v1.version_number == 1
    assert v2.version_number == 2
    active = await get_active_resume_version(db_session, cand.id)
    assert active is not None and active.id == v2.id

    # Legacy projection stays synced with active version
    legacy = (await db_session.execute(select(ResumeData).where(ResumeData.candidate_id == cand.id))).scalars().first()
    assert legacy.file_name == "v2.pdf"
    assert legacy.skills == ["React", "Typescript"]

    # Switching back to v1 deactivates v2 and syncs legacy projection
    switched = await set_active_resume_version(db_session, cand.id, v1.id)
    assert switched is not None and switched.is_active is True
    await db_session.refresh(v2)
    assert v2.is_active is False

    skills, text = await get_active_resume_skills_and_text(db_session, cand.id)
    assert skills == ["Python", "Sql"]
    assert text == "Python SQL"

    # Cross-candidate activation attempt is blocked
    assert await set_active_resume_version(db_session, seeded_users["cand_b"].id, v2.id) is None

    # DB constraint still prevents second active row
    dup_active = ResumeVersion(
        candidate_id=cand.id,
        version_number=3,
        is_active=True,
        original_filename="dup.pdf",
        storage_filename="dup.pdf",
        storage_path="resumes/dup.pdf",
        skills=[],
    )
    db_session.add(dup_active)
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_legacy_resume_data_fallback_without_version_row(db_session: AsyncSession, seeded_users):
    cand = seeded_users["cand_b"]
    db_session.add(
        ResumeData(
            candidate_id=cand.id,
            file_name="old.pdf",
            text="Docker Kubernetes",
            skills=["Docker"],
            personalized_question="Explain Docker.",
        )
    )
    await db_session.commit()

    skills, text = await get_active_resume_skills_and_text(db_session, cand.id)
    assert skills == ["Docker"]
    assert text == "Docker Kubernetes"


@pytest.mark.asyncio
async def test_candidate_resume_version_api_ownership_and_regression(
    api_client: AsyncClient, seeded_users, set_auth_user, tmp_path: Path, monkeypatch
):
    monkeypatch.setattr(settings, "RESUME_STORAGE_DIR", str(tmp_path))
    pdf_bytes = _valid_pdf_bytes()

    set_auth_user(seeded_users["cand_a"])
    r1 = await api_client.post(
        "/api/candidates/me/resume",
        files={"file": ("first.pdf", pdf_bytes, "application/pdf")},
    )
    assert r1.status_code == 200
    v1_id = r1.json()["resume"]["resume_version_id"]
    assert r1.json()["resume"]["version_number"] == 1
    assert r1.json()["resume"]["is_active"] is True

    r2 = await api_client.post(
        "/api/candidates/me/resume",
        files={"file": ("second.pdf", pdf_bytes, "application/pdf")},
    )
    assert r2.status_code == 200
    v2_id = r2.json()["resume"]["resume_version_id"]
    assert r2.json()["resume"]["version_number"] == 2
    assert r2.json()["resume"]["is_active"] is True

    # Candidate A sees both versions (newest first)
    listing = await api_client.get("/api/candidates/me/resumes")
    assert listing.status_code == 200
    versions = listing.json()["versions"]
    assert [v["version_number"] for v in versions] == [2, 1]
    assert [v["is_active"] for v in versions] == [True, False]
    assert "storage_path" not in versions[0]  # no internal path leak

    # Candidate A switches active version back to v1
    act = await api_client.put(f"/api/candidates/me/resumes/{v1_id}/activate")
    assert act.status_code == 200
    assert act.json()["id"] == v1_id
    assert act.json()["is_active"] is True

    # Candidate B cannot read or activate Candidate A's resume versions
    set_auth_user(seeded_users["cand_b"])
    assert (await api_client.get("/api/candidates/me/resumes")).json()["versions"] == []
    assert (await api_client.get(f"/api/candidates/me/resumes/{v1_id}")).status_code == 404
    assert (await api_client.put(f"/api/candidates/me/resumes/{v2_id}/activate")).status_code == 404

    # Regression: analyze_resume still produces expected metadata dict
    upload = UploadFile(
        file=BytesIO(pdf_bytes),
        filename="../safe.pdf",
        headers=Headers({"content-type": "application/pdf"}),
    )
    analysis = await analyze_resume("Test", upload)
    assert analysis["storage_provider"] == "local"
    assert analysis["file_size_bytes"] == len(pdf_bytes)
    assert analysis["mime_type"] == "application/pdf"
    assert analysis["processing_status"] == "completed"
    assert len(analysis["sha256"]) == 64
