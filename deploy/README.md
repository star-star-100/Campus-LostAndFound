# 统一服务部署

`npm run build:web` 输出 `frontend/dist-web/`，Docker 构建将这份网页交给 Nginx。Nginx 提供 History 路由回退，同一域名下的 FastAPI 负责图片、账户和业务操作。本机演示可在仓库根目录运行 `npm run start:web`。 [本机试用说明](../README.md#网页版本机试用)

开发环境运行 Vue（5173）和 FastAPI（8000），可以接入本地 MySQL 8。部署时先配置数据库与持久化媒体目录，用有迁移权限的账号运行 `backend/manage.py`，再启动使用运行权限的后端进程。首次部署及升级后检查 `/api/health` 和启动日志中的数据库类型、演示开关和迁移版本。[数据库维护说明](../database/README.md)

## 使用托管平台的固定网址

单容器方案把 Vue 网页和 FastAPI 放在同一个 HTTPS 地址下。首次启动自动建立 SQLite 空库，初始化物品分类和地点，发布默认需要审核。数据库和用户上传图片保存在 `/var/data` 的持久化磁盘。上线库从空白开始，本机记录和照片留在原有环境。

以 Render 为例，待上线代码进入部署分支后，在 Render 控制台新建 Blueprint，选择该分支和项目的 [render.yaml](../render.yaml)。在首次创建服务时填写 `CAMPUS_ADMIN_USERNAME` 和 `CAMPUS_ADMIN_PASSWORD`，服务上线后即可通过平台的 `onrender.com` 子域名访问。配置中的 Starter 实例和持久化磁盘为付费资源，创建前在平台核对费用。[Render Web Service](https://render.com/docs/web-services) · [Render 持久化磁盘](https://render.com/docs/disks)

通用容器入口为 [hosted.Dockerfile](hosted.Dockerfile)，构建上下文为仓库根目录。服务读取平台注入的 `PORT`，默认使用 8000。自建代理时将应用端口留在内网，并通过 `FORWARDED_ALLOW_IPS` 信任实际代理的地址。Render 配置由平台入口提供 HTTPS，应用需要识别转发的原始协议。

部署完成后，从外网访问 `/api/health`，确认 `demo` 为 `false` 且数据库已就绪。在电脑和手机上分别打开网站，检查登录、图片上传、发布审核、通知，以及直接刷新列表地址。用测试记录确认重启后账号、记录和图片仍能读取。需要备份时暂停写入，在挂载磁盘的服务实例内运行 `python backup.py /var/data/backups/<备份名称>`，再将生成的备份复制到独立存储。

## 自建 HTTPS 和 MySQL

将 [配置模板](.env.example) 复制为 `deploy/.env`，填写学校域名、服务数据库账号、数据库初始密码与 TLS 文件目录。TLS 目录中使用 `fullchain.pem` 和 `privkey.pem`。测试和生产使用独立数据库、媒体卷与配置。

```sh
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d mysql
```

由数据库管理员建立迁移、应用和备份账号，使用 [基础权限模板](../database/privileges.sql) 和 [只读统计角色](../database/reporting-privileges.sql)。应用账号负责读写业务数据、执行固定过程和读取视图。迁移账号负责创建数据库对象。启用二进制日志时按 MySQL 的权限策略准备函数和触发器。

在部署终端载入私有的迁移连接串和初始管理员配置，再运行版本迁移。

```sh
docker compose --env-file deploy/.env -f deploy/docker-compose.yml run --rm \
  -e CAMPUS_DATABASE_URL="$CAMPUS_MIGRATION_DATABASE_URL" \
  -e CAMPUS_ADMIN_USERNAME -e CAMPUS_ADMIN_PASSWORD api python manage.py
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
```

检查 `https://<学校域名>/api/health` 返回 200，并用浏览器按 [用户手册](../docs/user-guide.md) 验证登录、认领和媒体访问。Web 使用 History 路由，Nginx 把 `/api/` 和 WebSocket 升级请求转发给 FastAPI。浏览器与配置该 HTTPS 根地址的 Windows 桌面版共用数据。MySQL 和 FastAPI 均使用容器内网，发布端口由 Nginx 提供。

## 超期任务

由学校确认保管期限后，在一台部署主机填写 `/etc/campus/archive.env` 中的 `CAMPUS_RETENTION_DAYS`，按实际安装目录调整 [服务文件](campus-archive.service)，启用 [定时器](campus-archive.timer)。任务仅把符合条件的物品移到待处置，结果由工作人员登记。重复运行会保留原有状态和记录。

## 备份和回退

在备份计划中先暂停应用写入，再保存 MySQL 的表、视图、触发器、过程和函数，同时保存媒体卷。使用 [备份与恢复步骤](../database/README.md#备份与恢复) 在独立库演练后再安排切换。运行环境使用新版本前，保留上一版本的安装包、服务镜像和配置副本。需要回到旧版时恢复升级前的数据库与媒体。

自动备份可用 [服务文件](campus-backup.service) 与 [定时器](campus-backup.timer)。在可访问数据库和媒体目录的备份主机上配置 `CAMPUS_DATA_DIR`、`CAMPUS_BACKUP_ROOT` 和 `CAMPUS_BACKUP_PYTHON`。MySQL 另配 `CAMPUS_MYSQL_BACKUP_OPTIONS` 与只用于备份的本地凭据文件。将定时器安排在维护窗口内，并根据真实部署调整服务路径。
