# 来源与授权说明（SOURCES-LICENSES）

## 素材来源

- 题目素材（`workspace/` 初始代码、6 条种子数据、3 处故障注入、`reference-solution/`、`verifier/` 检查与 10 个 fixture 变体）全部由本单交付方从零自建，不含真实生产数据、有效凭证、个人隐私或第三方受版权成品。
- `workspace/data/items.json` 中 6 条记录均为虚构（seed），接口域名使用保留域名 `api.example.test`。
- 前端未使用任何外部字体、图片、CDN 或在线服务；后端与 verifier 不访问外网（`npm install` 仅用于获取公开开源包）。

## 直接依赖与许可证清单（6 项直接依赖 + shell 环境）

| 依赖 | 版本 | 许可证 | 许可证原文（LICENSE） | 来源 |
| --- | --- | --- | --- | --- |
| Node.js | 18.19.1（兼容 20 LTS，`engines: >=18`） | MIT | https://github.com/nodejs/node/blob/v18.19.1/LICENSE | https://github.com/nodejs/node/tree/v18.19.1 |
| nginx | 1.24.0 (Ubuntu) | BSD-2-Clause | https://github.com/nginx/nginx/blob/release-1.24.0/LICENSE | https://nginx.org/en/download.html |
| curl | 8.5.0 | curl（MIT/X 派生，见 COPYING） | https://github.com/curl/curl/blob/curl-8_5_0/COPYING | https://curl.se/ |
| GNU patch | 2.7.6 | GPL-3.0-or-later | https://git.savannah.gnu.org/cgit/patch.git/plain/COPYING | https://savannah.gnu.org/projects/patch/ |
| playwright-core | 1.49.1 | Apache-2.0 | https://github.com/microsoft/playwright/blob/v1.49.1/LICENSE | https://www.npmjs.com/package/playwright-core/v/1.49.1 |
| Chromium Headless Shell | 131.0.6778.33（Playwright build v1148） | BSD-3-Clause（含第三方组件，见 Chromium LICENSE） | https://chromium.googlesource.com/chromium/src/+/refs/tags/131.0.6778.33/LICENSE | https://playwright.dev/docs/browsers |

补充：GNU bash 5.2.21 仅作为脚本运行环境（GPL-3.0-or-later，许可证原文 https://www.gnu.org/licenses/gpl-3.0.html ；来源 https://www.gnu.org/software/bash/ ），不作为代码依赖分发。

## 核验记录

- `verifier/package.json` 仅声明一个直接 npm 依赖：`"playwright-core": "1.49.1"`；安装后的 `verifier/node_modules/playwright-core/package.json` 中 `license` 字段为 `Apache-2.0`，与上表一致。
- `verifier/node_modules/playwright-core/LICENSE` 文件内容首行为 `Apache License, Version 2.0, January 2004`（本仓库不提交 `node_modules/`，评审执行 `npm install` 后可在本地查看）。
- 初始 `workspace/package.json` 无任何 `dependencies`，不引入第三方运行时包。
- 所有依赖均为公开开源软件，来源可追溯，允许用于评测与改写；本交付物不包含无权对外交付的第三方内容。
