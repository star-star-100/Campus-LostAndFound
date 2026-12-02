# 拾回 · 校园失物招领

这是面向 Windows 的 1.3.0 审阅版。客户端自带 FastAPI 服务和一套 SQLite 演示库，默认配置下首次启动会创建 12 条物品记录和三类演示账号，可在离线环境运行。Vue 界面也可以通过浏览器访问独立启动的 FastAPI 服务。

## 安装与试用

复制或转发 `desktop/release/LostAndFound-Setup-1.3.0.exe` 即可分发。每台 Windows x64 电脑双击这个文件后会为当前用户安装。启动时会播放定位标记动画，再打开失物大厅。之后可从开始菜单或桌面快捷方式进入「拾回校园失物招领」。

安装包自带运行时。每台电脑默认拥有独立的本地数据库。已有版本覆盖安装前，请保存数据库和媒体备份。默认 SQLite 桌面版沿用当前用户的数据目录，在首次启动时升级表结构并迁出旧照片。[数据库维护说明](database/README.md)

本版为未签名的本地审阅包。自行打包后也可双击 `desktop/release/win-unpacked/CampusLostAndFound.exe` 免安装试用，运行时保留同目录的文件。

首次打开可以直接浏览公告。公告区右上角可切换卡片视图和列表视图。在右上角打开「登录」，选择任一快捷演示账号。三个账号的密码均为 `Campus123!`。

发布时在日历里选择发生日期。知道具体时间时，可以点击「添加具体时间（选填）」填写，例如 `14:30`。

| 账号 | 界面权限 |
| --- | --- |
| `student` | 发布、编辑和撤回本人信息，提交或取消认领，确认收回物品，查看匹配线索和通知 |
| `staff` | 工作台统计、审核认领、查看私有证明并登记实际交还 |
| `admin` | 工作人员权限、账号启停、操作日志查询和 CSV 导出 |

**快速体验归还流程**

1. 用普通用户登录，打开「我的认领」，可查看待审核的「校园卡及挂绳」。也可以在大厅打开「白色无线耳机」，提交一条新申请。
2. 从右上角个人资料退出后，用工作人员登录。在「工作人员工作台 → 认领审核」打开申请并通过审核。
3. 把状态筛选切换到「待交接」，打开同一条申请，完成现场交还后选择「登记已交还」。认领进入「待确认收回」。
4. 切回普通用户，在「我的认领」打开申请，选择「我已收到物品」。申请结案，物品更新为「已归还」。

## 数据位置与换库

桌面端默认保存到 `%APPDATA%\CampusLostAndFound`。数据库是同目录的 `campus.sqlite3`，图片在 `media` 目录，服务日志是 `service.log`。

换接 MySQL 8 时，先创建 `utf8mb4` 数据库，将 `backend/.env.example` 复制为数据目录内的 `.env` 并填写连接配置。部署人员在启动前执行迁移。服务账号只需应用运行所需的数据读写权限。[数据库维护说明](database/README.md)

```dotenv
CAMPUS_DATABASE_URL=mysql+pymysql://campus_app:URL_ENCODED_PASSWORD@127.0.0.1:3306/campus_lost_found?charset=utf8mb4
CAMPUS_DEMO=0
CAMPUS_ADMIN_USERNAME=campusadmin
CAMPUS_ADMIN_PASSWORD=REPLACE_WITH_A_LONG_PASSWORD
```

从源码仓库根目录执行以下命令，然后启动桌面应用。连接字符串中的密码使用 URL 百分号编码。首次迁移可按上述配置创建管理员和基础分类地点。

```powershell
$env:CAMPUS_DATA_DIR = Join-Path $env:APPDATA 'CampusLostAndFound'
backend/.venv/Scripts/python.exe backend/manage.py
```

多台客户端使用同一个 MySQL 时，也要通过 `CAMPUS_MEDIA_DIR` 指向同一可持久化的媒体目录。换库后从目标库读取数据，原 SQLite 数据及照片仍在原数据目录。跨库导入需单独进行。

## 开发与重新打包

准备 Node.js 24 x64 和 Python 3.14 x64。以下命令从仓库根目录执行。

```powershell
npm.cmd ci
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt -c backend/requirements-lock.txt
npm.cmd run build:desktop
```

有代码签名证书的发布环境可通过 `CSC_LINK`、`CSC_KEY_PASSWORD` 注入签名凭据，并用下列命令要求签名成功。首次下载是否触发提示还取决于发布者声誉和 Windows 策略。[Microsoft SmartScreen 说明](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)

```powershell
npm.cmd run build --workspace desktop -- --config.forceCodeSigning=true
```

FastAPI 独立启动时读取 `backend/.env`，SQLite 默认文件在 `storage/runtime/`。开发时先准备数据库，再分别启动后端与 Vite。

```powershell
backend/.venv/Scripts/python.exe backend/manage.py
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend --host 127.0.0.1 --port 8000
npm.cmd run dev:web
```

需要演示数据时，使用一个独立测试空库，将 `CAMPUS_DEMO` 设为 `1`，并把第一条命令改为 `backend/.venv/Scripts/python.exe backend/manage.py --seed-demo`。

网页开发入口为 [127.0.0.1:5173](http://127.0.0.1:5173)，API 契约在 [Swagger](http://127.0.0.1:8000/docs)。运行 `npm.cmd run dev:desktop` 可用桌面窗口加载同一个 Vite 开发服务。`npm.cmd run build:web` 生成静态资源，重新启动 FastAPI 后可从同一端口访问 Vue 应用。

| 修改范围 | 入口 |
| --- | --- |
| 大厅、工作台、表单与主题 | [frontend/src](frontend/src) |
| 账号、物品、认领接口 | [accounts.py](backend/app/accounts.py)、[board.py](backend/app/board.py)、[claims.py](backend/app/claims.py) |
| 匹配、通知和认领事务 | [services.py](backend/app/services.py) |
| 数据模型与演示数据 | [models.py](backend/app/models.py)、[seed.py](backend/app/seed.py) |
| 数据库迁移 | [backend/migrations](backend/migrations)、[数据库维护说明](database/README.md) |
| Windows 打包、服务与启动动画 | [desktop](desktop)、[启动界面](desktop/startup)、[总体架构](docs/architecture.md) |

回归测试在 `backend` 目录执行 `.venv/Scripts/python.exe -m unittest discover -s tests -v`。默认使用临时 SQLite，设置 `CAMPUS_TEST_MYSQL_URL` 可在 **独立测试库** 上运行同一套测试。在仓库根目录运行 `npm.cmd test --workspace frontend` 验证登录表单与认领操作权限。

## 开发流程参考

[开发进度](docs/progress.md)记录各版本功能、验证结果和下一验收点。

[独立客户端开发流程](docs/01-desktop-workflow.md)和[网页端开发流程](docs/02-web-workflow.md)保留了后续规划。V1 的数据库实现范围见[数据库维护说明](database/README.md)，V1 的功能清单、与需求文档的偏差及已知不足见[版本评审](docs/v1.0-review.md)，待修的缺陷与未实现项按严重度记录在[已知问题清单](docs/known-issues.md)。
