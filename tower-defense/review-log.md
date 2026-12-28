# 试玩评审日志 review-log.md

字段定义：
- `id`：评审条目编号（R-01 起）。
- `version_sha`：对应 `tower-defense/CHANGELOG.md` 中的版本快照号（`scripts/versioning.py` 校验），可定位到具体版本。
- `scene_name`：对应 `tower-defense/config/game_config.json` 的 `scenes` 键（gate-01 / crossroad-02 / core-03），可定位到具体场景。
- `problem_type`：问题类型（Bug 复现 / 数值平衡 / 引导缺失 / 正向评价）。
- `repro_steps`：可复现命令与定位帧（`plan=<名> frame=<帧号>`）。
- `note`：现象、定位帧的 `result_state` 与结论。

当前版本：`v1.0.0`（`version_sha=a2bc8281c3d3`）；共 7 条记录，覆盖场景 ['core-03', 'crossroad-02', 'gate-01']。

| id | version_sha | scene_name | problem_type | repro_steps | note |
| --- | --- | --- | --- | --- | --- |
| R-01 | 2588dd8bd3eb | gate-01 | Bug-射程过短（已修复） | 对照 tower-defense/CHANGELOG.md v0.8.0 条目；当前版本复测：node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl ；plan=run-001 frame=706 | frame=706 result_state=victory；v0.7.0 箭塔射程 45 导致第 3 波漏怪，v0.8.0 调至 55 后当前版本主线 707 帧全清（base_hp=100） |
| R-02 | 2b2f860b49c3 | gate-01 | Bug-冰塔减速计时（已修复） | 对照 tower-defense/CHANGELOG.md v0.9.0 条目；当前版本复测：node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl ；plan=run-001 frame=706 | frame=706 result_state=victory；v0.8.0 冰塔减速帧计时提前结束，v0.9.0 修复并将 HP 波动 90%–110% 迁入 config/game_config.json，当前版本通关 |
| R-03 | a2bc8281c3d3 | crossroad-02 | 数值平衡-第3波漏怪 | node tower-defense/web-export/run_headless.js --plan crossroad-probe --out /tmp/review-crossroad.jsonl ；plan=crossroad-probe frame=199 | frame=199 result_state=enemy_reached_core；wave=3 首次漏怪，整局共 10 帧出现漏怪，2 座箭塔（花费 100）不足以覆盖十字街口 |
| R-04 | a2bc8281c3d3 | crossroad-02 | 体验-高难场景无预警 | node tower-defense/web-export/run_headless.js --plan crossroad-probe --out /tmp/review-crossroad.jsonl ；plan=crossroad-probe frame=423 | frame=423 result_state=defeat；wave=5 基地血量归零；建议开局提示推荐塔数并调低该场景第 1–2 波 HP 系数 |
| R-05 | a2bc8281c3d3 | core-03 | 引导缺失-空手开局 | node tower-defense/web-export/run_headless.js --plan core-probe --out /tmp/review-core.jsonl ；plan=core-probe frame=56 | frame=56 result_state=enemy_reached_core；wave=1 无任何塔时第一个敌人即造成 leak，需在开局补充建塔引导 |
| R-06 | a2bc8281c3d3 | core-03 | 数值平衡-无塔速败 | node tower-defense/web-export/run_headless.js --plan core-probe --out /tmp/review-core.jsonl ；plan=core-probe frame=245 | frame=245 result_state=defeat；共 246 帧结束，初始金币 260 未使用，属玩家操作缺失而非程序缺陷 |
| R-07 | a2bc8281c3d3 | gate-01 | 正向评价-主线通关 | node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl ；plan=run-001 frame=706 | frame=706 result_state=victory；707 帧过程无漏怪、base_hp=100、score=1250，10 波节奏可接受，可作为训练正样本 |
