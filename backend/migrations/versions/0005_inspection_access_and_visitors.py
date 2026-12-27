"""document inspection, access classification, visitors, feedback and audit trail

Existing documents were never inspected, so all of them go back to quarantine. Their page text,
passages and embeddings are kept: a document that passes becomes searchable without new AI calls.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)
OLD = "status IN ('uploaded', 'processing', 'extracted', 'indexing', 'indexed', 'failed')"
NEW = "status IN ('quarantined', 'rejected', 'review', 'sanitising', 'ready', 'processing', 'searchable', 'failed')"
APPROVED = "approved_at IS NOT NULL OR status NOT IN ('ready', 'processing', 'searchable', 'failed')"


def upgrade() -> None:
    op.drop_constraint("ck_documents_status", "documents")
    op.execute("UPDATE documents SET status = 'quarantined', error = NULL")
    op.create_check_constraint("ck_documents_status", "documents", NEW)
    for column in (
        sa.Column("stage", sa.String(30)),
        sa.Column("error_code", sa.String(40)),
        sa.Column("classification", sa.String(10), nullable=False, server_default="terhad"),
        sa.Column("issuer", sa.String(200)),
        sa.Column("version", sa.String(50)),
        sa.Column("superseded_at", TIME),
        sa.Column("sanitised_name", sa.String(64)),
        sa.Column("findings", JSONB(), nullable=False, server_default="[]"),
        sa.Column("approved_at", TIME),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id")),
    ):
        op.add_column("documents", column)
    op.create_check_constraint("ck_documents_classification", "documents", "classification IN ('terbuka', 'terhad')")
    op.create_check_constraint("ck_documents_approved", "documents", APPROVED)
    for name in ("confirmed_blank", "excluded"):
        op.add_column("document_pages", sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.false()))

    op.drop_constraint("ck_users_role", "users")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin', 'officer', 'public')")

    op.alter_column("query_logs", "user_id", nullable=True)
    op.add_column("query_logs", sa.Column("visitor", sa.String(64)))
    op.add_column("query_logs", sa.Column("helpful", sa.Boolean()))
    op.add_column("query_logs", sa.Column("review", sa.String(10)))
    op.add_column("query_logs", sa.Column("reference", sa.String(32)))
    op.execute("UPDATE query_logs SET reference = replace(gen_random_uuid()::text, '-', '')")
    op.alter_column("query_logs", "reference", nullable=False)
    op.create_unique_constraint("uq_query_logs_reference", "query_logs", ["reference"])
    op.drop_constraint("query_logs_parent_id_fkey", "query_logs")
    op.create_foreign_key(
        "query_logs_parent_id_fkey", "query_logs", "query_logs", ["parent_id"], ["id"], ondelete="SET NULL"
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", TIME, nullable=False, server_default=sa.func.now(), index=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("document_id", sa.Integer(), index=True),
        sa.Column("sha256", sa.String(64)),
        sa.Column("event", sa.String(40), nullable=False),
        sa.Column("outcome", sa.String(40), nullable=False),
        sa.Column("details", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_events")
    # Entries made by visitors have no account, which the older version requires.
    op.execute("DELETE FROM query_logs WHERE user_id IS NULL")
    op.alter_column("query_logs", "user_id", nullable=False)
    for name in ("visitor", "helpful", "review", "reference"):
        op.drop_column("query_logs", name)
    op.execute("UPDATE users SET role = 'public' WHERE role = 'officer'")
    op.drop_constraint("ck_users_role", "users")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin', 'public')")
    for name in ("confirmed_blank", "excluded"):
        op.drop_column("document_pages", name)
    for name in ("ck_documents_status", "ck_documents_classification", "ck_documents_approved"):
        op.drop_constraint(name, "documents")
    op.execute("UPDATE documents SET status = CASE status WHEN 'searchable' THEN 'indexed' ELSE 'failed' END")
    op.create_check_constraint("ck_documents_status", "documents", OLD)
    for name in ("stage", "error_code", "classification", "issuer", "version", "superseded_at", "sanitised_name",
                 "findings", "approved_at", "approved_by"):  # fmt: skip
        op.drop_column("documents", name)
