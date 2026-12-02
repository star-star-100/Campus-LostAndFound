# 独立客户端开发流程

目标：Windows 可安装 Electron 客户端；后续可扩展 macOS。共用 Vue、FastAPI、MySQL。P0 核心，P1 数据库专业功能，P2 扩展。需求未定，以下为规划。

## 1. 需求与原型（P0）
- [ ] 确定普通用户、工作人员、管理员角色与权限。
- [ ] 明确发布、搜索、认领、审核、交接、撤回状态及异常规则。
- [ ] 设计登录、首页、物品列表、详情、发布、认领、个人中心、管理员页面。
- [ ] 确认最终字段和验收条件。

## 2. 环境与数据库（P0）
- [ ] 安装 Node.js LTS、Python、MySQL、Git、DBeaver。
- [ ] 启动 Vue、Electron、FastAPI 骨架，验证接口。
- [ ] 设计 ER 图、主外键、唯一约束、索引与迁移。
- [ ] 建立用户、分类、地点、寻物、招领、认领、图片、通知等核心表，准备模拟数据。
- [ ] 使用 SQLAlchemy、PyMySQL、Alembic 接入数据库并测试 CRUD。

## 3. 后端及共用界面（P0）
- [ ] 注册、登录、注销、密码哈希、角色和资源权限。
- [ ] 寻物/招领发布、查询、编辑、撤回、图片上传、筛选分页。
- [ ] 认领证明、提交申请、审核拒绝、撤回、交接完成。
- [ ] 认领审批事务及行锁，防止重复批准。
- [ ] Vue Router、Pinia、Axios、Element Plus；客户端导航、表单、列表、个人中心和管理员界面。
- [ ] 规范 API：/api/auth、/api/lost、/api/found、/api/claims、/api/notifications、/api/admin；具体参数待设计。

## 4. 数据库高级功能（P1）
- [ ] 6 个候选触发器：寻物匹配、招领匹配、新认领通知、状态通知、寻物撤回审计、招领撤回审计。
- [ ] 7 个候选存储过程：UpdateClaimStatus、CompleteHandover、MatchLostAndFoundItems、ArchiveOldItems、GetUserActivityReport、BulkNotifyUsers、GetDashboardStats。
- [ ] 4 个候选函数：DaysPassed、GetUserFoundItemCount、GetUserLostItemCount、GetClaimApprovalRate。
- [ ] 视图、JOIN、子查询、GROUP BY、索引及 EXPLAIN；最小权限 GRANT/REVOKE。
- [ ] 实现分类、名称、地点、时间、特征规则匹配；生成去重通知。
- [ ] 管理中心展示数据库对象、预设查询结果和 ECharts 图表；仅白名单过程可执行，禁止任意 SQL。
- [ ] 定时归档及经授权的超期物品处置（P2）。

## 5. Electron 专属开发
- [ ] 配置主进程、窗口尺寸、图标、开发/生产构建入口。
- [ ] 按需创建 preload 与受限 IPC；禁用 nodeIntegration、启用 contextIsolation 和 sandbox。
- [ ] 配置本地文件选择、拖拽、凭据保护、服务地址和网络异常。
- [ ] 系统托盘、桌面通知、自动更新（P2）。
- [ ] electron-builder 生成 Windows 安装包。

## 6. 测试与交付
- [ ] 单元/API/数据库测试；并发审批只允许一人成功，失败完整回滚。
- [ ] 验证触发器、过程、函数及统计准确性；测试越权、注入、恶意文件。
- [ ] 测试断网、重连、窗口尺寸、安装及卸载。
- [ ] 输出 EXE、源代码、SQL 迁移、ER 图、接口、测试与使用文档。

验收：客户端可独立启动、连接统一服务并完成发布→查询→认领→审核→交接闭环；基础功能不依赖网页浏览器窗口。数据库高级功能按 P1 逐项验证。安装包不内置数据库密钥。
