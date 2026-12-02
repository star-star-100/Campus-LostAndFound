-- =============================================================
-- 演示数据：基础字典（分类 / 地点 / 部门）
-- 幂等：可重复执行
-- 用法：mysql -u app_campus -p campus_lostfound < database/sample_data.sql
-- 说明：业务样例数据（物品、认领、通知）在阶段 03 的迁移与样例脚本中补充
-- =============================================================

INSERT INTO categories (code, name, icon, sort_order) VALUES
  ('card',        '证件',     'Postcard',    10),
  ('electronics', '电子产品', 'Cellphone',   20),
  ('book',        '书籍资料', 'Notebook',    30),
  ('clothing',    '衣物配饰', 'Handbag',     40),
  ('key',         '钥匙',     'Key',         50),
  ('bottle',      '水杯',     'Goblet',      60),
  ('sports',      '运动器材', 'Basketball',  70),
  ('other',       '其他',     'MoreFilled',  80)
ON DUPLICATE KEY UPDATE name = VALUES(name), icon = VALUES(icon), sort_order = VALUES(sort_order);

INSERT INTO locations (name, area) VALUES
  ('图书馆',        '东区'),
  ('教学楼 A',      '东区'),
  ('第一食堂',      '中区'),
  ('体育馆',        '西区'),
  ('学生宿舍区',    '南区'),
  ('实验楼',        '西区')
ON DUPLICATE KEY UPDATE area = VALUES(area);

INSERT INTO departments (name) VALUES
  ('信息工程学院'),
  ('后勤保障处'),
  ('学生工作处')
ON DUPLICATE KEY UPDATE name = VALUES(name);
