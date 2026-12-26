"""products, and links from a clarification to its request"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.String(10), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("use_case", sa.Text(), nullable=False),
        sa.Column("setting", sa.String(50), nullable=False),
        sa.Column("payload_kg", sa.Double(), nullable=False),
        sa.Column("runtime_hours", sa.Double(), nullable=False),
        sa.Column("lift", sa.Boolean(), nullable=False),
        sa.Column("languages", ARRAY(sa.String(2)), nullable=False),
        sa.Column("price_min", sa.Integer(), nullable=False),
        sa.Column("price_max", sa.Integer(), nullable=False),
        sa.Column("price_per_site", sa.Boolean(), nullable=False),
        sa.Column("lead_time_weeks", sa.Integer(), nullable=False),
        sa.Column("primary_tags", ARRAY(sa.String(40)), nullable=False),
        sa.Column("related_tags", ARRAY(sa.String(40)), nullable=False),
    )
    op.add_column("query_logs", sa.Column("parent_id", sa.Integer(), sa.ForeignKey("query_logs.id")))


def downgrade() -> None:
    op.drop_column("query_logs", "parent_id")
    op.drop_table("products")
