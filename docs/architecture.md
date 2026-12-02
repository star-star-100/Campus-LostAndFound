# 总体架构

Electron 主进程仅负责桌面能力，Vue 渲染层与 Web 使用共用业务组件；FastAPI 负责认证、权限、数据校验和业务逻辑；MySQL 存储结构化数据，文件单独存储。两端不直接连接数据库。

后端计划引入 SQLAlchemy / PyMySQL / Alembic，前端按需要引入 Vue Router、Pinia、Axios、Element Plus、ECharts。桌面端未来通过受限 preload/IPC 提供必要系统功能，保持 contextIsolation、sandbox 与禁用 nodeIntegration。Web 使用安全会话与 HTTPS，桌面凭据使用操作系统安全存储。

参考仓库：https://github.com/RookieDevp24/Campus-Lost-and-Found-Management-System 。借鉴触发器、存储过程、数据库函数、高级 SQL 与权限管理设计，不直接复制源码。依赖版本为初始候选；实际安装时核验受支持版本、锁文件及安全公告。
