"""Add publication review, retention, account affiliation and saved items."""

import sqlalchemy as sa
from alembic import op

from app.matching import normalized_title

revision = "d3b65ae914c0"
down_revision = "b83cf9142e60"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if not inspector.has_table("departments"):
        op.create_table("departments", sa.Column("id", sa.Integer(), primary_key=True),
                        sa.Column("name", sa.String(60), nullable=False, unique=True))
    users = {column["name"] for column in inspector.get_columns("users")}
    if "identity" not in users:
        op.add_column("users", sa.Column("identity", sa.String(12), server_default="student", nullable=False))
    if "department_id" not in users:
        op.add_column("users", sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id",
                      name="fk_users_department")), inline_references=True)
    items = {column["name"] for column in inspector.get_columns("items")}
    for column in (
        sa.Column("review_state", sa.String(12), server_default="approved", nullable=False),
        sa.Column("disposition", sa.String(20), server_default="active", nullable=False),
        sa.Column("retained_from", sa.DateTime(), nullable=True),
        sa.Column("match_title", sa.Text(), nullable=True),
    ):
        if column.name not in items:
            op.add_column("items", column)
    if "ix_items_lifecycle" not in {index["name"] for index in inspector.get_indexes("items")}:
        op.create_index("ix_items_lifecycle", "items", ["disposition", "review_state", "status", "created_at"])
    last = 0
    while rows := connection.execute(sa.text(
        "SELECT id, title FROM items WHERE match_title IS NULL AND id > :last ORDER BY id LIMIT 500"
    ), {"last": last}).all():
        connection.execute(sa.text("UPDATE items SET match_title = :name WHERE id = :id"), [
            {"name": normalized_title(row.title), "id": row.id} for row in rows
        ])
        last = rows[-1].id
    if not inspector.has_table("item_events"):
        op.create_table(
            "item_events", sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("item_id", sa.Integer(), sa.ForeignKey("items.id"), nullable=False),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id")),
            sa.Column("action", sa.String(24), nullable=False),
            sa.Column("note", sa.String(300), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )
    if "ix_item_events_item_id" not in {index["name"] for index in sa.inspect(connection).get_indexes("item_events")}:
        op.create_index("ix_item_events_item_id", "item_events", ["item_id"])
    if not inspector.has_table("favorites"):
        op.create_table(
            "favorites",
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
            sa.Column("item_id", sa.Integer(), sa.ForeignKey("items.id"), primary_key=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to preserve publication and disposition history")
