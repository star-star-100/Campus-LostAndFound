# 总体架构

Electron 主进程仅负责桌面能力，Vue 渲染层与 Web 使用共用业务组件；FastAPI 负责认证、权限、数据校验和业务逻辑；MySQL 存储结构化数据，文件单独存储。**两端不直接连接数据库**，所有数据访问都经过 REST API。

## 1. 运行拓扑

```
┌───────────────────────────┐        ┌───────────────────────────┐
│  Electron 客户端（Windows）│        │  浏览器（Web 端）          │
│  main + preload + Vue dist │        │  Nginx 托管 Vue dist       │
└────────────┬──────────────┘        └────────────┬──────────────┘
             │  HTTPS / REST（Hash 路由）           │ History 路由 + Cookie
             └──────────────────┬──────────────────┘
                                ▼
                     FastAPI（uvicorn, :8000）
                  认证 · 权限 · 业务 · 文件受控读取
                                │
                  ┌─────────────┴──────────────┐
                  ▼                            ▼
            MySQL 8（InnoDB）            文件存储 storage/
```

## 2. 端口与地址约定

| 服务 | 开发地址 | 说明 |
| --- | --- | --- |
| FastAPI | `http://127.0.0.1:8000` | OpenAPI 文档 `/docs` |
| Vite 开发服务器 | `http://127.0.0.1:5173` | 桌面 dev 模式加载此地址；`/api` 反向代理到 8000 |
| Electron | — | 生产加载安装包内 `resources/frontend/index.html`，Hash 路由 |
| MySQL | `127.0.0.1:3306` | 库名 `campus_lostfound` |

**API 基址策略**：开发期前端用相对路径 `/api`，由 Vite 代理转发（同源，无 CORS）；桌面打包后页面是 `file://`，`frontend/src/api/http.js` 自动切换为 `http://127.0.0.1:8000`，后端需把 `null` 源加入 CORS 白名单。

## 3. 目录职责

| 目录 | 职责 |
| --- | --- |
| `frontend/` | Vue 3 共用应用：页面、组件、Pinia、Axios、平台适配层 |
| `frontend/src/platform/` | 平台差异的唯一收口点（认证存储、导航、文件选择、通知） |
| `desktop/` | Electron 主进程、preload 桥、electron-builder 配置 |
| `backend/` | FastAPI：api 路由层 → services 业务层 → repositories 数据层 → models |
| `backend/migrations/` | Alembic 版本化迁移，部署变更的唯一入口 |
| `database/` | 与迁移对应的 SQL 参考、演示数据、备份目录（忽略提交） |
| `storage/` | 运行时文件存储，按可见性分区（`evidence/` 为私有） |

## 4. 分层约定

- `api/`：只做参数接收、鉴权依赖、调用 service、返回 schema，不写 SQL。
- `services/`：事务边界、状态机校验、跨表协作。
- `repositories/`：SQLAlchemy 查询封装。
- `schemas/`：Pydantic 请求/响应模型，与 OpenAPI 契约一一对应。
- 状态迁移只在 `services/` 内实现，供 REST 接口与后台任务共同调用。

## 5. 双端差异收口

| 关注点 | 桌面 | Web | 收口位置 |
| --- | --- | --- | --- |
| 路由模式 | Hash | History | `router/index.js` 依据 `import.meta.env.VITE_TARGET` |
| 会话存储 | 主进程系统安全存储 | HttpOnly Cookie | `platform/auth.js` |
| 文件选择 | IPC 打开对话框 | `<input type=file>` | `platform/file.js` |
| 外链 | 系统浏览器打开 | `window.open` | `platform/link.js` |
| API 基址 | `file://` → 绝对地址 | 同源 `/api` | `api/http.js` |

## 6. 依赖与许可

参考仓库：<https://github.com/RookieDevp24/Campus-Lost-and-Found-Management-System>。只借鉴触发器、存储过程、数据库函数、高级 SQL 与权限管理**设计思路**，不复制其源码；若需复用片段，先核验许可证。

依赖版本为安装时核验的当前受支持版本，以各 `package.json` / `requirements.txt` 与锁文件为准。
