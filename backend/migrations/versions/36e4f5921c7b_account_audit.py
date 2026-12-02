"""Persist login throttles and administrative audit entries."""

import sqlalchemy as sa
from alembic import op

revision = "36e4f5921c7b"
down_revision = "8cc40f2d67e1"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("login_throttles"):
        op.create_table(
            "login_throttles",
            sa.Column("bucket", sa.String(64), primary_key=True),
            sa.Column("failures", sa.Integer(), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
        )
    indexes = sa.inspect(bind).get_indexes("login_throttles")
    if not any(index["name"] == "ix_login_throttles_expires_at" for index in indexes):
        op.create_index("ix_login_throttles_expires_at", "login_throttles", ["expires_at"])
    if not sa.inspect(bind).has_table("operation_logs"):
        op.create_table(
            "operation_logs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id")),
            sa.Column("action", sa.String(32), nullable=False),
            sa.Column("target_type", sa.String(16), nullable=False),
            sa.Column("target_id", sa.Integer(), sa.ForeignKey("users.id")),
            sa.Column("detail", sa.String(120), nullable=False),
            sa.Column("ip", sa.String(64), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )


def downgrade():
    raise RuntimeError("Preserve the audit database and restore a pre-upgrade backup to roll back")
