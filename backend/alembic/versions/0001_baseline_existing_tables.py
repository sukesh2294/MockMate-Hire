"""Baseline migration matching the 10 existing ORM tables.

Does not drop or recreate existing tables. For an existing SQLite/PostgreSQL
database that already has these tables, run:
    alembic stamp 0001_baseline
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_tables() -> set[str]:
    bind = op.get_bind()
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    existing = _existing_tables()

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("clerk_id", sa.String(), nullable=False),
            sa.Column("email", sa.String(), nullable=False),
            sa.Column("first_name", sa.String(), nullable=True),
            sa.Column("last_name", sa.String(), nullable=True),
            sa.Column("role", sa.String(), nullable=False, server_default="candidate"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("clerk_id"),
            sa.UniqueConstraint("email"),
        )

    if "interviews" not in existing:
        op.create_table(
            "interviews",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("title", sa.String(), nullable=False),
            sa.Column("role", sa.String(), nullable=False),
            sa.Column("experience_level", sa.String(), nullable=False),
            sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("status", sa.String(), nullable=False, server_default="active"),
            sa.Column("recruiter_id", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["recruiter_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "questions" not in existing:
        op.create_table(
            "questions",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("interview_id", sa.String(), nullable=False),
            sa.Column("text", sa.String(), nullable=False),
            sa.Column("type", sa.String(), nullable=False),
            sa.Column("difficulty", sa.String(), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "interview_sessions" not in existing:
        op.create_table(
            "interview_sessions",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("interview_id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(), nullable=False, server_default="pending"),
            sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"]),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "answers" not in existing:
        op.create_table(
            "answers",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("question_id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("text", sa.String(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["interview_sessions.id"]),
            sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "reports" not in existing:
        op.create_table(
            "reports",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("overall_score", sa.Integer(), nullable=False),
            sa.Column("recommendation", sa.String(), nullable=False),
            sa.Column("strengths", sa.JSON(), nullable=False),
            sa.Column("weaknesses", sa.JSON(), nullable=False),
            sa.Column("suggestions", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["interview_sessions.id"]),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_id"),
        )

    if "resume_data" not in existing:
        op.create_table(
            "resume_data",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("file_name", sa.String(), nullable=False),
            sa.Column("text", sa.String(), nullable=False),
            sa.Column("skills", sa.JSON(), nullable=False),
            sa.Column("personalized_question", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id"),
        )

    if "recordings" not in existing:
        op.create_table(
            "recordings",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("storage_path", sa.String(), nullable=False),
            sa.Column("metadata", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["interview_sessions.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "practice_sessions" not in existing:
        op.create_table(
            "practice_sessions",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("candidate_id", sa.String(), nullable=False),
            sa.Column("topic", sa.String(), nullable=False),
            sa.Column("difficulty", sa.String(), nullable=False, server_default="Intermediate"),
            sa.Column("use_resume_context", sa.Boolean(), nullable=True),
            sa.Column("total_questions", sa.Integer(), nullable=True),
            sa.Column("overall_score", sa.Float(), nullable=True),
            sa.Column("status", sa.String(), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["candidate_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if "practice_logs" not in existing:
        op.create_table(
            "practice_logs",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("session_id", sa.String(), nullable=False),
            sa.Column("question_text", sa.String(), nullable=False),
            sa.Column("candidate_answer", sa.String(), nullable=True),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("technical_accuracy", sa.Float(), nullable=True),
            sa.Column("clarity_structure", sa.String(), nullable=True),
            sa.Column("keyword_match", sa.Float(), nullable=True),
            sa.Column("suggested_answer", sa.String(), nullable=True),
            sa.Column("feedback_json", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["practice_sessions.id"]),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade() -> None:
    # Intentional no-op on baseline to protect existing data from accidental table drops.
    pass
