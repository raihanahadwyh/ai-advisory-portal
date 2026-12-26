"""chunks and query log"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

OLD = ("uploaded", "processing", "extracted", "failed")
NEW = ("uploaded", "processing", "extracted", "indexing", "indexed", "failed")


def _set_statuses(values: tuple[str, ...]) -> None:
    op.drop_constraint("ck_documents_status", "documents")
    op.create_check_constraint("ck_documents_status", "documents", sa.column("status").in_(values))


def upgrade() -> None:
    _set_statuses(NEW)
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pdf_page", sa.Integer(), nullable=False),
        sa.Column("printed_page", sa.Integer()),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(2)),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768)),
        sa.Column("embedding_model", sa.String(100)),
        sa.UniqueConstraint("document_id", "pdf_page", "chunk_index", name="uq_document_chunks_position"),
    )
    op.create_table(
        "query_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("request_id", sa.String(32)),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("sources", JSONB(), nullable=False),
        sa.Column("language", sa.String(2)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("model", sa.String(100)),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("details", JSONB(), nullable=False),
    )
    op.create_index("ix_query_logs_created_at", "query_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("query_logs")
    op.drop_table("document_chunks")
    op.execute("UPDATE documents SET status = 'extracted' WHERE status IN ('indexing', 'indexed')")
    _set_statuses(OLD)
