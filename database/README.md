# V1 数据库维护

版本化建表脚本在 [backend/migrations](../backend/migrations)。V1 使用统一的 `items` 表，`kind` 区分寻物和招领。初始迁移创建 10 张业务及会话表，Alembic 另外维护版本表。

| 表 | 用途与关联 |
| --- | --- |
| `users`、`login_sessions` | 用户、角色和登录会话。停用用户时撤销会话并保留业务历史 |
| `categories`、`locations` | 分类与地点词表，一条词表记录可用于多个物品 |
| `items` | 物品、状态和时间，关联发布者、分类和地点 |
| `claims`、`claim_events` | 一件招领物品对应多次申请，每个申请拥有处理历史 |
| `media` | 保存文件路径、类型、大小和 SHA-256。每条业务记录最多一张原图，物品照片另有缩略图 |
| `matches` | 成对保存寻物与招领线索并记录分数 |
| `notifications` | 保存用户消息和已读状态，相同业务事件按用户去重 |
| `login_throttles`、`operation_logs` | 记录登录失败窗口、登录结果和管理员账号启停 |
| `system_settings` | 保存匹配权重及阈值 |

1.2 的迁移 `e3c7a189ab04` 为认领新增 `handed_over` 状态。旧的待交接和已完成记录保持原状态及历史，待交接记录可继续走新流程。回退到旧客户端时，可保留升级后数据库的副本，并恢复升级前的备份。

1.2.1 的迁移 `c2e7c41a38b9` 新增 `items.occurred_date`。只选日期时接口返回该日和空的具体时间。原有的带时间记录保留原值。

1.3.0 把图片迁出到 `CAMPUS_MEDIA_DIR`。未配置时使用数据目录下的 `media`。旧图片按 SHA-256 保存，重复执行迁移会复用已有文件。降级到 1.2.1 时请从升级前备份恢复。

## 初始化与换库

独立服务及显式配置的桌面数据库由部署人员先运行迁移。空库启动时健康检查返回 HTTP 503。需要初始化管理员时，在运行迁移前设置 `CAMPUS_ADMIN_USERNAME` 和 `CAMPUS_ADMIN_PASSWORD`。正式环境使用持久化媒体目录，多台服务必须访问同一份文件。

在 `backend` 目录运行以下命令。

```powershell
.venv/Scripts/python.exe manage.py
.venv/Scripts/python.exe manage.py --revision add_example_column
```

第一条升级到当前版本并初始化必要数据。第二条根据修改后的模型生成待审迁移，请核对结构、约束及已有记录的转换方式后再执行升级。修改结构后，分别用空库和已有数据回归。

演示数据用于独立测试库。将 `CAMPUS_DEMO` 设为 `1`，再执行 `.venv/Scripts/python.exe manage.py --seed-demo`。正式库遗留的静态样图映射可用 `manage.py --clear-demo-photos` 清理，保留发布记录及上传照片。

2.0.2 的迁移 `f9a21cd7e541` 更新地点目录。停用的地点仍可在旧物品详情中显示。桌面演示库及通过上述命令准备的演示库会导入 17 条文档实例和 16 张样例图，日期在每条实例首次导入时生成。`items.demo_key` 避免重复导入，图片与用户上传的图片使用同一个媒体目录。正式库仅执行迁移时会更新地点目录。

## 匹配与检索

`system_settings` 中的 `match.base`、`match.title`、`match.location`、`match.time` 和 `match.threshold` 初始值为 30、35、25、10 和 70。每次发布或编辑物品时读取当前参数并重新计算该物品的线索。已存在的其他匹配在相关物品下次更新时采用新参数。

MySQL 8 对满足 ngram 最小词长的纯汉字关键词使用全文索引，再核对原文是否包含完整词。SQLite、混合词和短词仍使用文字包含查询。

## 备份与恢复

从仓库根目录运行 `scripts/backup.ps1`。先退出桌面应用或暂停正式服务的写入，并让脚本读取应用所在数据目录的配置。请同时保留数据库快照和随附的 `media` 目录。

```powershell
$env:CAMPUS_DATA_DIR = Join-Path $env:APPDATA 'CampusLostAndFound'
.\scripts\backup.ps1 -Destination 'E:/campus-backups/before-1.3.0'
```

SQLite 生成 `campus.sqlite3`。MySQL 生成 `database.sql`，并需要追加 `-MySqlOptions` 指定包含 `[client]` 登录凭据的本地配置文件。如果 `mysqldump.exe` 不在 PATH 中，再追加 `-MySqlDump` 指定其路径。报表版的备份包含存储过程和函数，备份账号需具备读取这些对象定义的权限。

恢复时先在隔离环境验证。SQLite 将快照和媒体目录复制到一个新数据目录。MySQL 创建一个新的 `utf8mb4` 数据库，用 MySQL 客户端导入 `database.sql`，并将 `CAMPUS_MEDIA_DIR` 指向恢复后的媒体目录。配置好目标后，按客户端版本执行迁移，检查健康接口、物品照片和认领证明，再安排切换。

## 数据库报表

