# Campus-LostAndFound

Campus Lost and Found Management System based on Electron, Vue 3, FastAPI and MySQL.

校园失物招领管理系统：独立桌面客户端与网页端共用 Vue 业务界面、FastAPI 后端和 MySQL 数据库。

## 当前状态

项目初始化（V0.1）。已建立目录、最小前后端启动骨架及开发任务文档；尚未实现正式业务、数据库表、认证或部署。依赖尚未在实际环境安装验证。

## 项目结构

- `frontend/`：Vue 3 + Vite 共用界面（Web/桌面）。
- `desktop/`：Electron 主进程与打包配置。
- `backend/`：FastAPI 后端。
- `database/`：MySQL 设计、迁移与高级 SQL 规划。
- `storage/`：本地文件存储（真实上传文件不得提交）。
- `deploy/`：部署方案。
- `docs/`：架构及开发流程。

## 本地启动（初始化阶段）

安装 Git、受支持的 Node.js LTS、Python 3.11+；正式数据库阶段另需 MySQL 8.x。

在仓库根目录执行：

```bash
git clone https://github.com/star-star-100/Campus-LostAndFound.git
cd Campus-LostAndFound
npm install
npm run dev:web
```

另开终端，在根目录执行 `npm run dev:desktop`（先启动 Web 开发服务）。

后端另开终端：

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

浏览器访问 http://localhost:5173；后端健康检查 http://127.0.0.1:8000/api/health；Swagger 文档 http://127.0.0.1:8000/docs。当前健康检查仅证明后端运行，不代表数据库连接成功。

`npm run build:web` 构建网页；Windows 环境下可尝试 `npm run build:desktop` 生成测试安装包（尚未实际验证）。

## 开发文档

- [总体架构](docs/architecture.md)
- [独立客户端开发流程](docs/01-desktop-workflow.md)
- [网页端开发流程](docs/02-web-workflow.md)
- [待确认需求](docs/requirements.md)
- [数据库规划](database/README.md)

技术参考：[RookieDevp24/Campus-Lost-and-Found-Management-System](https://github.com/RookieDevp24/Campus-Lost-and-Found-Management-System)。只借鉴设计思路；未复制第三方源代码，复用前需核验许可证。

请勿提交真实密码、密钥、数据库备份、用户照片或认领证明。正式上线前必须完成权限、安全和并发测试。
