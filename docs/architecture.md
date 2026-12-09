# 总体架构

Electron 创建桌面窗口并在 Windows 上启动随包分发的 FastAPI 服务。默认离线桌面使用本机 SQLite，随包入口负责升级并准备演示数据；独立服务以及显式配置的数据库由部署命令准备。服务选择本机随机回环端口，主进程为窗口请求添加每次启动时生成的访问密钥。渲染层使用同源 API 和 HttpOnly 会话 Cookie，子服务随应用退出。[数据库维护说明](../database/README.md)

启动界面来自 `desktop/startup/` 的本地 HTML、CSS 和 JavaScript，在独立的沙箱窗口显示。用户点击「登录」后，主进程通过会话查询判断是否进入大厅。新用户可以注册、选取头像，然后回到开屏。进入大厅时关闭开屏窗口。

桌面端把 `desktop/renderer` 的发布版资源打包到 `resources/frontend`，以 Hash 路由运行。网页版从 `frontend/src` 构建到 `frontend/dist-web`，使用 History 路由，部署时由 Nginx 提供页面回退，本机试用由 FastAPI 提供。本机桌面版与网页演示版各有自己的 SQLite 数据目录。配置统一服务后，两端通过同一 API 使用学校的 MySQL 和媒体目录。

API 负责输入校验、账号权限、资源归属及业务状态。SQLAlchemy 封装数据库连接，Alembic 管理版本。数据库用业务记录和路径关联物品照片与认领证明，图片文件写入持久化媒体目录。服务验证图片格式并重新编码，认领证明通过鉴权接口读取。

## 认领状态

```mermaid
flowchart LR
  P[待审核] -->|工作人员通过| A[待交接]
  P --> R[已驳回]
  P --> X[已取消]
  A -->|工作人员登记交还| H[待确认收回]
  H -->|申请人确认收到| C[已完成]
```

工作人员通过申请后，物品从进行中变为待交接，该物品的其他待审核申请在同一个事务中结束。工作人员登记实际交还，申请进入待确认收回。申请人确认收到后，系统在同一个事务里标记申请已完成、物品已归还，并写入处理时间、操作人和通知。撤回进行中的物品也会关闭仍待审核的申请。

MySQL 使用物品行锁串行化同一物品的申请与审核操作。SQLite 使用 `BEGIN IMMEDIATE` 串行化写事务。已变化的状态返回 409，图片、认领历史及通知与相关业务更新一同提交。

## 界面设计

桌面大厅横幅使用黑白点阵地球，可自动旋转和拖动。地球控制逻辑位于 `desktop/renderer/assets/hall-globe.js`，其开源许可与资源放在同目录。开屏的云图、玻璃按钮和过渡样式位于 `desktop/startup`。

设计参考包括桌面导航分组、颜色分层与短时动效。[WPF UI](https://github.com/lepoco/wpfui) · [Radix Colors](https://github.com/radix-ui/colors) · [Magic UI](https://github.com/magicuidesign/magicui) · [React Bits](https://github.com/DavidHDev/react-bits)

## 演示照片

演示照片位于 `frontend/public/photos/`，通过内置 ImageGen 生成拼图，再逐格导出用于物品卡片。

> Generate one photo asset atlas for a Chinese campus lost-and-found app, in a landscape 3:2 format. It must be a mathematically equal 3 column × 2 row grid (exact straight boundaries at thirds and half), NO border or gutters, NO TEXT. Each cell is a separate natural editorial still-life photograph, centered item, directional soft window sunlight, upscale warm matte surfaces, empty space around the object. Top-left: a small white wireless earbud charging case open on a sage green desk, earphones visible in case. Top-middle: a slate black folding umbrella on muted dusty lilac tabletop. Top-right: a tan leather student ID holder with teal lanyard on dense pale sandstone, no readable marks. Bottom-left: a single silver metal key with a pale green keychain on beige textured tabletop. Bottom-middle: a pale turquoise reusable metal water bottle on warm neutral desk. Bottom-right: a charcoal gray canvas backpack on pale blue surface. Photorealistic, crisp, beautifully tactile materials, slight oblique overhead view, no people, no extra objects in tiles, no watermarks. Keep all six objects within the middle 65% of their tile.
