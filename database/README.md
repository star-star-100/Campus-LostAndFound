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

演示数据只在独立测试空库使用。将 `CAMPUS_DEMO` 设为 `1`，再执行 `.venv/Scripts/python.exe manage.py --seed-demo`。正式库遗留的静态样图映射可用 `manage.py --clear-demo-photos` 清理，保留发布记录及上传照片。

## 匹配与检索

`system_settings` 中的 `match.base`、`match.title`、`match.location`、`match.time` 和 `match.threshold` 初始值为 30、35、25、10 和 70。每次发布或编辑物品时读取当前参数并重新计算该物品的线索。已存在的其他匹配在相关物品下次更新时采用新参数。

MySQL 8 对满足 ngram 最小词长的纯汉字关键词使用全文索引，再核对原文是否包含完整词。SQLite、混合词和短词仍使用文字包含查询。

## 备份与恢复

从仓库根目录运行 `scripts/backup.ps1`。先退出桌面应用或暂停正式服务的写入，并让脚本读取应用所在数据目录的配置。请同时保留数据库快照和随附的 `media` 目录。

```powershell
$env:CAMPUS_DATA_DIR = Join-Path $env:APPDATA 'CampusLostAndFound'
.\scripts\backup.ps1 -Destination 'E:/campus-backups/before-1.3.0'
```

SQLite 生成 `campus.sqlite3`。MySQL 生成 `database.sql`，并需要追加 `-MySqlOptions` 指定包含 `[client]` 登录凭据的本地配置文件。如果 `mysqldump.exe` 不在 PATH 中，再追加 `-MySqlDump` 指定其路径。

恢复时先在隔离环境验证。SQLite 将快照和媒体目录复制到一个新数据目录。MySQL 创建一个新的 `utf8mb4` 数据库，用 MySQL 客户端导入 `database.sql`，并将 `CAMPUS_MEDIA_DIR` 指向恢复后的媒体目录。配置好目标后，按客户端版本执行迁移，检查健康接口、物品照片和认领证明，再安排切换。

V1 通过服务层实现匹配、通知和认领事务。流程文档中的 MySQL 触发器、存储过程、函数和数据库实验中心留在后续版本规划。
