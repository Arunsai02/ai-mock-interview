"""pgvector resume-JD matching (TODO step 6)

Adds:
- users.resume_embedding
- interview_sessions.job_description_embedding, match_score,
  matched_skills_json, missing_skills_json

PostgreSQL (Neon): enables the pgvector `vector` extension and uses real
vector(768) columns. Neon supports pgvector on free tier; CREATE EXTENSION
runs inside the migration transaction.

SQLite (local dev/tests): embedding columns are TEXT holding JSON arrays
(models.EmbeddingVector handles both dialects transparently).

Existing local SQLite DB from before this migration: either delete
backend/mock_interview.db for a fresh start, or run
`alembic stamp 0002` then `alembic upgrade head` once to keep your data.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Must match llm.EMBEDDING_DIMENSIONS / models.EMBEDDING_DIMENSIONS.
EMBEDDING_DIMENSIONS = 768


def _embedding_column(name: str) -> sa.Column:
    """vector(768) on PostgreSQL, JSON TEXT elsewhere."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        return sa.Column(name, Vector(EMBEDDING_DIMENSIONS), nullable=True)
    return sa.Column(name, sa.Text(), nullable=True)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(_embedding_column("resume_embedding"))

    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.add_column(_embedding_column("job_description_embedding"))
        batch_op.add_column(sa.Column("match_score", sa.Float(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "matched_skills_json",
                sa.Text(),
                nullable=False,
                server_default="[]",
            )
        )
        batch_op.add_column(
            sa.Column(
                "missing_skills_json",
                sa.Text(),
                nullable=False,
                server_default="[]",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.drop_column("missing_skills_json")
        batch_op.drop_column("matched_skills_json")
        batch_op.drop_column("match_score")
        batch_op.drop_column("job_description_embedding")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("resume_embedding")
    # The vector extension is left installed on purpose: dropping it could
    # break other tables/apps sharing the database, and it is harmless.
