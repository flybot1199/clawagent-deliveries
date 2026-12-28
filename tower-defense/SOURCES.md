# 来源与授权说明 SOURCES.md

本交付物全部内容为自研/自生成，**不含真实生产数据、有效凭证、个人隐私或无权对外交付的第三方内容**。
测试输入、种子与轨迹均为虚构数据，由 `tower-defense/config/input_plan.json` 与确定性种子脚本生成，
评审无需任何外部账号或在线服务。

授权口径：`license=proprietary` 表示作者自有版权，并明确授予交付接收方及其评估方用于 **AI 模型训练、评测与改写加工**（下表 `ai_training` / `ai_eval` / `rewrite` 列为 `yes`）。开源工具仅作为运行/校验环境，不随交付物分发，按各自许可证使用（`distributed=no`）。

| asset_id | path | type | source | author | copyright | license | ai_training | ai_eval | rewrite | distributed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| asset-base-core | tower-defense/assets/base_core.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-enemy-grunt | tower-defense/assets/enemy_grunt.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-enemy-runner | tower-defense/assets/enemy_runner.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-enemy-tank | tower-defense/assets/enemy_tank.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-tile-ground | tower-defense/assets/tile_ground.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-tower-arrow | tower-defense/assets/tower_arrow.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-tower-cannon | tower-defense/assets/tower_cannon.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| asset-tower-frost | tower-defense/assets/tower_frost.png | png | 自研：scripts/gen_assets.py 像素生成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| sound-shot | tower-defense/assets/shot.wav | wav | 自研：scripts/gen_assets.py 正弦合成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| sound-hit | tower-defense/assets/hit.wav | wav | 自研：scripts/gen_assets.py 正弦合成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| sound-wave-start | tower-defense/assets/wave_start.wav | wav | 自研：scripts/gen_assets.py 正弦合成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| sound-victory | tower-defense/assets/victory.wav | wav | 自研：scripts/gen_assets.py 正弦合成，无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| icon-heart | tower-defense/assets/icon_heart.svg | svg | 自研：手写 SVG（scripts/gen_assets.py），无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| icon-tower | tower-defense/assets/icon_tower.svg | svg | 自研：手写 SVG（scripts/gen_assets.py），无外部下载 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-main-gd | tower-defense/main.gd | code | 自研：Godot 4.3 入口脚本（RunSession/OnFrame/EndSession） | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-wave-gd | tower-defense/wave_logic.gd | code | 自研：波次逻辑 SpawnWave(1..10) | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-recorder-gd | tower-defense/event_recorder.gd | code | 自研：帧事件 JSON Lines 记录器 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-engine-js | tower-defense/web-export/engine.js | code | 自研：同构 HTML5 会话核心（与 main.gd 等价） | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-wave-js | tower-defense/web-export/wave_logic.js | code | 自研：同构波次逻辑（与 wave_logic.gd 等价） | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-recorder-js | tower-defense/web-export/event_recorder.js | code | 自研：同构帧事件记录器（与 event_recorder.gd 等价） | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-web-ui | tower-defense/web-export/index.html;tower-defense/web-export/main.js;tower-defense/web-export/run_headless.js;tower-defense/web-export/style.css | code | 自研：HTML5 游玩/回放页面与 Node 无头运行器 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| code-scripts | scripts/ | code | 自研：素材/轨迹/评审/校验脚本（Python 标准库） | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| docs-delivery | tower-defense/README.md;tower-defense/design-draft.md;tower-defense/CHANGELOG.md;tower-defense/review-log.md;tower-defense/supply-capacity.md;tower-defense/SOURCES.md;docs/orders/16649.md;tests/test_alignment.py | doc | 自研：结构说明、设计草案、版本历史、评审与验收文档 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| config-data | tower-defense/config/game_config.json;tower-defense/config/input_plan.json;tower-defense/trajectory/ | data | 自研：虚构参数配置与种子生成的轨迹数据 | tuline-defense@local | © 2026 tuline-defense@local（自有版权） | proprietary | yes | yes | yes | yes |
| tool-godot | - | tool | Godot Engine 4.3（项目运行引擎，不随包分发） | Godot Engine contributors | © 2014-2024 Godot Engine contributors | MIT | n/a | n/a | n/a | no |
| tool-python | - | tool | Python 3.12 标准库与 pytest（脚本/测试运行环境，不随包分发） | Python Software Foundation / pytest-dev | © Python Software Foundation；© pytest-dev | PSF-2.0 / MIT | n/a | n/a | n/a | no |
| tool-node | - | tool | Node.js 18（web-export headless 运行环境，不随包分发） | OpenJS Foundation | © OpenJS Foundation and Node.js contributors | MIT | n/a | n/a | n/a | no |
| tool-jq | - | tool | jq 1.7（JSONL 校验工具，不随包分发） | Stephen Dolan | © Stephen Dolan | MIT | n/a | n/a | n/a | no |

## 校验

- `python3 scripts/verify_sources.py`：逐条校验上表字段齐全、14 件素材全部登记且为 `proprietary`（AI 训练/评测/改写均为 `yes`）、分发路径真实存在、无第三方未授权内容。
