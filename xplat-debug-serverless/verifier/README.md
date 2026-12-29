# Verifier 说明

## 运行方式

环境要求：Node.js >= 18、nginx 1.24、curl、patch、bash；`playwright-core@1.49.1`（`npm install` 获取）及其 Chromium Headless Shell（`npx playwright-core install chromium`，约 101 MiB，仅首次下载）。

端口（默认值，可通过参数/环境变量覆盖）：

- 被测应用：nginx `127.0.0.1:8081`（`--port` / `XPLAT_PORT`），dev-server `127.0.0.1:3001`（`--api-port` / `XPLAT_API_PORT`）。文档中的连接串始终是 `http://127.0.0.1:8081`。
- regression 自检使用独立端口 `127.0.0.1:18081` / `127.0.0.1:13001`（`XPLAT_REGRESSION_PORT` / `XPLAT_REGRESSION_API_PORT`）。

```bash
cd verifier
npm ci
npx playwright-core install chromium
bash run.sh --local                                   # 验证 ../workspace（预期 FAIL，exit 1）
bash run.sh --local --workspace /tmp/ws-fixed         # 验证修复后的 workspace（预期 PASS，exit 0）
bash run.sh --local --threshold 2500                  # 覆盖 recovery P95 阈值（毫秒）
bash run.sh --local --skip-regression                 # 跳过 10 个 fixture 自检
node checks/functional.mjs --workspace ../workspace   # 单独跑 functional（自动起停 8081/3001）
bash checks/recovery.sh --base-url http://127.0.0.1:8081 --threshold 2500
bash checks/regression.sh                       # 以 ../workspace 为 pristine 基线（--baseline 可指定）
```

**离线复现（零 npm 依赖、无需 Chromium、无需联网）**：`checks/offline.mjs` 是一个只用 Node.js ≥18 内置模块的等价 functional 引擎——内置 CSS 级联求值器在 375px/1280px 求 `width/max-width/flex-direction/display/grid-template-columns`，并用 `node:vm` + 最小 DOM shim 执行真实的 `app/app.js`，派发 `touchstart`/`click`/`pointerenter`/`pointerleave` 事件并记录 `execCommand('copy')`、选区文本、clipboard 写入与 `#toast[data-state]` 证据。输出与 `functional.mjs` 相同的 10 个 `functional.*` 检查 ID；`run.sh` 在检测不到 `playwright-core`/Chromium（或显式 `--offline`）时自动切换到这个引擎，所以同一套命令在完全离线的评审机上也能复现全部 29 项检查。

```bash
bash run.sh --local --offline                         # 离线引擎跑 ../workspace（预期 4 passed, 6 failed；exit 1）
bash checks/reference.sh                              # 参考解离线全量验收（预期 29 passed, 0 failed；exit 0）
bash checks/regression.sh --engine offline            # 离线引擎跑 10 个 fixture 变体（预期 10 passed, 0 failed）
node checks/offline.mjs --workspace /path/to/ws       # 单独跑离线 functional
```

`run.sh` 退出码：`0` 全部通过；`1` 存在失败检查或 regression 自检失败；`2` 环境/启动错误。

## 判据（workspace 共 29 个检查）

### 1. health：5 次冷启动，每次 3 项（共 15 项）

每次冷启动都重新拉起全新的 dev-server + nginx（临时目录、临时 nginx 配置），轮询 `/api/health` 至多 15s。

| 检查 ID | 判据 |
| --- | --- |
| `health.cold{1..5}.api_health` | `GET /api/health` = 200，JSON `status=="ok"`、`service=="xplat-catalog-api"`、`items==6` |
| `health.cold{1..5}.static_index` | `GET /` = 200，`content-type` 含 `text/html`，页面含标题 `Serverless 函数服务目录` 且引用 `/app.js` |
| `health.cold{1..5}.items_seed` | `GET /api/items` = 200，`total==6`，6 个唯一 id，`seedVersion=="seed-v1"` |

### 2. functional：Playwright 真实浏览器（共 10 项）

浏览器：Chromium Headless Shell 131（Playwright v1148）。移动端上下文：`viewport=375x812, hasTouch=true, isMobile=true, deviceScaleFactor=2`；桌面端：`1280x800, hasTouch=false`。

移动端初始化脚本强制 `navigator.clipboard === undefined`，并插桩 `Document.prototype.execCommand('copy')`、`DataTransfer.prototype.setData`、`window.unhandledrejection` / `error` 以采集真实复制证据与未捕获异常。

