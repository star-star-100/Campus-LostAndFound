-- Have a DBA bind these roles to existing accounts on the target server.
-- The routine and trigger definer remains a deployment account.
CREATE ROLE IF NOT EXISTS 'campus_runtime', 'campus_migrations';
GRANT ALL PRIVILEGES ON `campus_lost_found`.* TO 'campus_migrations';
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON `campus_lost_found`.* TO 'campus_runtime';
-- GRANT 'campus_runtime' TO 'campus_service'@'%';
-- SET DEFAULT ROLE 'campus_runtime' TO 'campus_service'@'%';
-- REVOKE 'campus_runtime' FROM 'campus_service'@'%';
-- Install the separate column-scoped reporting role using reporting-privileges.sql.
