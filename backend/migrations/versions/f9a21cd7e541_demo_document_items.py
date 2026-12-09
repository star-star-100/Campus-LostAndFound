"""Update the location catalog and identify imported demonstration items."""

import sqlalchemy as sa
from alembic import op

revision = "f9a21cd7e541"
down_revision = "a2db7714ce80"
branch_labels = None
depends_on = None

LOCATIONS = (
    "图书馆", "第一食堂", "体育馆", "宿舍区", "东门",
    "第二食堂", "西门", "南门", "北门",
    "博理楼A", "博理楼B", "博理楼C", "博理楼D",
    "劝学楼A", "劝学楼B", "劝学楼C", "明理楼A", "明理楼B", "明理楼C", "风雨操场", "生活区操场",
)
RETIRED_LOCATIONS = ("综合教学楼", "学生活动中心")


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if "active" not in {column["name"] for column in inspector.get_columns("locations")}:
        op.add_column("locations", sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()))
    if "demo_key" not in {column["name"] for column in inspector.get_columns("items")}:
        op.add_column("items", sa.Column("demo_key", sa.String(40), nullable=True))
    if "uq_items_demo_key" not in {index["name"] for index in inspector.get_indexes("items")}:
        op.create_index("uq_items_demo_key", "items", ["demo_key"], unique=True)

    location = sa.table("locations", sa.column("name"), sa.column("active", sa.Boolean()))
    existing = set(connection.scalars(sa.select(location.c.name)))
    for name in LOCATIONS:
        if name not in existing:
            connection.execute(location.insert().values(name=name, active=True))
    connection.execute(location.update().where(location.c.name.in_(RETIRED_LOCATIONS)).values(active=False))


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to keep imported examples and their history")
