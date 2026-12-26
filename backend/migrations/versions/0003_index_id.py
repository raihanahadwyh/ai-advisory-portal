"""name the column for what it now holds: embedding model and passage size"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("document_chunks", "embedding_model", new_column_name="index_id")


def downgrade() -> None:
    op.alter_column("document_chunks", "index_id", new_column_name="embedding_model")
