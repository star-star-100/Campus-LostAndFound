# MySQL 数据库规划

数据库尚未建表，待确认实际需求后设计 ER 图及字段。推荐 MySQL 8.x / InnoDB、utf8mb4、主外键约束及事务。

候选实体：users、roles、departments、locations、categories、lost_items、found_items、claims、notifications、item_images、claim_records、claim_evidence、matches、operation_logs、favorites 等。若采用失物/招领分表，图片关联必须采用可被数据库约束的设计（独立关联表或统一父实体），避免无外键的多态关联。

- [ ] 确认用户角色、审核与物品状态规则。
- [ ] 绘制 ER 图、3NF 分析、字段与约束设计。
- [ ] 创建 schema、索引和测试数据，使用 Alembic 作为结构迁移权威来源。
- [ ] 设计触发器：匹配、通知及状态审计；避免同一通知重复生成。
- [ ] 设计存储过程：认领审核、确认交接、匹配、归档与统计。
- [ ] 设计函数：存放天数、发布次数、认领通过率。
- [ ] 实现视图、JOIN、子查询、聚合及 EXPLAIN。
- [ ] 通过事务和行锁保证每件物品至多一个有效批准申请。
- [ ] 配置最小权限服务账号，验证备份与恢复。

计划脚本：schema.sql、indexes.sql、triggers.sql、procedures.sql、functions.sql、views.sql、privileges.sql、queries.sql、sample_data.sql。此阶段不创建空 SQL 文件冒充实现。生产环境不开放任意 SQL 执行；超期归档使用定时任务而非仅依赖 UPDATE 触发器。
