"""Additional Features (ROADMAP Phase 10)

users.is_admin/preferred_language, interview_sessions.language,
bookmarks, daily_challenge_completions, reminders.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-23
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("preferred_language", sa.String(40), nullable=False, server_default="English"))
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.add_column(sa.Column("language", sa.String(40), nullable=False, server_default="English"))

    op.create_table(
        "bookmarks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("bank_question_id", sa.Integer(), sa.ForeignKey("bank_questions.id"), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("topic", sa.String(120), nullable=False, server_default=""),
        sa.Column("category", sa.String(30), nullable=False, server_default="Technical"),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_bookmarks_id", "bookmarks", ["id"])
    op.create_index("ix_bookmarks_user_id", "bookmarks", ["user_id"])
    op.create_index("ix_bookmarks_bank_question_id", "bookmarks", ["bank_question_id"])

    op.create_table(
        "daily_challenge_completions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("challenge_date", sa.String(10), nullable=False),
        sa.Column("challenge_key", sa.String(120), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_daily_challenge_completions_id", "daily_challenge_completions", ["id"])
    op.create_index("ix_daily_challenge_completions_user_id", "daily_challenge_completions", ["user_id"])
    op.create_index("ix_daily_challenge_completions_challenge_date", "daily_challenge_completions", ["challenge_date"])

    op.create_table(
        "reminders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("remind_at", sa.DateTime(), nullable=False),
        sa.Column("channel", sa.String(20), nullable=False, server_default="in_app"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_reminders_id", "reminders", ["id"])
    op.create_index("ix_reminders_user_id", "reminders", ["user_id"])

def downgrade() -> None:
    op.drop_table("reminders")
    op.drop_table("daily_challenge_completions")
    op.drop_table("bookmarks")
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.drop_column("language")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("preferred_language")
        batch_op.drop_column("is_admin")
