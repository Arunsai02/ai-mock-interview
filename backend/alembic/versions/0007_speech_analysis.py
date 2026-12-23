"""Advanced Speech Analysis table (ROADMAP Phase 4)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-23
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "speech_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("interview_sessions.id"), nullable=True),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("questions.id"), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("metrics_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("suggestions_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source", sa.String(20), nullable=False, server_default="heuristic"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_speech_analyses_id", "speech_analyses", ["id"])
    op.create_index("ix_speech_analyses_user_id", "speech_analyses", ["user_id"])
    op.create_index("ix_speech_analyses_session_id", "speech_analyses", ["session_id"])
    op.create_index("ix_speech_analyses_question_id", "speech_analyses", ["question_id"])

def downgrade() -> None:
    op.drop_table("speech_analyses")
