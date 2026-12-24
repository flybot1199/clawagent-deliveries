# 会议室预订系统（初始 workspace）

Express（Node.js）+ React（Vite）实现的会议室预订系统。数据来自 `server/data/*.json`：
服务启动时读入内存，运行期的增改只在内存中生效，重启后恢复为种子数据。

## 环境要求

- Node.js >= 18.18（开发与验证使用 v18.19.1）
- npm 9.x（开发与验证使用 9.2.0）

## 安装与启动

```bash
npm install        # 或 npm ci
npm start          # 启动 API 服务，默认 http://127.0.0.1:3001
npm run dev:web    # 另开终端启动前端，默认 http://127.0.0.1:5173（/api 代理到 3001）
```

健康检查：`curl http://127.0.0.1:3001/api/health` → `{"status":"ok"}`

### 可配置项（环境变量）

| 变量 | 作用 | 默认值 | 生效方式 |
| --- | --- | --- | --- |
| `PORT` | API 服务监听端口（`0` 表示随机端口，启动日志会打印实际端口） | `3001` | 启动进程前设置 |
| `HOST` | API 服务监听地址 | `127.0.0.1` | 启动进程前设置 |
| `DATA_DIR` | 种子数据目录（含 `rooms.json` 与 `bookings.json`） | `server/data` | 启动进程前设置 |
| `API_PROXY_TARGET` | Vite 开发服务器 `/api` 代理目标 | `http://127.0.0.1:3001` | 启动 `dev:web` 前设置 |
| `WEB_PORT` / `WEB_HOST` | Vite 开发服务器端口/地址 | `5173` / `127.0.0.1` | 启动 `dev:web` 前设置 |

## 测试

```bash
npm test           # vitest run：server/test 与 web/test
```

## 目录结构

```
server/
  src/config.js      环境变量读取（默认值只在这里出现）
  src/store.js       启动时加载种子 JSON 到内存
  src/rules.js       预订业务规则
  src/app.js         Express 路由
  src/index.js       独立启动入口
  data/              rooms.json / bookings.json 种子数据
  test/              API 基础回归测试
web/
  src/App.jsx        页面状态与接口调用
  src/api.js         fetch 封装
  src/components/    FilterBar / BookingForm / BookingList
  src/utils/date.js  日期工具
  test/              前端基础回归测试
```
