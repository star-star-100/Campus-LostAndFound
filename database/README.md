# V1 数据库维护

版本化建表脚本在 [backend/migrations](../backend/migrations)。V1 使用统一的 `items` 表，`kind` 区分寻物和招领。初始迁移创建 10 张业务及会话表，Alembic 另外维护版本表。

| 表 | 用途与关联 |
| --- | --- |
| `users`、`login_sessions` | 用户、角色和登录会话。停用用户时撤销会话并保留业务历史 |
| `categories`、`locations` | 分类与地点词表，一条词表记录可用于多个物品 |
| `items` | 物品、状态和时间，关联发布者、分类和地点 |
| `claims`、`claim_events` | 一件招领物品对应多次申请，每个申请拥有处理历史 |
| `media` | 关联物品或认领申请，保存重新编码的照片。每条业务记录最多一张 |
| `matches` | 成对保存寻物与招领线索并记录分数 |
| `notifications` | 保存用户消息和已读状态，相同业务事件按用户去重 |

在非空库升级前备份。SQLite 建议关闭应用后用 SQLite 备份工具创建一致性快照。MySQL 可使用现有运维备份工具，资料照片包含在数据库备份内。

1.2 的迁移 `e3c7a189ab04` 为认领新增 `handed_over` 状态。旧的待交接和已完成记录保持原状态及历史，待交接记录可继续走新流程。回退到旧客户端时，可保留升级后数据库的副本，并恢复升级前的备份。

后端从配置读取连接。连接到用于开发的数据库后，在 `backend` 目录运行以下命令。

```powershell
.venv/Scripts/python.exe manage.py
.venv/Scripts/python.exe manage.py --revision add_example_column
```

第一条升级到当前版本并初始化必要数据。第二条根据修改后的模型生成待审迁移，请核对结构、约束及已有记录的转换方式后再执行升级。修改结构后，分别用空库和已有数据回归。

V1 通过服务层实现匹配、通知和认领事务。流程文档中的 MySQL 触发器、存储过程、函数和数据库实验中心留在后续版本规划。
