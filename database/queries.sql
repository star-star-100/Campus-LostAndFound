-- JOIN with latest processing event via the reporting view.
SELECT claim_id, title, location, status, last_actor, created_at
FROM v_claim_activity ORDER BY claim_id DESC LIMIT 30;

-- Eligible old found items without an open claim.
SELECT i.id, i.title, i.created_at, i.disposition FROM items i
WHERE i.kind = 'found' AND i.status = 'open' AND i.review_state = 'approved'
  AND i.disposition IN ('active', 'pending_disposal')
  AND COALESCE(i.retained_from, i.created_at) <= UTC_TIMESTAMP() - INTERVAL 30 DAY
  AND NOT EXISTS (SELECT 1 FROM claims c WHERE c.item_id = i.id
                  AND c.status IN ('pending', 'approved', 'handed_over'))
ORDER BY i.created_at, i.id LIMIT 30;

SELECT DATE(created_at) AS publication_day, COUNT(*) AS published,
       COUNT(CASE WHEN status = 'returned' THEN 1 END) AS returned
FROM items WHERE review_state = 'approved' AND disposition = 'active' AND status <> 'withdrawn'
  AND created_at >= UTC_TIMESTAMP() - INTERVAL 30 DAY
GROUP BY publication_day ORDER BY publication_day DESC;
