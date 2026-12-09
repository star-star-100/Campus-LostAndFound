-- Generated from a migrated MySQL database. Install via backend/manage.py.

DELIMITER $$

CREATE FUNCTION `CampusTitleAffinity`(p_left TEXT, p_right TEXT) RETURNS double
    NO SQL
    DETERMINISTIC
    SQL SECURITY INVOKER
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
END$$

CREATE FUNCTION `DaysPassed`(p_recorded_at DATETIME, p_as_of DATE) RETURNS int
    NO SQL
    DETERMINISTIC
    SQL SECURITY INVOKER
RETURN GREATEST(0, DATEDIFF(p_as_of, DATE(p_recorded_at)))$$

CREATE FUNCTION `GetClaimApprovalRate`() RETURNS decimal(5,2)
    READS SQL DATA
    SQL SECURITY INVOKER
RETURN (
    SELECT ROUND(100 * COUNT(CASE WHEN status IN ('approved', 'handed_over', 'completed') THEN 1 END)
                 / NULLIF(COUNT(*), 0), 2)
    FROM claims
    WHERE status IN ('approved', 'handed_over', 'completed', 'rejected')
)$$

CREATE FUNCTION `GetUserFoundItemCount`(p_user_id INT) RETURNS bigint
    READS SQL DATA
    SQL SECURITY INVOKER
RETURN (SELECT COUNT(*) FROM items
        WHERE owner_id = p_user_id AND kind = 'found' AND status <> 'withdrawn')$$

CREATE FUNCTION `GetUserLostItemCount`(p_user_id INT) RETURNS bigint
    READS SQL DATA
    SQL SECURITY INVOKER
RETURN (SELECT COUNT(*) FROM items
        WHERE owner_id = p_user_id AND kind = 'lost' AND status <> 'withdrawn')$$

DELIMITER ;
