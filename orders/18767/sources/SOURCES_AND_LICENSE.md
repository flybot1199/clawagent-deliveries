# 来源与授权说明（订单 18767）

## 原创声明

本订单交付物（`task/PROBLEM.md`、`workspace/` 初始工作区、`reference-solution/` 参考解与替代实现、
`verifier/` 验收测试、`docs/orders/18767.md`）均为本次订单**原创编写**，未复制、改写或拼贴任何第三方开源项目源码。
参考解与替代实现是在同一初始工作区上的两套独立修复方案（见 `reference-solution/solution.patch` 与
`reference-solution/alternate.patch`）。

## 数据声明

- 工作区种子数据（`workspace/server/data/rooms.json`、`bookings.json`）与验收测试夹具均为**虚构示例数据**
  （虚构会议室名、人名与日期），**无真实生产数据**、无个人隐私信息、无有效凭证。
- 题目来源为资深工程师构建的脱敏开发场景，不来自任何真实客户系统。

## 许可证

- 本订单原创交付物采用 **MIT 许可证** 授权，可由平台按订单约定用于 AI 模型训练与评测，并允许改写加工。
- 运行时环境：Node.js 18.19.1（MIT）、npm 9.2.0（Artistic-2.0）。

## 第三方依赖清单

以下依赖通过 npm registry 安装并锁定于 `workspace/package-lock.json`（lockfileVersion 3）。
直接依赖的许可证均依据各自发布包中的 `package.json` / `LICENSE`（核对日期 2026-12-24），均为 **MIT** 许可证：

| 依赖 | 版本 | 类型 | 许可证 | 用途 |
| --- | --- | --- | --- | --- |
| express | 4.22.3 | dependencies | MIT | HTTP API 服务 |
| react | 18.3.1 | dependencies | MIT | 前端 UI |
| react-dom | 18.3.1 | dependencies | MIT | 前端 DOM 渲染 |
| @testing-library/jest-dom | 6.6.3 | devDependencies | MIT | 前端断言扩展 |
| @testing-library/react | 16.3.3 | devDependencies | MIT | 前端组件测试 |
| @testing-library/user-event | 14.6.15 | devDependencies | MIT | 前端交互测试 |
| @vitejs/plugin-react | 4.7.0 | devDependencies | MIT | Vite React 插件 |
| jsdom | 25.0.1 | devDependencies | MIT | 浏览器 DOM 仿真 |
| supertest | 7.3.2 | devDependencies | MIT | API 测试 |
| vite | 5.4.21 | devDependencies | MIT | 前端构建/开发服务器 |
| vitest | 2.1.9 | devDependencies | MIT | 测试运行器 |

## 授权范围

上述第三方依赖仅作为开发/测试工具链与运行库按各自 MIT 许可证使用；交付物本身不包含其源码副本。
全部原创内容可追溯至本仓库 `order-18767` 分支的提交历史。
