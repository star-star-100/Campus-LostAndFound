-- Run after reporting migrations. Replace campus_lost_found with the target schema.
-- Grant this role to a dedicated reporting account and set it as that account's default role.
CREATE ROLE IF NOT EXISTS 'campus_report_reader';

GRANT SELECT (id, kind, status, owner_id, location_id, title, created_at, review_state, disposition)
    ON `campus_lost_found`.`items` TO 'campus_report_reader';
GRANT SELECT (id, item_id, applicant_id, status, created_at)
    ON `campus_lost_found`.`claims` TO 'campus_report_reader';
GRANT SELECT (id, claim_id, actor_id, created_at)
    ON `campus_lost_found`.`claim_events` TO 'campus_report_reader';
GRANT SELECT (id, name) ON `campus_lost_found`.`users` TO 'campus_report_reader';
GRANT SELECT (id, name) ON `campus_lost_found`.`locations` TO 'campus_report_reader';
GRANT SELECT ON `campus_lost_found`.`v_claim_activity` TO 'campus_report_reader';

GRANT EXECUTE ON PROCEDURE `campus_lost_found`.`GetDashboardStats` TO 'campus_report_reader';
GRANT EXECUTE ON PROCEDURE `campus_lost_found`.`GetUserActivityReport` TO 'campus_report_reader';
GRANT EXECUTE ON FUNCTION `campus_lost_found`.`DaysPassed` TO 'campus_report_reader';
GRANT EXECUTE ON FUNCTION `campus_lost_found`.`GetUserFoundItemCount` TO 'campus_report_reader';
GRANT EXECUTE ON FUNCTION `campus_lost_found`.`GetUserLostItemCount` TO 'campus_report_reader';
GRANT EXECUTE ON FUNCTION `campus_lost_found`.`GetClaimApprovalRate` TO 'campus_report_reader';

-- Example binding and revocation for an existing managed account
-- GRANT 'campus_report_reader' TO 'report_account'@'localhost';
-- SET DEFAULT ROLE 'campus_report_reader' TO 'report_account'@'localhost';
-- REVOKE 'campus_report_reader' FROM 'report_account'@'localhost';
