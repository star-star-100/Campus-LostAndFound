"""Install MySQL business procedures and event triggers."""

from alembic import op

revision = "a2db7714ce80"
down_revision = "d3b65ae914c0"
branch_labels = None
depends_on = None

AFFINITY = """
CREATE FUNCTION CampusTitleAffinity(p_left TEXT, p_right TEXT)
RETURNS DOUBLE DETERMINISTIC NO SQL SQL SECURITY INVOKER
BEGIN
    DECLARE a TEXT;
    DECLARE b TEXT;
    DECLARE width_n INT DEFAULT 1;
    DECLARE pos_n INT;
    DECLARE token VARCHAR(2);
    DECLARE seen_a JSON;
    DECLARE seen_b JSON;
    DECLARE intersections INT;
    DECLARE ratio DOUBLE;
    DECLARE result DOUBLE DEFAULT 0;
    SET a = REGEXP_REPLACE(LOWER(p_left), '[^[:alnum:]]', '');
    SET b = REGEXP_REPLACE(LOWER(p_right), '[^[:alnum:]]', '');
    SET a = REPLACE(REPLACE(REPLACE(a, '藍牙耳機', '无线耳机'), '無線耳機', '无线耳机'), '蓝牙耳机', '无线耳机');
    SET b = REPLACE(REPLACE(REPLACE(b, '藍牙耳機', '无线耳机'), '無線耳機', '无线耳机'), '蓝牙耳机', '无线耳机');
    WHILE width_n <= 2 DO
        SET seen_a = JSON_ARRAY(), seen_b = JSON_ARRAY(), intersections = 0, pos_n = 1;
        WHILE pos_n + width_n - 1 <= CHAR_LENGTH(a) DO
            SET token = SUBSTRING(a, pos_n, width_n);
            IF NOT JSON_CONTAINS(seen_a, JSON_QUOTE(token)) THEN
                SET seen_a = JSON_ARRAY_APPEND(seen_a, '$', token);
            END IF;
            SET pos_n = pos_n + 1;
        END WHILE;
        SET pos_n = 1;
        WHILE pos_n + width_n - 1 <= CHAR_LENGTH(b) DO
            SET token = SUBSTRING(b, pos_n, width_n);
            IF NOT JSON_CONTAINS(seen_b, JSON_QUOTE(token)) THEN
                SET seen_b = JSON_ARRAY_APPEND(seen_b, '$', token);
                SET intersections = intersections + JSON_CONTAINS(seen_a, JSON_QUOTE(token));
            END IF;
            SET pos_n = pos_n + 1;
        END WHILE;
        SET ratio = intersections / GREATEST(1, JSON_LENGTH(seen_a) + JSON_LENGTH(seen_b) - intersections);
        SET result = GREATEST(result, ratio * IF(width_n = 1, 0.6, 1));
        SET width_n = width_n + 1;
    END WHILE;
    RETURN result;
END
"""

MATCH = """
CREATE PROCEDURE MatchLostAndFoundItems(IN p_item INT)
MODIFIES SQL DATA SQL SECURITY INVOKER
BEGIN
    DECLARE base_n INT;
    DECLARE title_n INT;
    DECLARE location_n INT;
    DECLARE time_n INT;
    DECLARE threshold_n INT;
    SELECT MAX(CASE WHEN `key` = 'match.base' THEN value END),
           MAX(CASE WHEN `key` = 'match.title' THEN value END),
           MAX(CASE WHEN `key` = 'match.location' THEN value END),
           MAX(CASE WHEN `key` = 'match.time' THEN value END),
           MAX(CASE WHEN `key` = 'match.threshold' THEN value END)
      INTO base_n, title_n, location_n, time_n, threshold_n FROM system_settings;
    DELETE FROM matches WHERE lost_id = p_item OR found_id = p_item;
    INSERT INTO matches (lost_id, found_id, score)
    SELECT lost_id, found_id, score FROM (
        SELECT lost_id, found_id,
            LEAST(100, CASE WHEN raw_score - FLOOR(raw_score) = 0.5 AND MOD(FLOOR(raw_score), 2) = 0
                      THEN FLOOR(raw_score) ELSE ROUND(raw_score) END) AS score
        FROM (
            SELECT l.id AS lost_id, f.id AS found_id,
                   base_n + title_n * CampusTitleAffinity(COALESCE(l.match_title, l.title), COALESCE(f.match_title, f.title))
                   + IF(l.location_id = f.location_id, location_n, 0)
                   + time_n * GREATEST(0, 1 - ABS(TIMESTAMPDIFF(SECOND, l.occurred_at, f.occurred_at)) / 864000.0)
                   AS raw_score
            FROM items l JOIN items f ON f.category_id = l.category_id AND f.owner_id <> l.owner_id
            WHERE (l.id = p_item OR f.id = p_item) AND l.kind = 'lost' AND f.kind = 'found'
              AND l.status = 'open' AND f.status = 'open' AND l.review_state = 'approved' AND f.review_state = 'approved'
              AND l.disposition = 'active' AND f.disposition = 'active'
              AND f.occurred_at BETWEEN DATE_SUB(l.occurred_at, INTERVAL 1 DAY) AND DATE_ADD(l.occurred_at, INTERVAL 14 DAY)
        ) candidate_scores
    ) rounded WHERE score >= threshold_n;
    INSERT INTO notifications (user_id, event_key, title, body, item_id, `read`, created_at)
    SELECT n.owner_id, CONCAT('match:', m.lost_id, ':', m.found_id), '发现相似物品',
           CONCAT('「', n.title, '」有新线索，可以查看「', other.title, '」。'), other.id, 0, UTC_TIMESTAMP()
    FROM matches m JOIN items n ON n.id IN (m.lost_id, m.found_id)
    JOIN items other ON other.id = IF(n.id = m.lost_id, m.found_id, m.lost_id)
    WHERE p_item IN (m.lost_id, m.found_id)
    ON DUPLICATE KEY UPDATE id = notifications.id;
END
"""

