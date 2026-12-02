# 总体架构

Electron 创建桌面窗口并在 Windows 上启动随包分发的 FastAPI 服务。服务选择本机随机回环端口，迁移数据库并初始化样例，再向主进程报告就绪。主进程为窗口请求添加每次启动时生成的本机访问密钥，渲染层使用同源 API 和 HttpOnly 会话 Cookie。关闭应用时子服务通过父进程的管道结束。

启动界面来自 `desktop/startup/` 的本地 HTML 和 CSS，在独立的沙箱窗口显示。动画与本地服务并行运行。主窗口加载完成且定位动画进入稳定状态后，Electron 打开主窗口并关闭启动窗口。界面响应系统的减少动画设置。

Vue 业务页面同时用于桌面端和浏览器。API 负责输入校验、账号权限、资源归属及业务状态。SQLAlchemy 封装数据库连接，Alembic 管理版本。SQLite 用于独立演示，MySQL 可用于另一套数据库。物品照片和认领证明分别关联各自业务记录，保存在同一数据库内。服务验证图片格式并重新编码，认领证明通过鉴权接口读取。

## 认领状态

```mermaid
flowchart LR
  P[待审核] --> A[待交接]
  P --> R[已驳回]
  P --> X[已取消]
  A --> C[已完成]
```

工作人员通过申请后，物品从进行中变为待交接，该物品的其他待审核申请在同一个事务中结束。完成实际交接后，申请变为已完成，物品变为已归还。撤回进行中的物品也会关闭仍待审核的申请。处理时间、处理人及备注记录在认领历史内。

MySQL 使用物品行锁串行化同一物品的申请与审核操作。SQLite 使用 `BEGIN IMMEDIATE` 串行化写事务。已变化的状态返回 409，图片、认领历史及通知与相关业务更新一同提交。

## 演示照片

1.1 版大厅横幅位于 `frontend/public/photos/campus-hero.webp`，使用内置 ImageGen 生成。

> Create only a wide landscape photo banner for a Chinese university campus lost-and-found desktop app. A real editorial photograph of a contemporary Chinese university library building seen from its sheltered pedestrian arcade, a clear vanishing point slightly right of center, geometric concrete columns and modern glass, pale golden gingko foliage illuminated by a clear late-afternoon sky, slate indigo shade in the arcade. Quiet welcoming campus, no single foreground person, silhouettes very small if any. Tactile architecture, realistic daylight, warm cream against soft violet-blue, refined restrained film color grading. The image fills a very wide horizontal frame, with the useful central scene contained in the middle vertical half for cropping. Edge to edge image, no readable signs, no logos, no overlay, no text, no border, no collage.

演示照片位于 `frontend/public/photos/`，通过内置 ImageGen 生成拼图，再逐格导出用于物品卡片。

> Generate one photo asset atlas for a Chinese campus lost-and-found app, in a landscape 3:2 format. It must be a mathematically equal 3 column × 2 row grid (exact straight boundaries at thirds and half), NO border or gutters, NO TEXT. Each cell is a separate natural editorial still-life photograph, centered item, directional soft window sunlight, upscale warm matte surfaces, empty space around the object. Top-left: a small white wireless earbud charging case open on a sage green desk, earphones visible in case. Top-middle: a slate black folding umbrella on muted dusty lilac tabletop. Top-right: a tan leather student ID holder with teal lanyard on dense pale sandstone, no readable marks. Bottom-left: a single silver metal key with a pale green keychain on beige textured tabletop. Bottom-middle: a pale turquoise reusable metal water bottle on warm neutral desk. Bottom-right: a charcoal gray canvas backpack on pale blue surface. Photorealistic, crisp, beautifully tactile materials, slight oblique overhead view, no people, no extra objects in tiles, no watermarks. Keep all six objects within the middle 65% of their tile.
