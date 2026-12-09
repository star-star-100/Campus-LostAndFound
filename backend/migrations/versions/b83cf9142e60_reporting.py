"""Install read-only dashboard and account activity reports."""

from alembic import op

revision = "b83cf9142e60"
down_revision = "49bd2e45d8c1"
branch_labels = None
depends_on = None

CLAIM_ACTIVITY = """
SELECT c.id AS claim_id, c.applicant_id, c.item_id, i.title, l.name AS location,
       c.status, c.created_at, e.created_at AS last_event_at, u.name AS last_actor
FROM claims AS c
JOIN items AS i ON i.id = c.item_id
JOIN locations AS l ON l.id = i.location_id
LEFT JOIN claim_events AS e ON e.id = (
    SELECT MAX(h.id) FROM claim_events AS h WHERE h.claim_id = c.id
)
LEFT JOIN users AS u ON u.id = e.actor_id
"""

FUNCTIONS = {
    "DaysPassed": """
CREATE FUNCTION DaysPassed(p_recorded_at DATETIME, p_as_of DATE)
RETURNS INT DETERMINISTIC NO SQL SQL SECURITY INVOKER
RETURN GREATEST(0, DATEDIFF(p_as_of, DATE(p_recorded_at)))
""",
    "GetUserFoundItemCount": """
CREATE FUNCTION GetUserFoundItemCount(p_user_id INT)
RETURNS BIGINT READS SQL DATA SQL SECURITY INVOKER
RETURN (SELECT COUNT(*) FROM items
        WHERE owner_id = p_user_id AND kind = 'found' AND status <> 'withdrawn')
""",
    "GetUserLostItemCount": """
CREATE FUNCTION GetUserLostItemCount(p_user_id INT)
RETURNS BIGINT READS SQL DATA SQL SECURITY INVOKER
RETURN (SELECT COUNT(*) FROM items
        WHERE owner_id = p_user_id AND kind = 'lost' AND status <> 'withdrawn')
""",
    "GetClaimApprovalRate": """
CREATE FUNCTION GetClaimApprovalRate()
RETURNS DECIMAL(5,2) READS SQL DATA SQL SECURITY INVOKER
RETURN (
    SELECT ROUND(100 * COUNT(CASE WHEN status IN ('approved', 'handed_over', 'completed') THEN 1 END)
                 / NULLIF(COUNT(*), 0), 2)
    FROM claims
    WHERE status IN ('approved', 'handed_over', 'completed', 'rejected')
)
""",
}

PROCEDURES = {
    "GetDashboardStats": """
CREATE PROCEDURE GetDashboardStats()
READS SQL DATA SQL SECURITY INVOKER
SELECT COUNT(CASE WHEN kind = 'lost' AND status = 'open' THEN 1 END) AS lost,
       COUNT(CASE WHEN kind = 'found' AND status = 'open' THEN 1 END) AS found,
       COUNT(CASE WHEN status = 'returned' THEN 1 END) AS returned,
       GetClaimApprovalRate() AS approval_rate
FROM items
""",
    "GetUserActivityReport": """
CREATE PROCEDURE GetUserActivityReport(IN p_user_id INT, IN p_as_of DATE)
READS SQL DATA SQL SECURITY INVOKER
SELECT GetUserFoundItemCount(p_user_id) AS found_count,
       GetUserLostItemCount(p_user_id) AS lost_count,
       DaysPassed((SELECT MIN(created_at) FROM items
                   WHERE owner_id = p_user_id AND status <> 'withdrawn'), p_as_of) AS days_since_first_post,
       COUNT(*) AS claim_count,
       COUNT(CASE WHEN status = 'completed' THEN 1 END) AS completed_count
FROM claims WHERE applicant_id = p_user_id
""",
}


def upgrade():
    connection = op.get_bind()
    mysql = connection.dialect.name == "mysql"
    if mysql:
        existing = set(connection.exec_driver_sql(
            "SELECT ROUTINE_TYPE, LOWER(ROUTINE_NAME) FROM information_schema.ROUTINES "
            "WHERE ROUTINE_SCHEMA = DATABASE()"
        ).all())
        for kind, definitions in (("FUNCTION", FUNCTIONS), ("PROCEDURE", PROCEDURES)):
            for name, definition in definitions.items():
                if (kind, name.lower()) not in existing:
                    connection.exec_driver_sql(definition)
    security = "OR REPLACE SQL SECURITY INVOKER " if mysql else ""
    connection.exec_driver_sql(f"CREATE {security}VIEW v_claim_activity AS {CLAIM_ACTIVITY}")


def downgrade():
    connection = op.get_bind()
    connection.exec_driver_sql("DROP VIEW IF EXISTS v_claim_activity")
    if connection.dialect.name == "mysql":
        for kind, definitions in (("PROCEDURE", PROCEDURES), ("FUNCTION", FUNCTIONS)):
            for name in definitions:
                connection.exec_driver_sql(f"DROP {kind} IF EXISTS {name}")
