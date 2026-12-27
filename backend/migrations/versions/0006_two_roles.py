"""two roles, as in the brief: admin and public

Officers uploaded documents, which is an administrator's task in the brief, so they become administrators.
Every request now needs a login, so the visitor column is no longer used. Old visitor entries stay in the
log without a user until they expire.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET role = 'admin' WHERE role = 'officer'")
    op.drop_constraint("ck_users_role", "users")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin', 'public')")
    op.drop_column("query_logs", "visitor")


def downgrade() -> None:
    # Which administrators used to be officers is not known, so they stay administrators.
    op.add_column("query_logs", sa.Column("visitor", sa.String(64)))
    op.drop_constraint("ck_users_role", "users")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin', 'officer', 'public')")
