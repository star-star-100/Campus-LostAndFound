-- Generated from a migrated MySQL database. Install via backend/manage.py.

DELIMITER $$

CREATE TRIGGER `trg_claim_status` AFTER UPDATE ON `claims` FOR EACH ROW BEGIN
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
END$$

CREATE TRIGGER `trg_found_match` AFTER INSERT ON `items` FOR EACH ROW BEGIN
    IF NEW.kind = 'found' AND NEW.status = 'open' AND NEW.review_state = 'approved' AND NEW.disposition = 'active' THEN
        CALL MatchLostAndFoundItems(NEW.id);
    END IF;
END$$

CREATE TRIGGER `trg_found_removed` AFTER UPDATE ON `items` FOR EACH ROW BEGIN
    IF NEW.kind = 'found' AND OLD.status <> 'withdrawn' AND NEW.status = 'withdrawn' THEN
        INSERT INTO item_events (item_id, actor_id, action, note, created_at)
        VALUES (NEW.id, NEW.owner_id, 'withdraw', '', UTC_TIMESTAMP());
        INSERT INTO notifications (user_id, event_key, title, body, `read`, created_at)
        SELECT DISTINCT u.owner_id, CONCAT('item-withdraw:', NEW.id), '匹配线索已撤回',
               CONCAT('「', NEW.title, '」已撤回。'), 0, UTC_TIMESTAMP()
        FROM matches m JOIN items u ON u.id = IF(m.lost_id = NEW.id, m.found_id, m.lost_id)
        WHERE NEW.id IN (m.lost_id, m.found_id)
        ON DUPLICATE KEY UPDATE id = notifications.id;
    END IF;
END$$

CREATE TRIGGER `trg_lost_match` AFTER INSERT ON `items` FOR EACH ROW BEGIN
    IF NEW.kind = 'lost' AND NEW.status = 'open' AND NEW.review_state = 'approved' AND NEW.disposition = 'active' THEN
        CALL MatchLostAndFoundItems(NEW.id);
    END IF;
END$$

CREATE TRIGGER `trg_lost_removed` AFTER UPDATE ON `items` FOR EACH ROW BEGIN
    IF NEW.kind = 'lost' AND OLD.status <> 'withdrawn' AND NEW.status = 'withdrawn' THEN
        INSERT INTO item_events (item_id, actor_id, action, note, created_at)
        VALUES (NEW.id, NEW.owner_id, 'withdraw', '', UTC_TIMESTAMP());
        INSERT INTO notifications (user_id, event_key, title, body, `read`, created_at)
        SELECT DISTINCT u.owner_id, CONCAT('item-withdraw:', NEW.id), '匹配线索已撤回',
               CONCAT('「', NEW.title, '」已撤回。'), 0, UTC_TIMESTAMP()
        FROM matches m JOIN items u ON u.id = IF(m.lost_id = NEW.id, m.found_id, m.lost_id)
        WHERE NEW.id IN (m.lost_id, m.found_id)
        ON DUPLICATE KEY UPDATE id = notifications.id;
    END IF;
END$$

CREATE TRIGGER `trg_new_claim` AFTER INSERT ON `claims` FOR EACH ROW BEGIN
    IF NEW.status = 'pending' THEN
        INSERT INTO notifications (user_id, event_key, title, body, item_id, claim_id, `read`, created_at)
        SELECT u.id, CONCAT('review:', NEW.id), '有新的认领申请', CONCAT('「', i.title, '」等待审核。'),
               i.id, NEW.id, 0, UTC_TIMESTAMP()
        FROM users u JOIN items i ON i.id = NEW.item_id
        WHERE u.active = 1 AND u.role IN ('staff', 'admin')
        ON DUPLICATE KEY UPDATE id = notifications.id;
    END IF;
END$$

DELIMITER ;
