"""Add additive resume_versions table and backfill existing resume_data rows.

Revision ID: 0002_resume_versioning
Revises: 0001_baseline
Create Date: 2026-12-20

Design notes:
- Keeps existing `resume_data` table untouched (zero destructive table recreation,
  preserves UNIQUE(candidate_id) legacy projection and existing rows).
- Adds `resume_versions` with per-candidate sequential version numbers, storage
  metadata ready for private object storage (no binary PDF blobs in DB), and a
  partial unique index enforcing at most one active version per candidate on
  both SQLite and PostgreSQL.
- Backfills existing `resume_data` rows as version_number=1, is_active=true.
"""
from datetime import datetime, timezone
import json
from typing import Sequence, Union
import uuid

from alembic import context, op
import sqlalchemy as sa

revision: str = "0002_resume_versioning"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(name: str) -> bool:
    if context.is_offline_mode():
        return False
    return name in sa.inspect(op.get_bind()).get_table_names()


def _backfill_from_resume_data() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    if not _table_exists("resume_data"):
        return

    resume_data = sa.table(
        "resume_data",
        sa.column("id", sa.String()),
        sa.column("candidate_id", sa.String()),
        sa.column("file_name", sa.String()),
        sa.column("text", sa.String()),
        sa.column("skills", sa.JSON()),
        sa.column("personalized_question", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    resume_versions = sa.table(
        "resume_versions",
        sa.column("id", sa.String()),
        sa.column("candidate_id", sa.String()),
        sa.column("version_number", sa.Integer()),
        sa.column("is_active", sa.Boolean()),
        sa.column("original_filename", sa.String()),
        sa.column("storage_filename", sa.String()),
        sa.column("storage_path", sa.String()),
        sa.column("storage_provider", sa.String()),
        sa.column("mime_type", sa.String()),
        sa.column("file_size_bytes", sa.Integer()),
        sa.column("sha256", sa.String()),
        sa.column("extracted_text", sa.String()),
        sa.column("skills", sa.JSON()),
        sa.column("personalized_question", sa.String()),
        sa.column("processing_status", sa.String()),
        sa.column("uploaded_at", sa.DateTime(timezone=True)),
    )

    existing_candidates = {
        row[0] for row in bind.execute(sa.select(resume_versions.c.candidate_id)).fetchall()
    }
    rows = bind.execute(sa.select(resume_data)).mappings().all()

    now_utc = datetime.now(timezone.utc)
    to_insert = []
    for row in rows:
        candidate_id = row["candidate_id"]
        if candidate_id in existing_candidates:
            continue

        file_name = row["file_name"] or "resume.pdf"
        raw_skills = row["skills"]
        if isinstance(raw_skills, str):
            try:
                skills = json.loads(raw_skills)
            except ValueError:
                skills = []
        elif isinstance(raw_skills, list):
            skills = raw_skills
        else:
            skills = []

        to_insert.append(
            {
                "id": str(uuid.uuid4()),
                "candidate_id": candidate_id,
                "version_number": 1,
                "is_active": True,
                "original_filename": file_name,
                "storage_filename": file_name,
                "storage_path": f"resumes/{file_name}",
                "storage_provider": "local",
                "mime_type": "application/pdf",
                "file_size_bytes": 0,
                "sha256": None,
                "extracted_text": row["text"] or "",
                "skills": skills,
                "personalized_question": row["personalized_question"],
                "processing_status": "completed",
                "uploaded_at": row["created_at"] or now_utc,
            }
        )

    if to_insert:
        op.bulk_insert(resume_versions, to_insert)


def upgrade() -> None:
    if not _table_exists("resume_versions"):
        op.create_table(
            "resume_versions",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("version_number", sa.Integer(), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("original_filename", sa.String(), nullable=False),
            sa.Column("storage_filename", sa.String(), nullable=False),
            sa.Column("storage_path", sa.String(), nullable=False),
            sa.Column("storage_provider", sa.String(), nullable=False, server_default="local"),
            sa.Column("mime_type", sa.String(), nullable=False, server_default="application/pdf"),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("sha256", sa.String(), nullable=True),
            sa.Column("extracted_text", sa.String(), nullable=False, server_default=""),
            sa.Column("skills", sa.JSON(), nullable=False),
            sa.Column("personalized_question", sa.String(), nullable=True),
            sa.Column("processing_status", sa.String(), nullable=False, server_default="completed"),
            sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "version_number", name="uq_resume_versions_candidate_version"),
            sa.CheckConstraint("version_number >= 1", name="ck_resume_versions_version_positive"),
            sa.CheckConstraint("file_size_bytes >= 0", name="ck_resume_versions_size_nonnegative"),
        )
        op.create_index("ix_resume_versions_candidate_id", "resume_versions", ["candidate_id"], unique=False)
        op.create_index(
            "ix_resume_versions_candidate_uploaded",
            "resume_versions",
            ["candidate_id", "uploaded_at"],
            unique=False,
        )
        op.create_index(
            "uq_resume_versions_active_candidate",
            "resume_versions",
            ["candidate_id"],
            unique=True,
            postgresql_where=sa.text("is_active IS TRUE"),
            sqlite_where=sa.text("is_active = 1"),
        )

    _backfill_from_resume_data()


def downgrade() -> None:
    if context.is_offline_mode() or _table_exists("resume_versions"):
        op.drop_index("uq_resume_versions_active_candidate", table_name="resume_versions")
        op.drop_index("ix_resume_versions_candidate_uploaded", table_name="resume_versions")
        op.drop_index("ix_resume_versions_candidate_id", table_name="resume_versions")
        op.drop_table("resume_versions")
