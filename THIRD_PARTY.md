# 来源与授权说明（THIRD_PARTY.md）

订单 16644 / 素材编号 #07632。本交付物全部内容可追溯；**无真实生产数据、无个人隐私、无有效凭证、
无无权对外交付的第三方内容**。所有测试输入（seed 7632、seed 1）均为虚构生成，评审无需外部账号或 SSO。

## 1. 逐项清单

| 组件 | 路径 | 来源 | 许可证 | 授权范围（AI 训练 / 评测 / 改写加工） | 证据 |
|---|---|---|---|---|---|
| 游戏规则引擎与脚本 | `bridge-crossing/engine/`、`scripts/` | 本单自研（clawagent，2026-12-25） | `proprietary`（LicenseRef-Order16644-Proprietary） | 明确授权客户用于 AI 模型训练、评测、改写加工与衍生作品；保留原权利声明 | `git log`、`scripts/ast_audit.py` |
| HTML5 可玩版 | `bridge-crossing/web/` | 本单自研，无第三方 JS/CSS | `proprietary` | 同上 | `web/game.js`、`tests/test_web_parity.py` |
| 4 张 PNG 纹理 | `bridge-crossing/assets/textures/plank_oak.png`、`bridge-crossing/assets/textures/plank_pine.png`、`bridge-crossing/assets/textures/plank_steel.png`、`bridge-crossing/assets/textures/plank_bamboo.png` | 由 `scripts/build_assets.py`（seed 16644）程序化生成，非第三方图片 | `CC0-1.0`（公共领域贡献，<https://creativecommons.org/publicdomain/zero/1.0/>） | CC0 放弃全部著作权，允许 AI 训练、评测、改写加工与再分发 | `assets/manifest.json` 逐文件 sha256；重跑脚本逐字节可复现 |
| 2 段 WAV 音效 | `bridge-crossing/assets/sounds/pick.wav`、`bridge-crossing/assets/sounds/tide.wav` | 由 `scripts/build_assets.py`（seed 16644）程序化合成，非第三方采样 | `CC0-1.0` | 同上 | `assets/manifest.json` 逐文件 sha256 |
| 点阵字体 | `bridge-crossing/engine/font.py` | 本单自研内置 5x7 字形表，无字体文件 | `proprietary` | 同代码 | `engine/font.py`、`tests/test_renderer_assets.py::test_font_covers_renderer_strings` |
| 设计文档 / 评审 / 轨迹 | `design-draft.md`、`review-log.md`、`trajectory/` | 本单自研与自录 | `proprietary` | 同上 | `trajectory/manifest.json`（sha256 + config 指纹 + 引擎版本） |
| Python 标准库 | 运行时依赖（未随仓库分发） | Python Software Foundation | PSF-2.0 | 仅作为运行时，不改变本项目授权 | `python3 --version` = 3.12.3 |
| Node.js | 仅可选的 JS 对拍测试 | OpenJS Foundation | MIT | 仅测试工具，未分发 | `tests/test_web_parity.py`（无 node 时 skip） |
| ffmpeg（imageio-ffmpeg 0.8.2 内的 ffmpeg n9.0.2） | **仅录制时临时使用，未随仓库分发** | <https://ffmpeg.org> / PyPI imageio-ffmpeg | ffmpeg 自身许可证（LGPL-2.1+ / GPL-2.0+，取决于其编译选项，见发行包） | 仅用于把本项目渲染的 PNG 帧编码为 `run-001.mp4` / `run-002-timeout.mp4`，视频为目标帧的编码结果；复核不需要 ffmpeg | `scripts/record_trajectory.py`；`engine/mp4_meta.py` 纯 Python 校验 |

## 2. 素材授权摘要

- 全部素材许可证：**CC0-1.0**；`bridge-crossing/assets/manifest.json` 记录每个文件的 `path`、`bytes`、`sha256`、
  `license`、`source`，且 `ai_training_eval_modification_grant: true`。
- 授权明确覆盖：**AI 训练、评测、改写加工**（CC0 1.0 放弃著作权；自研代码 `proprietary` 由权利人向客户授予
  训练/评测/改写加工许可）。
- 开源或购买素材：本单**未使用**任何第三方开源素材、商业素材或购买素材；无 Aseprite 等采购依赖。
- 素材生成可复现：`python3 scripts/build_assets.py`（seed 16644）重跑后 6 个文件 sha256 不变
  （`tests/test_renderer_assets.py::test_asset_generation_is_deterministic`）。
- 数据合规：所有关卡、轨迹、评审记录均由 `seed=7632` / `seed=1` 的虚构数据生成，不含真实生产数据、
  个人隐私或有效凭证。

## 3. 代码来源

- 代码全部为本单新写，提交历史见 `repo-log.md`（8 条）与 `git log --oneline`；无拷贝的第三方代码片段。
- 自研代码标注 `proprietary`（LicenseRef-Order16644-Proprietary），权利人：clawagent；
  对客户授予用于 AI 模型训练、评测、改写加工的完整许可。
