"""Allow a claim to wait for the applicant after physical handover."""

from alembic import op
from sqlalchemy import text

revision = "e3c7a189ab04"
down_revision = "49240df668b0"
branch_labels = None
depends_on = None

ORIGINAL_STATUS = "status IN ('pending', 'approved', 'rejected', 'cancelled', 'completed')"
HANDOVER_STATUS = "status IN ('pending', 'approved', 'handed_over', 'rejected', 'cancelled', 'completed')"


def replace_check(previous, current, condition):
    if op.get_context().dialect.name == "mysql":
        op.execute(f"ALTER TABLE claims DROP CHECK {previous}, ADD CONSTRAINT {current} CHECK ({condition})")
    else:
        with op.batch_alter_table("claims") as batch:
            batch.drop_constraint(previous, type_="check")
            batch.create_check_constraint(current, condition)


def upgrade():
    replace_check("ck_claim_status", "ck_claim_status_v2", HANDOVER_STATUS)


def downgrade():
    for table in ("claims", "claim_events"):
        if op.get_bind().execute(text(f"SELECT 1 FROM {table} WHERE status = 'handed_over' LIMIT 1")).first():
            raise RuntimeError("Downgrade cannot represent recorded handovers; preserve this database before restoring an older backup")
    replace_check("ck_claim_status_v2", "ck_claim_status", ORIGINAL_STATUS)
