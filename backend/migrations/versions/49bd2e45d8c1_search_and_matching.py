"""Store matching parameters and index Chinese search on MySQL."""

import sqlalchemy as sa
from alembic import op

revision = "49bd2e45d8c1"
down_revision = "36e4f5921c7b"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("system_settings"):
        op.create_table(
            "system_settings",
            sa.Column("key", sa.String(40), primary_key=True),
            sa.Column("value", sa.Integer(), nullable=False),
            sa.CheckConstraint("value BETWEEN 0 AND 100", name="ck_setting_range"),
        )
    settings = sa.table("system_settings", sa.column("key"), sa.column("value"))
    existing = set(bind.scalars(sa.select(settings.c.key)))
    for key, value in {"base": 30, "title": 35, "location": 25, "time": 10, "threshold": 70}.items():
        name = f"match.{key}"
        if name not in existing:
            bind.execute(settings.insert().values(key=name, value=value))
    if bind.dialect.name == "mysql":
        indexes = sa.inspect(bind).get_indexes("items")
        if not any(index["name"] == "ix_items_search_ngram" for index in indexes):
            op.execute("CREATE FULLTEXT INDEX ix_items_search_ngram ON items (title, description) WITH PARSER ngram")


def downgrade():
    if op.get_bind().dialect.name == "mysql":
        op.drop_index("ix_items_search_ngram", table_name="items")
    op.drop_table("system_settings")
