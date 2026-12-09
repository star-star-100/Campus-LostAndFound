-- The DDL for these indexes is already included in schema.sql.
-- Run the query plans against a test database with representative data.
EXPLAIN SELECT id FROM items
WHERE review_state = 'approved' AND disposition = 'active' AND status = 'open' AND kind = 'found'
ORDER BY occurred_at DESC, id DESC LIMIT 9;

EXPLAIN SELECT id FROM items
WHERE MATCH(title, description) AGAINST('"无线耳机"' IN BOOLEAN MODE)
ORDER BY occurred_at DESC, id DESC LIMIT 9;

EXPLAIN SELECT id FROM claims
WHERE item_id = 1 AND status = 'pending';

EXPLAIN SELECT claim_id, status FROM v_claim_activity
WHERE applicant_id = 1 ORDER BY claim_id DESC LIMIT 5;
