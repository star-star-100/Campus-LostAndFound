-- =============================================================
-- 本地开发数据库初始化（仅用于本机开发环境）
-- 用法（root 账号执行，会提示输入 root 密码）：
--   mysql -u root -p --default-character-set=utf8mb4 < database/dev_bootstrap.sql
--
-- 说明：
--   1. 本脚本只创建库和开发用应用账号，不建表；表结构由 Alembic 迁移负责。
--   2. 密码仅用于本机开发，生产环境必须更换，且 MySQL 不对外网开放。
-- =============================================================

CREATE DATABASE IF NOT EXISTS campus_lostfound
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'app_campus'@'localhost' IDENTIFIED BY 'Campus_Dev_2026';

-- 应用账号：仅本库 DML + DDL（Alembic 迁移需要建表）
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
  ON campus_lostfound.* TO 'app_campus'@'localhost';

FLUSH PRIVILEGES;

SELECT
  SCHEMA_NAME AS db,
  DEFAULT_CHARACTER_SET_NAME AS charset,
  DEFAULT_COLLATION_NAME AS collation
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'campus_lostfound';
