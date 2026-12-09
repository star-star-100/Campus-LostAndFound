# 共用 API

正式部署从 HTTPS 站点使用 `/api/` 前缀。FastAPI 开发服务的接口契约可在 `/docs` 或 `/openapi.json` 查看；随包含本地访问限制的桌面服务关闭公开文档页。前端保持同源 Cookie，会话支持撤销和续期。

| 路径 | 方法 | 使用范围 |
| --- | --- | --- |
| `/api/auth/register`、`/api/auth/login`、`/api/auth/logout` | POST | 注册、登录、退出 |
| `/api/auth/me`、`/api/users/me` | GET、PATCH | 读取会话、修改个人资料 |
| `/api/items`、`/api/items/{id}` | GET、POST、PATCH、DELETE | 统一寻物与招领，`kind=lost/found` 筛选，上传使用 multipart 的 `data` 与可选 `photo` |
| `/api/items/{id}/photo` | GET | 按发布可见性读取原图，加 `size=thumbnail` 读取缩略图 |
| `/api/items/{id}/favorite` | GET、PUT、DELETE | 当前账号收藏状态，列表使用 `/api/items?favorites=true` |
| `/api/claims`、`/api/claims/{id}` | POST、GET | 提交和查看认领，列表用 `/api/claims/mine` |
| `/api/claims/{id}/evidence` | GET | 申请人和工作人员读取私有证明 |
| `/api/claims/{id}/{action}` | POST | 工作人员通过、驳回、登记交还。申请人取消或确认收回 |
| `/api/catalog`、`/api/categories`、`/api/locations`、`/api/departments` | GET | 业务字典 |
| `/api/matches`、`/api/notifications` | GET | 本人线索与通知 |
| `/api/notifications/{id}/read`、`/api/notifications/read-all` | PATCH | 本人单条或批量已读 |
| `/api/notifications/live` | WebSocket | 当前账号的未读数与最新未读编号 |
| `/api/admin/items`、`/api/admin/items/{id}/history` | GET | 工作人员查询待审核或待处置队列与历史 |
| `/api/admin/items/{id}/{action}` | POST | 工作人员通过、驳回、继续保管、归档、处置、捐赠 |
| `/api/admin/dashboard`、`/api/admin/claims` | GET | 工作人员统计与审核队列 |
| `/api/admin/users`、`/api/admin/audit` | GET | 管理员查询账号与审计 |
| `/api/admin/users/{id}/affiliation` | PATCH | 管理员配置应用角色、校园身份和部门 |
| `/api/admin/vocabulary/{kind}`、`/api/admin/vocabulary/{kind}/{id}` | POST、PATCH | 管理员新增、修改基础词条 |
| `/api/admin/broadcast` | POST | 管理员按范围发送系统通知，使用 UUID 作为重试编号 |
| `/api/admin/db/{section}`、`/api/admin/queries/{name}` | GET | 管理员查询数据库定义、授权摘要和固定模板 |
| `/api/admin/db/experiments/{experiment}` | POST | 管理员在隔离样例库运行匹配、交接或超期筛选，查看实际结果 |
| `/api/admin/db/procedures/{name}/execute` | POST | 仅支持两个只读报表过程，结果留审计记录 |

列表采用页面分页或 `before` 游标。日期可用 `occurred_date`，指定具体时间用带时区的 `occurred_at`。上传图片大小上限为 3 MB。

未登录返回 401，无权限返回 403，不可见资源返回 404，状态或重复冲突返回 409，参数错误返回 422，登录限流返回 429。
