# 总体架构

Electron 创建桌面窗口并在 Windows 上启动随包分发的 FastAPI 服务。默认离线桌面使用本机 SQLite，随包入口负责升级并准备演示数据；独立服务以及显式配置的数据库由部署命令准备。服务选择本机随机回环端口，主进程为窗口请求添加每次启动时生成的访问密钥。渲染层使用同源 API 和 HttpOnly 会话 Cookie，子服务随应用退出。[数据库维护说明](../database/README.md)

启动界面来自 `desktop/startup/` 的本地 HTML 和 CSS，在独立的沙箱窗口显示。动画与本地服务并行运行。主窗口加载完成且定位动画进入稳定状态后，Electron 打开主窗口并关闭启动窗口。界面响应系统的减少动画设置。

Vue 业务页面同时用于桌面端和浏览器。API 负责输入校验、账号权限、资源归属及业务状态。SQLAlchemy 封装数据库连接，Alembic 管理版本。SQLite 用于独立演示，MySQL 可用于另一套数据库。物品照片和认领证明分别关联各自业务记录，保存在同一数据库内。服务验证图片格式并重新编码，认领证明通过鉴权接口读取。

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

桌面壳采用浅色导航、暖白内容区和低饱和藏蓝。大厅用 Vue 与 CSS 绘制定位图形。颜色令牌、按钮交互和状态样式在 `frontend/src/style.css` 维护，启动动效在 `desktop/startup/startup.css` 维护。

设计参考包括桌面导航分组、颜色分层与短时动效。[WPF UI](https://github.com/lepoco/wpfui) · [Radix Colors](https://github.com/radix-ui/colors) · [Magic UI](https://github.com/magicuidesign/magicui) · [React Bits](https://github.com/DavidHDev/react-bits)

## 演示照片

演示照片位于 `frontend/public/photos/`，通过内置 ImageGen 生成拼图，再逐格导出用于物品卡片。

> Generate one photo asset atlas for a Chinese campus lost-and-found app, in a landscape 3:2 format. It must be a mathematically equal 3 column × 2 row grid (exact straight boundaries at thirds and half), NO border or gutters, NO TEXT. Each cell is a separate natural editorial still-life photograph, centered item, directional soft window sunlight, upscale warm matte surfaces, empty space around the object. Top-left: a small white wireless earbud charging case open on a sage green desk, earphones visible in case. Top-middle: a slate black folding umbrella on muted dusty lilac tabletop. Top-right: a tan leather student ID holder with teal lanyard on dense pale sandstone, no readable marks. Bottom-left: a single silver metal key with a pale green keychain on beige textured tabletop. Bottom-middle: a pale turquoise reusable metal water bottle on warm neutral desk. Bottom-right: a charcoal gray canvas backpack on pale blue surface. Photorealistic, crisp, beautifully tactile materials, slight oblique overhead view, no people, no extra objects in tiles, no watermarks. Keep all six objects within the middle 65% of their tile.
