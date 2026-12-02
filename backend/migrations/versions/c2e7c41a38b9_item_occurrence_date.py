"""Store the calendar date for an occurrence with no known time."""

import sqlalchemy as sa
from alembic import op

revision = "c2e7c41a38b9"
down_revision = "e3c7a189ab04"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("items", sa.Column("occurred_date", sa.Date(), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM items WHERE occurred_date IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("The previous schema cannot represent an occurrence without a time")
    op.drop_column("items", "occurred_date")
