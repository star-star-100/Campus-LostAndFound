# Campus-LostAndFound

Campus Lost and Found Management System based on Electron, Vue 3, FastAPI and MySQL.

校园失物招领管理系统：独立桌面客户端与网页端共用 Vue 业务界面、FastAPI 后端和 MySQL 数据库。

## 当前状态

**V0.2（阶段 01–02 完成）**：需求与业务规则已确认；Monorepo 骨架可运行；后端接入 MySQL 与 Alembic 迁移；前端可构建并被 Electron 加载。正式业务接口（认证、物品、认领）尚未实现。

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| 01 | 需求、角色权限、业务流程图 | ✅ `docs/requirements.md` |
| 02 | 开发环境与项目骨架 | ✅ 可启动、可构建、可打包 |
| 03 | 数据库（P0 业务表、触发器/过程/函数） | ⬜ |
| 04 | FastAPI 业务接口 | ⬜ |
| 05–06 | 桌面 UI 与共用 Vue 业务功能 | ⬜ |
| 07 | Electron 安全加固与桌面能力 | 🔶 主进程/preload 已完成 |
| 08 | 数据库实验与管理中心 | ⬜ |
| 09–10 | 系统测试、打包与交付 | ⬜ |

## 项目结构

```text
Campus-LostAndFound/
├── frontend/          # Vue 3 + Vite 共用界面（Web/桌面）
│   └── src/{api,components,layouts,platform,router,stores,utils,views}
├── desktop/           # Electron 主进程、preload、打包配置、图标
├── backend/           # FastAPI 后端（api → services → repositories → models）
│   ├── app/
│   └── migrations/    # Alembic 版本化迁移
├── database/          # SQL 参考、开发库初始化、演示数据、备份目录
├── storage/           # 本地文件存储（真实上传文件不得提交）
├── deploy/            # 部署方案
├── prototype/         # 并行演示线：独立可跑的交互原型（SQLite + 单页 Vue，端口 8001/5174）
└── docs/              # 架构与开发流程
```

## 环境要求

- Git
- Node.js LTS（本项目在 Node 24 上验证）与 npm
- Python 3.11+（本项目在 3.14 上验证）
- MySQL 8.x（服务名通常为 `MySQL80`）

## 本地启动

### 1. 安装前端与桌面依赖（npm workspaces，在根目录执行一次）

```bash
git clone https://github.com/star-star-100/Campus-LostAndFound.git
cd Campus-LostAndFound
npm install
```

### 2. 初始化数据库

用 root 执行建库脚本（只建库和应用账号，不建表）：

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p --default-character-set=utf8mb4 -e "source database/dev_bootstrap.sql"
```

### 3. 启动后端

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt

cp .env.example .env       # Windows: copy .env.example .env
alembic upgrade head       # 建表
```

导入演示数据并启动：

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u app_campus -pCampus_Dev_2026 campus_lostfound -e "source database/sample_data.sql"
python -m uvicorn app.main:app --reload --port 8000
```

- 健康检查 <http://127.0.0.1:8000/api/health>（含数据库连通状态）
- Swagger 文档 <http://127.0.0.1:8000/docs>

### 4. 启动网页/桌面开发模式（根目录）

```bash
npm run dev:web        # 浏览器 http://127.0.0.1:5173
npm run dev:desktop    # 另开终端；Electron 加载 5173
```

### 5. 构建

```bash
npm run build:web      # 产物 frontend/dist
npm run build:desktop  # 先构建 Web，再用 electron-builder 打 Windows 安装包
```

安装包输出到 `desktop/release/LostAndFound-Setup-<version>.exe`；调试用的解包目录在 `desktop/release/win-unpacked/`。

## 开发文档

- [总体架构](docs/architecture.md)
- [需求说明书（角色权限、状态机、失败分支）](docs/requirements.md)
- [独立客户端开发流程](docs/01-desktop-workflow.md)
- [网页端开发流程](docs/02-web-workflow.md)
- [数据库规划](database/README.md)
- [交互原型（并行演示线）](prototype/README.md)

技术参考：[RookieDevp24/Campus-Lost-and-Found-Management-System](https://github.com/RookieDevp24/Campus-Lost-and-Found-Management-System)。只借鉴设计思路；未复制第三方源代码，复用前需核验许可证。

## 安全约定

- 请勿提交真实密码、密钥、数据库备份、用户照片或认领证明（见 `.gitignore`）。
- 桌面端保持 `contextIsolation: true`、`sandbox: true`、`nodeIntegration: false`，IPC 仅开放固定通道并校验调用来源。
- 图片与认领证明走受控接口，不暴露 `storage/` 静态目录。
- 正式上线前必须完成权限、安全和并发测试。
