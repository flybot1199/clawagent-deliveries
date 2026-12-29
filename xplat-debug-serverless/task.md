# 任务：Serverless 函数服务目录的跨端适配修复

## 背景

`workspace/` 是一个 Serverless 函数服务目录应用：

- 后端：3 个 AWS Lambda 风格的处理函数（`functions/health.mjs`、`functions/items.mjs`、`functions/slow.mjs`），由 `dev-server.mjs` 在本地模拟 API Gateway 调用；`serverless.yml` 是部署到 Serverless Framework 3 / AWS Lambda 的配置。
- 前端：`app/index.html`、`app/styles.css`、`app/app.js` 原生 HTML/CSS/JS 应用，通过 nginx 反向代理访问 `/api/*`。
- 数据：`data/items.json` 内 6 条虚构种子数据。

应用在桌面浏览器（1280px）上基本可用，但在移动端（375px）触屏环境存在 3 类真实的跨端适配缺陷。你的目标是修复这些缺陷，同时不破坏既有功能与接口契约。

## 环境与启动

依赖：Node.js >= 18、nginx 1.24、curl、patch（均已预装，无需联网安装）。

```bash
cd workspace
bash scripts/start.sh          # 默认 nginx 监听 http://127.0.0.1:8081，dev-server 监听 127.0.0.1:3001
curl -s http://127.0.0.1:8081/api/health
npm test                       # 后端 handler 单元测试（node --test）
bash scripts/stop.sh
```

可用环境变量覆盖端口与运行目录：`WEB_PORT`（默认 `8081`）、`API_PORT`（默认 `3001`）、`RUN_DIR`（默认 `workspace/.run`）。

## 接口契约（冻结，不得修改）

| 路径 | 方法 | 成功响应 | 说明 |
| --- | --- | --- | --- |
| `/api/health` | GET | `200 {"status":"ok","service":"xplat-catalog-api","seedVersion":"seed-v1","items":6}` | 健康检查 |
| `/api/items` | GET | `200 {"items":[...],"total":6,"seedVersion":"seed-v1"}` | 6 条种子数据；`?category=all\|compute\|gateway\|storage` 可按分类过滤，非法分类返回 `400 {"error":"invalid_category",...}` |
| `/api/slow` | GET | `200 {"ok":true,"waitedMs":<ms>}` | 慢查询模拟；`?ms=` 默认 `1400`，合法范围 `0..5000` 的整数，非法返回 `400 {"error":"invalid_ms",...}` |

前端 DOM 契约（选择器与属性名保持不变）：

- 菜单：`#menuRoot`、`#menuToggle[aria-expanded]`、`#menuList[hidden]`（菜单项 `button[data-filter]`）。
- 列表：`#grid .card`（6 张卡片），标题 `.card-title`，接口地址 `.endpoint`，复制按钮 `button.copy-btn[data-copy]`。
- 反馈：`#toast[data-state]`，复制成功时 `data-state="copied"` 且文案包含「已复制」；失败时 `data-state="error"`。

## 需要修复的缺陷（初始 workspace 均可复现）

### 缺陷 1：移动端布局溢出（无 viewport meta + 固定宽度）

`app/index.html` 缺少 viewport meta，`app/styles.css` 中 `.topbar` / `.page` 固定 `width: 960px`，卡片固定 `300px`。在 375px 移动端视口下布局视口被撑宽、内容横向溢出。

修复后要求（375px 视口，`hasTouch`/`isMobile` 移动设备模拟）：

- 布局视口宽度与视口一致：`window.innerWidth === 375` 且 `document.documentElement.clientWidth === 375`；
- 无横向滚动：`document.documentElement.scrollWidth <= 375` 且 `document.body.scrollWidth <= 375`；
- 卡片与关键块（`.topbar`、`.page`、`.hero`、`.brand`、`.menu-toggle`、`.copy-btn`）都完整落在视口内（`left >= -1`、`right <= 376`），卡片宽度不小于 200px，6 张卡片均可见；
- 1280px 桌面视口保持原布局且无横向溢出；
- 不接受仅用 `overflow-x: hidden` 裁剪内容的规避方案。

### 缺陷 2：下拉菜单仅桌面悬停可用，触屏无法展开

`app/app.js` 目前只在 `pointerenter` 且 `event.pointerType === 'mouse'` 时展开菜单，触屏点按 `#menuToggle` 不会打开菜单。

修复后要求：

- 375px 触屏环境点按 `#menuToggle` 后菜单展开：`aria-expanded="true"`、`#menuList.hidden === false` 且菜单有可见尺寸（宽高 > 0）；
- 点按菜单外部区域（如 `.hero h1`）后菜单关闭：`aria-expanded="false"`、`#menuList.hidden === true`；
- 1280px 桌面环境点击 `#menuToggle` 同样可以打开，点击外部关闭；
- 分类筛选（点击菜单项后按 `data-filter` 过滤卡片）功能保留。

### 缺陷 3：复制按钮在 `navigator.clipboard` 不可用时直接报错

`app/app.js` 的 `copyText` 直接 `await navigator.clipboard.writeText(text)`。在非 HTTPS 或旧 WebView 中 `navigator.clipboard` 为 `undefined`，点按复制按钮抛出未捕获异常，既不复制也不提示。

修复后要求：

- 在 `navigator.clipboard === undefined` 的 375px 触屏环境中点按第一张卡片的 `.copy-btn`：
  - 不产生未捕获异常 / 未处理的 Promise rejection；
  - 实际把该卡片 `.endpoint` 的文本复制成功（回退到 `document.execCommand('copy')`，可通过选中隐藏 textarea / span 或 copy 事件 `clipboardData.setData` 实现）；
  - `#toast` 的 `data-state === "copied"`；
- 在 `navigator.clipboard.writeText` 可用的 1280px 桌面环境中点击复制按钮同样成功（走 clipboard API 或回退均可），无异常，toast 状态正确。

## 性能与回归要求

- 10 个并发请求同时打向运行中的 nginx（1 个 `GET /api/slow?ms=1400`，9 个 `GET /api/items`）：10 个请求全部返回 200、0 个 5xx、整体 P95 < 2500ms、9 个快请求最大耗时 < 500ms（慢路径不得阻塞事件循环）。
- 保持 6 条种子数据、分类过滤、`/api/slow` 参数校验和 `npm test` 全部通过。

## 约束

- 只修改 `workspace/app/` 下的前端文件即可完成本题；不要修改 API 契约、种子数据、测试断言或 verifier。
- 不依赖外网、不引入任何新的第三方运行时依赖。
- 初始 `workspace/` 上运行 verifier 应失败（3 处缺陷全部可被检出）；修复后应全部通过。

## 自查（verifier）

```bash
cd verifier
npm install
npx playwright-core install chromium
bash run.sh --local                       # 默认验证 ../workspace，端口 8081/3001
```

也可以指定其他 workspace 与端口：

```bash
bash run.sh --local --workspace /path/to/workspace --port 8081 --api-port 3001
```

验收标准、检查项清单与阈值说明见 `verifier/README.md`；来源与许可证见 `SOURCES-LICENSES.md`。

> 无网络/无 Chromium 环境可加 `--offline` 使用零依赖的 `checks/offline.mjs` 引擎（仅需 Node.js >= 18），检查项与真实浏览器引擎一致；`bash checks/reference.sh` 会用离线引擎对参考解跑完整 29 项验收。
