"""Move original and thumbnail images from database rows to files."""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

from app.media_store import MediaStore

revision = "8cc40f2d67e1"
down_revision = "c2e7c41a38b9"
branch_labels = None
depends_on = None

COLUMNS = {
    "path": sa.String(255), "thumbnail_path": sa.String(255), "mime": sa.String(64),
    "size": sa.Integer(), "sha256": sa.String(64),
}


def upgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("media")}
    if "content" not in existing and set(COLUMNS) <= existing:
        return
    for name, kind in COLUMNS.items():
        if name not in existing:
            op.add_column("media", sa.Column(name, kind, nullable=True))

    root = op.get_context().config.attributes.get("media_dir")
    last_id = 0
    while rows := bind.execute(sa.text(
        "SELECT id, item_id, content FROM media WHERE id > :last ORDER BY id LIMIT 16"
    ), {"last": last_id}).all():
        if root is None:
            raise RuntimeError("Set the media storage directory before migrating existing images")
        store = MediaStore(Path(root))
        for row in rows:
            values = store.save(row.content, item_photo=row.item_id is not None)
            bind.execute(sa.text(
                "UPDATE media SET path=:path, thumbnail_path=:thumbnail_path, mime=:mime, size=:size, sha256=:sha256 WHERE id=:id"
            ), dict(values, id=row.id))
            last_id = row.id

    if bind.dialect.name == "mysql":
        op.execute("ALTER TABLE media MODIFY path VARCHAR(255) NOT NULL, MODIFY mime VARCHAR(64) NOT NULL, "
                   "MODIFY size INT NOT NULL, MODIFY sha256 VARCHAR(64) NOT NULL, DROP COLUMN content")
    else:
        with op.batch_alter_table("media") as batch:
            for name in ("path", "mime", "size", "sha256"):
                batch.alter_column(name, existing_type=COLUMNS[name], nullable=False)
            batch.drop_column("content")


def downgrade():
    raise RuntimeError("Restore the database and media backup created before conversion to roll back")