UPDATE_CLAIM = """
CREATE PROCEDURE UpdateClaimStatus(IN p_claim INT, IN p_actor INT, IN p_action VARCHAR(12), IN p_note VARCHAR(300))
MODIFIES SQL DATA SQL SECURITY INVOKER
BEGIN
    DECLARE v_item INT;
    DECLARE v_applicant INT;
    DECLARE v_role VARCHAR(12);
    DECLARE v_claim_state VARCHAR(12);
    DECLARE v_item_state VARCHAR(12);
    DECLARE v_review VARCHAR(12);
    DECLARE v_disposition VARCHAR(20);
    DECLARE v_claim_before VARCHAR(12);
    DECLARE v_item_before VARCHAR(12);
    DECLARE v_next VARCHAR(12);
    SELECT role INTO v_role FROM users WHERE id = p_actor AND active = 1;
    SELECT item_id, applicant_id INTO v_item, v_applicant FROM claims WHERE id = p_claim;
    IF v_role IS NULL THEN SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31002, MESSAGE_TEXT = 'inactive actor'; END IF;
    IF p_action = 'complete' AND (v_applicant IS NULL OR v_applicant <> p_actor) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31005, MESSAGE_TEXT = 'applicant receipt required';
    END IF;
    IF v_item IS NULL OR (p_action = 'cancel' AND v_applicant <> p_actor) THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31001, MESSAGE_TEXT = 'claim not found';
    END IF;
    IF p_action NOT IN ('cancel', 'complete') THEN
        IF v_role NOT IN ('admin', 'staff') THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31002, MESSAGE_TEXT = 'staff required';
        END IF;
        IF v_applicant = p_actor THEN
            SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31004, MESSAGE_TEXT = 'self review';
        END IF;
    END IF;
    SELECT status, review_state, disposition INTO v_item_state, v_review, v_disposition
      FROM items WHERE id = v_item FOR UPDATE;
    SELECT status INTO v_claim_state FROM claims WHERE id = p_claim FOR UPDATE;
    CASE p_action
      WHEN 'approve' THEN SET v_claim_before = 'pending', v_item_before = 'open', v_next = 'approved';
      WHEN 'reject' THEN SET v_claim_before = 'pending', v_item_before = 'open', v_next = 'rejected';
      WHEN 'cancel' THEN SET v_claim_before = 'pending', v_item_before = 'open', v_next = 'cancelled';
      WHEN 'handover' THEN SET v_claim_before = 'approved', v_item_before = 'handover', v_next = 'handed_over';
      WHEN 'complete' THEN SET v_claim_before = 'handed_over', v_item_before = 'handover', v_next = 'completed';
      ELSE SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31003, MESSAGE_TEXT = 'unknown action';
    END CASE;
    IF v_claim_state <> v_claim_before OR v_item_state <> v_item_before
       OR v_review <> 'approved' OR v_disposition <> 'active' THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31003, MESSAGE_TEXT = 'claim or item state changed';
    END IF;
    IF p_action = 'approve' THEN
        UPDATE items SET status = 'handover' WHERE id = v_item;
        INSERT INTO claim_events (claim_id, actor_id, status, note, created_at)
        SELECT id, p_actor, 'rejected', '该物品已有获批的认领申请', UTC_TIMESTAMP()
        FROM claims WHERE item_id = v_item AND id <> p_claim AND status = 'pending';
        UPDATE claims SET status = 'rejected' WHERE item_id = v_item AND id <> p_claim AND status = 'pending';
    ELSEIF p_action = 'complete' THEN
        UPDATE items SET status = 'returned' WHERE id = v_item;
    END IF;
    INSERT INTO claim_events (claim_id, actor_id, status, note, created_at)
    VALUES (p_claim, p_actor, v_next, COALESCE(p_note, ''), UTC_TIMESTAMP());
    UPDATE claims SET status = v_next WHERE id = p_claim;
    SELECT v_next AS status;
END
"""

