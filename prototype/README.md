# prototype/ · 交互原型（并行演示线）

这里是一套**独立可运行的完整演示**：一个后端 + 一个单页 Vue 界面，覆盖"发布 → 认领 → 审核 → 交接 → 失主确认"闭环，并附带并发审核的自动化用例。

它**不是**主线应用。主线在 `frontend/`、`backend/`、`desktop/`，走 Vue Router + Element Plus + SQLAlchemy + Alembic + MySQL 的正式路径。这条原型线保留它的用处：

- 作为**界面与交互的参考物**：主线的页面可以照它的布局和文案实现；
- 作为**业务规则的活文档**：`docs/requirements.md` 里"审核通过 ≠ 结案、由失主本人确认归还"的规则，可以直接在原型里点出来；
- 作为**并发行为的验证器**：`tests/test_demo.py` 里的两个并发/越权用例，后续主线可以用同样的场景重写为 API 测试。

## 端口约定

| 服务 | 端口 | 说明 |
| --- | --- | --- |
| 原型后端 | 8001 | 默认 SQLite，零配置即可跑 |
| 原型前端 | 5174 | `/api` 代理到 8001 |
| 主线后端 | 8000 | 需要 MySQL |
| 主线前端 | 5173 | |

## 启动原型

### 后端（默认 SQLite，无需 MySQL）

```powershell
cd prototype/backend
# 复用主线虚拟环境即可，原型只用标准库 + 可选 pymysql
..\..\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001
```

数据落在 `%LOCALAPPDATA%\CampusLostFound\demo-v1.sqlite3`，首次启动自动建表并写入演示数据（含 3 个虚构身份：失主 / 管理人员 / 拾主）。

切换到 MySQL：

```powershell
$env:CAMPUS_DATABASE_URL = "mysql+pymysql://app_campus:Campus_Dev_2026@127.0.0.1:3306/campus_lostfound"
$env:CAMPUS_DEMO_SEED = "1"
..\..\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001
```

> 注意：原型会在自己管理的表里建表；如果指向主线正在使用的 `campus_lostfound` 库，请改用独立库名（例如 `campus_prototype`），避免和 Alembic 迁移互相干扰。

### 前端

```powershell
cd prototype/frontend
npm install
npm run dev        # http://127.0.0.1:5174
```

### 跑用例

```powershell
cd prototype/backend
..\..\backend\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

当前 3 个用例全部通过：

- `test_handover`：只有失主能确认收回；工作人员和拾主调用确认都会被拒；重复登录后状态为 `returned`
- `test_concurrent_approval`：两名工作人员并发审核，只允许一条通过
- `test_reject_cancel_withdraw`：驳回、取消、撤回的边界

## 结构

```text
prototype/
├── backend/
│   ├── app/{main,api,service,store}.py   # 手写分发 + 原生 SQL，SQLite/MySQL 双支持
│   └── tests/test_demo.py
└── frontend/
    ├── index.html
    └── src/{App.vue,desk.js,screen.html,style.css,main.js}
```

## 与主线的差异（决定它只做参考）

| 维度 | 原型 | 主线 |
| --- | --- | --- |
| 接口契约 | 手写 `Api.handle` 分发，无 OpenAPI | FastAPI 路由 + Pydantic，OpenAPI 自动生成 |
| 数据访问 | 原生 SQL，代码内建表 | SQLAlchemy 2 + Alembic 版本化迁移 |
| 数据库 | SQLite 可跑，MySQL 需手写建表 | MySQL + 迁移，触发器/存储过程/函数 |
| 前端 | 单文件 App.vue，原生 HTML/CSS | Vue Router + Element Plus + Pinia，按页面拆分 |
| 桌面端 | 无 | Electron 主进程/preload/NSIS 打包 |
