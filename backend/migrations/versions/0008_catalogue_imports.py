"""history of catalogue imports, and catalogue values that may be unknown"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

OPTIONAL = ("payload_kg", "runtime_hours", "lift", "languages", "price_min", "price_max", "lead_time_weeks")


def upgrade() -> None:
    for column in OPTIONAL:
        op.alter_column("products", column, nullable=True)
    op.create_table(
        "catalogue_imports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("tags_sha256", sa.String(64), nullable=False),
        sa.Column("original", sa.LargeBinary(), nullable=False),
        sa.Column("cleaned", sa.Text(), nullable=False),
        sa.Column("report", JSONB(), nullable=False),
    )
    op.create_index(
        "uq_one_active_catalogue", "catalogue_imports", ["active"], unique=True, postgresql_where=sa.text("active")
    )


def downgrade() -> None:
    op.drop_table("catalogue_imports")
    op.execute("DELETE FROM products")  # the start-up loads them again
    for column in OPTIONAL:
        op.alter_column("products", column, nullable=False)
