"""ATS Resume Analyzer table (ROADMAP Phase 3)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.create_table(
        "ats_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("resume_source", sa.String(20), nullable=False, server_default="pasted"),
        sa.Column("extracted_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("ats_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("jd_results_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("suggestions_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("improved_bullets_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("source", sa.String(20), nullable=False, server_default="heuristic"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_ats_analyses_id", "ats_analyses", ["id"])
    op.create_index("ix_ats_analyses_user_id", "ats_analyses", ["user_id"])

def downgrade() -> None:
    op.drop_table("ats_analyses")
