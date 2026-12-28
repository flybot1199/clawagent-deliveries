# 来源与授权说明（订单 16753）

## 来源（可追溯）

- **代码**：`game/`、`delivery/`、`viewer/`、`tests/` 全部为本订单原创编写，仅使用 Python 3.12 标准库；未复制任何第三方代码或开源项目代码。开发/测试期依赖 `pytest==9.2.0`（MIT 许可，仅用于运行测试，不随交付数据分发）。
- **素材**：无外部图片/音频/字体素材。画面帧由 `game/render.py` 基于棋盘状态程序化生成（规范化文本帧 + SVG），棋盘数据由场景种子确定性生成（`game/scenes.json`）。
- **设计草案与版本历史**：`docs/design_draft.md`、`docs/version_history.md` 及 `game/releases.json` 为本订单原创合成内容。
- **试玩评审与 Bug 复现**：`delivery/catalog/` 与构建产物中的 6 条评审、3 条问题、2 份 Bug 复现均为**原创合成模拟试玩数据**（`manifest.json` 中 `synthetic: true`）；玩家编号 P01–P04 为匿名模拟角色，不对应任何真实个人。
- **完整性追溯**：`delivery/16753/manifest.json` 记录全部交付文件 sha256、`source_hashes`（源码与配置哈希）、`config_snapshot`；轨迹带哈希链，评审与 Bug 复现均关联 `version` 与 `scene_id`。

## 合规声明

- 不含真实生产数据、有效凭证、账号口令、个人隐私或无权对外交付的第三方内容。
- 不含真实玩家个人信息；全部为合成内容。
- 已用 `delivery/compliance_scan.py` 对 `delivery/16753`、`delivery/catalog`、`game`、`config`、`viewer`、`schemas`、`docs` 扫描凭证（AWS/GitHub/私钥/口令赋值等模式）、邮箱/手机号/身份证等 PII 模式及构建机绝对路径；测试 `tests/test_compliance.py::test_compliance_scan_clean` 断言 0 命中。

## 授权

- **代码许可**：MIT License。允许使用、复制、修改、合并、发布、分发、再许可及销售副本，须保留版权与许可声明。
- **素材 / 数据集 / 文档许可**：CC-BY-4.0（知识共享署名 4.0 国际）。允许复制、分发、展示、改编与商业使用，须署名「订单 16753 原创交付」。
- **明确授权范围**：授权覆盖 AI 模型训练与评测，并允许改写加工（包括格式转换、重绘画面、扩展模拟玩家配置与重建数据集）。
- **署名与溯源**：建议引用 `order-16753` 与 `delivery/16753/manifest.json` 中的源码/文件哈希。
