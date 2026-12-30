"""purposes stored with each catalogue, uploads waiting for approval, and Malay descriptions"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("products", "setting", nullable=True)
    op.alter_column("products", "languages", type_=ARRAY(sa.String(20)))
    op.add_column("products", sa.Column("use_case_ms", sa.Text()))
    op.add_column("products", sa.Column("category_ms", sa.String(120)))
    # Older imports have no purposes, so the start-up loads the supplied catalogue again.
    op.execute("UPDATE catalogue_imports SET active = false")
    op.add_column("catalogue_imports", sa.Column("purposes", sa.JSON(), server_default="{}", nullable=False))
    op.add_column("catalogue_imports", sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id")))
    op.create_table(
        "catalogue_drafts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("original", sa.LargeBinary(), nullable=False),
        sa.Column("suggested", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("catalogue_drafts")
    op.drop_column("catalogue_imports", "approved_by")
    op.drop_column("catalogue_imports", "purposes")
    op.execute("DELETE FROM products")  # the start-up loads them again
    op.drop_column("products", "category_ms")
    op.drop_column("products", "use_case_ms")
    op.alter_column("products", "languages", type_=ARRAY(sa.String(2)))
    op.alter_column("products", "setting", nullable=False)
