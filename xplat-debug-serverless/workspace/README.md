# workspace

Serverless 函数服务目录（跨端适配题目的初始 workspace）。

```bash
bash scripts/start.sh     # nginx http://127.0.0.1:8081 -> dev-server http://127.0.0.1:3001
curl -s http://127.0.0.1:8081/api/health
npm test                  # 后端 handler 单元测试
bash scripts/stop.sh
```

端口可用 `WEB_PORT` / `API_PORT` 覆盖；运行期文件写到 `workspace/.run/`（已 gitignore）。

结构：

- `functions/{health,items,slow}.mjs`：AWS Lambda 风格 handler（`serverless.yml` 为 Serverless Framework 3 配置）。
- `dev-server.mjs`：本地 API Gateway 适配器（`PORT` 环境变量，默认 3001）。
- `app/{index.html,styles.css,app.js}`：前端页面。
- `data/items.json`：6 条虚构种子数据。
- `nginx/nginx.conf.template`：nginx 反代模板（`__WEB_PORT__`、`__API_PORT__`、`__RUN_DIR__`、`__APP_ROOT__` 占位符）。
- `test/handlers.test.mjs`：后端单元测试。
