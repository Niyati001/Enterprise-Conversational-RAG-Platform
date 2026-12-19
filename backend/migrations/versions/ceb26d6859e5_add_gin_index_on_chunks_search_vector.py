"""add_gin_index_on_chunks_search_vector

Revision ID: ceb26d6859e5
Revises: c0c728f37092
Create Date: 2026-12-18 19:08:37.348652

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'ceb26d6859e5'
down_revision: str | Sequence[str] | None = 'c0c728f37092'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        "ix_chunks_search_vector",
        "chunks",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_chunks_search_vector", table_name="chunks")
