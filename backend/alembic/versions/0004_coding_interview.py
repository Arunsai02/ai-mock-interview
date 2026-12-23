"""Coding Interview Mode tables (ROADMAP Phase 1)

Adds coding_sessions, coding_questions, coding_attempts.

Existing local SQLite DB: the app create_all()s on startup, which adds
missing tables without touching existing data, so no action is needed.
PostgreSQL: `alembic upgrade head` (Render runs it on deploy).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "coding_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role", sa.String(160), nullable=False),
        sa.Column("skills_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("language", sa.String(20), nullable=False, server_default="java"),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="easy"),
        sa.Column("status", sa.String(20), nullable=False, server_default="in_progress"),
        sa.Column("hints_revealed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("best_passed", sa.Integer(), nullable=True),
        sa.Column("best_total", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_coding_sessions_id", "coding_sessions", ["id"])
    op.create_index("ix_coding_sessions_user_id", "coding_sessions", ["user_id"])

    op.create_table(
        "coding_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id", sa.Integer(),
            sa.ForeignKey("coding_sessions.id"), nullable=False, unique=True,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("topic", sa.String(120), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("examples_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("constraints_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("starter_code_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("test_cases_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("hints_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("expected_time_complexity", sa.String(120), nullable=False, server_default=""),
        sa.Column("expected_space_complexity", sa.String(120), nullable=False, server_default=""),
        sa.Column("source", sa.String(20), nullable=False, server_default="mock"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_coding_questions_id", "coding_questions", ["id"])
    op.create_index("ix_coding_questions_session_id", "coding_questions", ["session_id"], unique=True)

    op.create_table(
        "coding_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id", sa.Integer(),
            sa.ForeignKey("coding_sessions.id"), nullable=False,
        ),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("language", sa.String(20), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("custom_input", sa.Text(), nullable=True),
        sa.Column("results_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("passed_count", sa.Integer(), nullable=True),
        sa.Column("total_count", sa.Integer(), nullable=True),
        sa.Column("feedback_json", sa.Text(), nullable=True),
        sa.Column("hints_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_coding_attempts_id", "coding_attempts", ["id"])
    op.create_index("ix_coding_attempts_session_id", "coding_attempts", ["session_id"])


def downgrade() -> None:
    op.drop_table("coding_attempts")
    op.drop_table("coding_questions")
    op.drop_table("coding_sessions")
