"""RAG question bank table (ROADMAP Phase 6)

PostgreSQL: embedding is pgvector vector(768) (extension from 0003).
SQLite: JSON text. Same pattern as resume-JD matching.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-23
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        from pgvector.sqlalchemy import Vector
        embedding = sa.Column("embedding", Vector(768), nullable=True)
    else:
        embedding = sa.Column("embedding", sa.Text(), nullable=True)
    op.create_table(
        "bank_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("topic", sa.String(120), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("answer_outline", sa.Text(), nullable=False, server_default=""),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("expected_keywords_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("skill_tags_json", sa.Text(), nullable=False, server_default="[]"),
        embedding,
        sa.Column("source", sa.String(20), nullable=False, server_default="seed"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_bank_questions_id", "bank_questions", ["id"])
    op.create_index("ix_bank_questions_category", "bank_questions", ["category"])
    op.create_index("ix_bank_questions_topic", "bank_questions", ["topic"])
    op.create_index("ix_bank_questions_created_by", "bank_questions", ["created_by"])

def downgrade() -> None:
    op.drop_table("bank_questions")
