# 拾物

拾物是校园失物招领应用，提供 Windows 桌面版和网页版。本仓库对应 `2.0.6-preview.3` 的 `preview3-navigation-tuned` 发布目录。

## Windows 桌面版

打开应用后，点击云图上的「登录」。首次使用可以注册并选择头像。默认离线模式会准备本机 SQLite 演示库，可用 `student`、`staff` 或 `admin` 体验不同角色，演示密码均为 `Campus123!`。正式部署使用学校服务的账号。

构建需要 Node.js 24 x64 和 Python 3.14 x64。在仓库根目录运行以下命令。

```powershell
npm.cmd ci
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt -c backend/requirements-lock.txt
npm.cmd run build:desktop
```

安装程序生成到 `desktop/release/LostAndFound-Setup-2.0.6-preview.3.exe`。也可以运行 `desktop/release/win-unpacked/CampusLostAndFound.exe`，并保留同目录文件。

桌面开屏、登录和注册的可编辑源码在 [desktop/startup](desktop/startup)。[desktop/renderer](desktop/renderer) 保存此发布版实际使用的大厅页面、WebGL 地球和依赖资源，Windows 打包直接使用该目录。

## 网页版与本机开发

安装开发依赖后，运行 `npm.cmd run start:web` 启动 [本机网页](http://127.0.0.1:8088)。演示数据和照片保存在 `storage/web-demo/`。学校统一部署见 [部署说明](deploy/README.md)。

开发时，从仓库根目录准备数据库并启动 FastAPI。

```powershell
backend/.venv/Scripts/python.exe backend/manage.py
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

开发桌面窗口时，在两个终端分别运行 `npm.cmd run dev:desktop:renderer` 和 `npm.cmd run dev:desktop`。开发网页版时运行 `npm.cmd run dev:web`。

## 仓库目录

| 目录 | 用途 |
| --- | --- |
| [desktop](desktop) | Electron 主进程、开屏、登录与注册、桌面渲染资源、Windows 打包 |
| [frontend](frontend) | 网页端 Vue 源码与前端测试 |
| [backend](backend) | FastAPI 接口、数据库迁移与后端测试 |
| [database](database) | 数据库维护说明、MySQL 对象和备份流程 |
| [deploy](deploy) | 学校服务部署配置 |
| [docs](docs) | 用户手册、系统架构和 API 说明 |

桌面数据保存在 `%APPDATA%\CampusLostAndFound`，包括 SQLite 数据库、媒体与头像。连接学校服务及角色操作见 [用户手册](docs/user-guide.md)，数据维护见 [数据库说明](database/README.md)。

运行 `npm.cmd test --workspace frontend` 验证前端。后端在 `backend` 目录运行 `.venv/Scripts/python.exe -m unittest discover -s tests -v`。