COMPLETE = """
CREATE PROCEDURE CompleteHandover(IN p_claim INT, IN p_actor INT)
MODIFIES SQL DATA SQL SECURITY INVOKER
CALL UpdateClaimStatus(p_claim, p_actor, 'complete', '')
"""

ARCHIVE = """
CREATE PROCEDURE ArchiveOldItems(IN p_cutoff DATETIME, IN p_time DATETIME, IN p_limit INT)
MODIFIES SQL DATA SQL SECURITY INVOKER
BEGIN
    DECLARE item_n INT;
    DECLARE affected INT DEFAULT 0;
    DECLARE finished BOOL DEFAULT FALSE;
    DECLARE jobs CURSOR FOR
      SELECT i.id FROM items i
      WHERE i.kind = 'found' AND i.status = 'open' AND review_state = 'approved' AND disposition = 'active'
        AND COALESCE(retained_from, created_at) <= p_cutoff
        AND NOT EXISTS (SELECT 1 FROM claims c WHERE c.item_id = i.id
                        AND c.status IN ('pending', 'approved', 'handed_over'))
      ORDER BY i.id LIMIT p_limit FOR UPDATE SKIP LOCKED;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET finished = TRUE;
    OPEN jobs;
    read_jobs: LOOP
        FETCH jobs INTO item_n;
        IF finished THEN LEAVE read_jobs; END IF;
        UPDATE items SET disposition = 'pending_disposal' WHERE id = item_n;
        INSERT INTO item_events (item_id, action, note, created_at) VALUES (item_n, 'marked_due', '', p_time);
        SET affected = affected + 1;
    END LOOP;
    CLOSE jobs;
    SELECT affected AS marked;
END
"""

BULK = """
CREATE PROCEDURE BulkNotifyUsers(IN p_scope VARCHAR(12), IN p_key VARCHAR(80),
                                 IN p_title VARCHAR(100), IN p_body TEXT)
MODIFIES SQL DATA SQL SECURITY INVOKER
BEGIN
    IF p_scope IS NULL OR p_scope NOT IN ('all', 'member', 'staff', 'admin') THEN
        SIGNAL SQLSTATE '45000' SET MYSQL_ERRNO = 31003, MESSAGE_TEXT = 'invalid notification scope';
    END IF;
    INSERT INTO notifications (user_id, event_key, title, body, `read`, created_at)
    SELECT id, p_key, p_title, p_body, 0, UTC_TIMESTAMP() FROM users
    WHERE active = 1 AND (p_scope = 'all' OR role = p_scope)
    ON DUPLICATE KEY UPDATE id = notifications.id;
    SELECT ROW_COUNT() AS sent;
END
"""

NEW_CLAIM = """
CREATE TRIGGER trg_new_claim AFTER INSERT ON claims FOR EACH ROW
BEGIN
    IF NEW.status = 'pending' THEN
        INSERT INTO notifications (user_id, event_key, title, body, item_id, claim_id, `read`, created_at)
        SELECT u.id, CONCAT('review:', NEW.id), '有新的认领申请', CONCAT('「', i.title, '」等待审核。'),
               i.id, NEW.id, 0, UTC_TIMESTAMP()
        FROM users u JOIN items i ON i.id = NEW.item_id
        WHERE u.active = 1 AND u.role IN ('staff', 'admin')
        ON DUPLICATE KEY UPDATE id = notifications.id;
    END IF;
END
"""