报表迁移创建 `v_claim_activity`，关联认领、物品、地点和最近一次处理记录。MySQL 的工作台调用 `GetDashboardStats` 和 `GetUserActivityReport`，SQLite 用同一套指标返回等价结果。普通用户只使用大厅，工作人员可查看业务概览，账号活动只在管理员的用户管理页开放。

- 发布统计排除撤回记录，认领申请总数保留各状态。已审核通过率的分母包括已通过、已交还、已完成与已驳回，待审核和已取消不计入。分母为零时界面显示横线。
- 首次发布距今按 UTC 自然日计算，引用未来日期时按零天计算。账号暂无有效发布时返回空值。
- MySQL 过程和函数按调用者权限执行。迁移账号需有 `CREATE ROUTINE`、`ALTER ROUTINE`、`CREATE VIEW` 和所需的表权限。开启二进制日志且未信任函数创建者时，由数据库管理员按服务器策略执行迁移。应用进程只需要查询视图、执行指定过程和函数，以及已有的业务数据权限。[MySQL 存储程序与二进制日志](https://dev.mysql.com/doc/refman/8.0/en/stored-programs-logging.html)
- [只读报表角色示例](reporting-privileges.sql)列出了过程、函数、视图和底表所需的权限，可在隔离库验证授权和撤销。

```sql
CALL GetDashboardStats();
CALL GetUserActivityReport(1, UTC_DATE());
SELECT DaysPassed('2025-11-28 23:00:00', '2025-12-02');
SELECT GetUserFoundItemCount(1), GetUserLostItemCount(1), GetClaimApprovalRate();
SELECT * FROM v_claim_activity WHERE applicant_id = 1 ORDER BY claim_id DESC LIMIT 5;
```

## 业务数据库对象

MySQL 中，认领审批和收回由 `UpdateClaimStatus`、`CompleteHandover` 执行。应用持有事务，过程锁定同一件物品并处理竞争申请。六个触发器负责匹配、认领与撤回事件。编辑、发布审核和继续保管通过 `MatchLostAndFoundItems` 重新生成线索。SQLite 走等价的服务层流程。

`ArchiveOldItems` 仅标记无进行中认领的超期招领。`BulkNotifyUsers` 按活跃账号范围发送通知，以接收账号与事件键去重。管理员从业务入口运行变更。数据库实验的业务库入口提供固定的只读查询。

### 动手实验

桌面默认用临时 SQLite 运行样例。实验结束后样例数据随数据库释放，业务库只保留运行审计。匹配实验可改变招领分类，超期实验可改变保管天数。

要观察 MySQL 触发器及过程，在独立空库正常运行迁移，保持 `CAMPUS_DEMO=0` 且留空初始管理员配置。在该库执行下列 SQL，再配置 `CAMPUS_LAB_DATABASE_URL` 并重启服务。实验使用现有触发器和业务代码读取结果，最后回滚。服务会拒绝与业务库相同、未标记、未迁移或已有用户的实验库。

```sql
INSERT INTO system_settings (`key`, value) VALUES ('lab.sandbox', 1);
```

### 实体关系与字段归属

```mermaid
erDiagram
  DEPARTMENTS o|--o{ USERS : 分配
  USERS ||--o{ LOGIN_SESSIONS : 持有
  USERS ||--o{ ITEMS : 发布
  CATEGORIES ||--o{ ITEMS : 分类
  LOCATIONS ||--o{ ITEMS : 发生地点
  ITEMS ||--o{ CLAIMS : 认领
  USERS ||--o{ CLAIMS : 申请
  CLAIMS ||--o{ CLAIM_EVENTS : 历史
  ITEMS ||--o{ ITEM_EVENTS : 审核和处置
  ITEMS o|--o| MEDIA : 物品照片
  CLAIMS o|--o| MEDIA : 私有证明
  ITEMS ||--o{ MATCHES : 寻物或招领
  USERS ||--o{ NOTIFICATIONS : 接收
  USERS ||--o{ FAVORITES : 收藏
  ITEMS ||--o{ FAVORITES : 收藏目标
```

分类、地点、部门独立维护。物品与认领存储关联编号，报表通过 JOIN 取名称。寻物与招领共用 `items`，使用 `kind` 区分，`review_state`、`disposition` 与交接状态分别保存。媒体表强制只关联物品或认领，原图另存。历史表各自追加事件。匹配对、用户收藏和同一接收人的通知分别有唯一约束。账号停用和条目撤回保留关联记录。

| SQL 参考 | 内容 |
| --- | --- |
| [schema.sql](schema.sql) · [indexes.sql](indexes.sql) | MySQL 结构、字段、约束和 EXPLAIN 样例 |
| [triggers.sql](triggers.sql) · [procedures.sql](procedures.sql) · [functions.sql](functions.sql) | 数据对象定义 |
| [views.sql](views.sql) · [queries.sql](queries.sql) | 认领活动视图与三类预设查询 |
| [privileges.sql](privileges.sql) · [reporting-privileges.sql](reporting-privileges.sql) | 迁移、应用和只读报表角色 |
| [sample_data.sql](sample_data.sql) | 演示库的去重匹配样例 |

安装、更新和版本检查使用 Alembic。`export_sql.py` 可从已迁移的隔离 MySQL 库重新导出 SQL 定义。
