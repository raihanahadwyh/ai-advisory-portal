"""which notice each user agreed to, and when"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("consent_version", sa.String(40)))
    op.add_column("users", sa.Column("consent_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("users", "consent_at")
    op.drop_column("users", "consent_version")