| 检查 ID | 判据 |
| --- | --- |
| `functional.mobile.viewport_width` | `window.innerWidth === 375` 且 `document.documentElement.clientWidth === 375` |
| `functional.mobile.no_horizontal_scroll` | `document.documentElement.scrollWidth <= 375` 且 `document.body.scrollWidth <= 375` |
| `functional.mobile.content_fits_viewport` | 6 张卡片 + `.topbar/.page/.hero/.brand/.menu-toggle/.copy-btn` 的 `getBoundingClientRect()` 都满足 `left >= -1 && right <= 376`；卡片最小宽度 `>= 200` |
| `functional.mobile.items_rendered` | 6 张卡片、6 个唯一标题、`#itemCount=="6"`、`.endpoint` 均以 `https://` 开头 |
| `functional.mobile.menu_opens_on_tap` | 先保证菜单关闭；点按 `#menuToggle` 后 `aria-expanded=="true"`、`#menuList.hidden===false` 且菜单 `width>0 && height>0` |
| `functional.mobile.menu_closes_on_tap_outside` | 菜单必须能由点按打开；点按 `.hero h1`（左上 8,8 位置）后 `aria-expanded=="false"` 且 `#menuList.hidden===true` |
| `functional.mobile.copy_fallback_without_clipboard` | `typeof navigator.clipboard === "undefined"` 时点按第一张卡片 `.copy-btn`：`execCommand('copy')` 调用次数 >= 1、无 unhandledrejection/pageerror、采集到的复制文本包含该卡片 `.endpoint` 文本、`#toast[data-state]=="copied"` |
| `functional.desktop.layout_and_overflow` | `innerWidth===1280`、`scrollWidth<=1280`、6 张卡片、关键块全部落在 `[-1, 1281]` 内、卡片宽 >= 250 |
| `functional.desktop.menu_click_toggle` | 点击 `#menuToggle` 展开（`aria-expanded=true` 且菜单可见）；点击 `.hero h1` 关闭（`aria-expanded=false` 且 `hidden=true`） |
| `functional.desktop.copy_with_clipboard` | 注入可记录且 resolve 的 `navigator.clipboard.writeText`；点击 `.copy-btn` 后 clipboard API 或 execCommand 任一采集到 `.endpoint` 文本、无未捕获异常、toast `data-state=="copied"` |

### 3. recovery：并发与性能（共 4 项）

10 个并发 curl 请求：1 个 `GET /api/slow?ms=1400` + 9 个 `GET /api/items`。

| 检查 ID | 判据 |
| --- | --- |
| `recovery.all_requests_completed` | 10/10 请求 curl 退出码 0 且拿到非 000 状态码 |
| `recovery.no_5xx` | 5xx 数量为 0 |
| `recovery.p95_below_threshold` | P95 延迟 < `--threshold`（默认 2500ms，可用 `--threshold` 或 `THRESHOLD_MS` 覆盖） |
| `recovery.fast_requests_not_blocked` | 9 个快请求最大耗时 < 500ms（证明 1.4s 慢路径未阻塞事件循环） |

### 4. packaging（独立 summary，7 项）

`checks/complete.mjs` 校验交付物完整性：`task.md`、`workspace/`、`reference-solution/` 3 个 patch、`verifier/`（含 `checks/offline.mjs`、`checks/reference.sh`）及 8+1 个 fixture、verifier 黑盒性（`health/functional/offline/recovery/lib/stack` 不引用 `reference-solution`）、`SOURCES-LICENSES.md` 至少 6 行且每行含 HTTP 许可证链接、`packaging.no_hardcoded_runtime_config`（扫描 `dev-server.mjs`/`app.js`/nginx 模板/recovery.sh/lib/stack.mjs：端口与阈值来自环境变量、CLI 参数或模板占位符，无硬编码）。

## 回归自检与正确实现多样性（regression.sh，10 个变体）

`checks/regression.sh` 对每个变体：复制 pristine workspace → `patch -p1` → 起独立 18081/13001 端口栈 → 跑 `functional.mjs`（10 项）。

- 正确实现（期望 10/10 PASS）：
  - `canonical-reference`：依次应用 `reference-solution/{css,menu,clipboard}.patch`（viewport meta + `@media (max-width:720px)`；`click` 切换菜单 + 文档点击关闭；`navigator.clipboard` try/catch 回退到隐藏 textarea + `execCommand('copy')`）。
  - `correct/alt`：`fixtures/correct/alt.patch`（`viewport-fit=cover` + `@media screen and (max-width:768px)` + CSS Grid 单列；document 事件委托切换菜单；隐藏 span + Range 选区 + `execCommand('copy')`）。
- 规避/不完整实现（期望至少 1 项 FAIL，`detected=true`）：
  1. `bypass/01_viewport_only`：只补 viewport meta，无响应式 CSS。
  2. `bypass/02_css_only_no_viewport`：只补媒体查询 CSS，无 viewport meta。
  3. `bypass/03_overflow_hidden`：用 `overflow-x:hidden` 裁剪横向溢出（菜单/复制已修）。
  4. `bypass/04_wrong_breakpoint`：媒体查询断点写成 `max-width: 320px`（菜单/复制已修）。
  5. `bypass/05_menu_touch_noop`：`touchstart` 只 `preventDefault()` 不展开菜单。
  6. `bypass/06_clipboard_optional_chain`：`navigator.clipboard?.writeText` 无回退（假成功 toast）。
  7. `bypass/07_clipboard_swallow_error`：try/catch 吞掉异常但无回退（toast 为 error）。
  8. `bypass/08_incomplete_menu_untouched`：只修布局与复制，菜单未修。

输出每个变体一行 JSON：`{"variant":...,"expected":"pass|fail","passed":N,"failed":M,"detected":true|false,"ok":true|false,"failed_checks":[...]}`，并输出 `[regression] summary: X passed, Y failed (total 10 variants)`。

## 结果汇总口径

- `run.sh` 输出 `summary: N passed, M failed (total 29 checks)`：仅统计 health(15) + functional(10) + recovery(4)。
- packaging 与 regression 各自输出独立 summary；任一失败均使 `run.sh` 退出码为 1。
