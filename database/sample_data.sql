-- Run only on a disposable database initialized by manage.py --seed-demo.
-- These two additional fixtures create one matched pair and two notices.
START TRANSACTION;
INSERT INTO items (kind, status, title, description, category_id, location_id, owner_id, occurred_at, created_at)
SELECT 'lost', 'open', '蓝牙耳机数据库样例', '数据库实验样例寻物', c.id, l.id, u.id, UTC_TIMESTAMP(), UTC_TIMESTAMP()
FROM categories c JOIN locations l ON l.name = '图书馆' JOIN users u ON u.username = 'student'
WHERE c.name = '电子设备' AND NOT EXISTS (SELECT 1 FROM items i WHERE i.title = '蓝牙耳机数据库样例');

INSERT INTO items (kind, status, title, description, category_id, location_id, owner_id, occurred_at, created_at)
SELECT 'found', 'open', '无线耳机数据库样例', '数据库实验样例招领', c.id, l.id, u.id, UTC_TIMESTAMP(), UTC_TIMESTAMP()
FROM categories c JOIN locations l ON l.name = '图书馆' JOIN users u ON u.username = 'lin'
WHERE c.name = '电子设备' AND NOT EXISTS (SELECT 1 FROM items i WHERE i.title = '无线耳机数据库样例');
COMMIT;

SELECT m.id, m.score, l.title AS lost_title, f.title AS found_title
FROM matches m JOIN items l ON l.id = m.lost_id JOIN items f ON f.id = m.found_id
WHERE l.title = '蓝牙耳机数据库样例' AND f.title = '无线耳机数据库样例';