CLAIM_STATUS = """
CREATE TRIGGER trg_claim_status AFTER UPDATE ON claims FOR EACH ROW
BEGIN
    DECLARE label_text VARCHAR(16);
    DECLARE note_text VARCHAR(300);
    IF OLD.status <> NEW.status THEN
        SET label_text = CASE NEW.status WHEN 'approved' THEN '待交接' WHEN 'handed_over' THEN '待确认收回'
                         WHEN 'completed' THEN '已完成' WHEN 'cancelled' THEN '已取消'
                         WHEN 'rejected' THEN '已驳回' ELSE '待审核' END;
        SET note_text = (SELECT note FROM claim_events WHERE claim_id = NEW.id AND status = NEW.status
                         ORDER BY id DESC LIMIT 1);
        INSERT INTO notifications (user_id, event_key, title, body, item_id, claim_id, `read`, created_at)
        SELECT NEW.applicant_id, CONCAT('claim:', NEW.id, ':', NEW.status), CONCAT('认领进度 · ', label_text),
               CONCAT('「', i.title, '」的认领申请', label_text, '。', IF(COALESCE(note_text, '') = '', '', CONCAT(' 备注：', note_text))),
               i.id, NEW.id, 0, UTC_TIMESTAMP() FROM items i WHERE i.id = NEW.item_id
        ON DUPLICATE KEY UPDATE id = notifications.id;
        IF NEW.status IN ('approved', 'handed_over', 'completed') THEN
            INSERT INTO notifications (user_id, event_key, title, body, item_id, `read`, created_at)
            SELECT i.owner_id, CONCAT('owner-claim:', NEW.id, ':', NEW.status), CONCAT('招领进度 · ', label_text),
                   CONCAT('您发布的「', i.title, '」', label_text, '。'), i.id, 0, UTC_TIMESTAMP()
            FROM items i WHERE i.id = NEW.item_id AND i.owner_id <> NEW.applicant_id
            ON DUPLICATE KEY UPDATE id = notifications.id;
        END IF;
    END IF;
END
"""

DASHBOARD = """
CREATE PROCEDURE GetDashboardStats()
READS SQL DATA SQL SECURITY INVOKER
SELECT COUNT(CASE WHEN kind = 'lost' AND status = 'open' THEN 1 END) AS lost,
       COUNT(CASE WHEN kind = 'found' AND status = 'open' THEN 1 END) AS found,
       COUNT(CASE WHEN status = 'returned' THEN 1 END) AS returned,
       GetClaimApprovalRate() AS approval_rate
FROM items WHERE review_state = 'approved' AND disposition = 'active'
"""


def upgrade():
    db = op.get_bind()
    if db.dialect.name != "mysql":
        return
    procedures = {"MatchLostAndFoundItems": MATCH, "UpdateClaimStatus": UPDATE_CLAIM, "CompleteHandover": COMPLETE,
                  "ArchiveOldItems": ARCHIVE, "BulkNotifyUsers": BULK, "GetDashboardStats": DASHBOARD}
    triggers = {"trg_new_claim": NEW_CLAIM, "trg_claim_status": CLAIM_STATUS}
    for kind in ("lost", "found"):
        triggers[f"trg_{kind}_match"] = f"""
CREATE TRIGGER trg_{kind}_match AFTER INSERT ON items FOR EACH ROW
BEGIN
    IF NEW.kind = '{kind}' AND NEW.status = 'open' AND NEW.review_state = 'approved' AND NEW.disposition = 'active' THEN
        CALL MatchLostAndFoundItems(NEW.id);
    END IF;
END
"""
        triggers[f"trg_{kind}_removed"] = f"""
CREATE TRIGGER trg_{kind}_removed AFTER UPDATE ON items FOR EACH ROW
BEGIN
    IF NEW.kind = '{kind}' AND OLD.status <> 'withdrawn' AND NEW.status = 'withdrawn' THEN
        INSERT INTO item_events (item_id, actor_id, action, note, created_at)
        VALUES (NEW.id, NEW.owner_id, 'withdraw', '', UTC_TIMESTAMP());
        INSERT INTO notifications (user_id, event_key, title, body, `read`, created_at)
        SELECT DISTINCT u.owner_id, CONCAT('item-withdraw:', NEW.id), '匹配线索已撤回',
               CONCAT('「', NEW.title, '」已撤回。'), 0, UTC_TIMESTAMP()
        FROM matches m JOIN items u ON u.id = IF(m.lost_id = NEW.id, m.found_id, m.lost_id)
        WHERE NEW.id IN (m.lost_id, m.found_id)
        ON DUPLICATE KEY UPDATE id = notifications.id;
    END IF;
END
"""
    for name in triggers:
        db.exec_driver_sql(f"DROP TRIGGER IF EXISTS {name}")
    for name in procedures:
        db.exec_driver_sql(f"DROP PROCEDURE IF EXISTS {name}")
    db.exec_driver_sql("DROP FUNCTION IF EXISTS CampusTitleAffinity")
    db.exec_driver_sql(AFFINITY)
    for statement in (*procedures.values(), *triggers.values()):
        db.exec_driver_sql(statement)


def downgrade():
    raise RuntimeError("Restore a pre-upgrade backup to preserve notices and business history")
