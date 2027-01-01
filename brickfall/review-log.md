# BrickFall 崩落砖块 · 试玩评审记录

每条记录绑定 `version_sha`（对应 `CHANGELOG.md` 版本）与 `scene_name`（对应 `design-draft.md` 场景清单），
可按「版本 → 场景 → 复现步骤」定位到具体帧。

| 记录 | version_sha | scene_name | problem_type | repro_steps | note |
|---|---|---|---|---|---|
| R-001 | `c8755e024e01` (v0.5.0) | `Main` | bug | `BRICKFALL_SEED=20261001 python3 scripts/simulate.py --no-frames`；定位 frame 77（首次挡板反弹）检查反弹是否重复触发 | 已修复：`_collide_paddle` 仅在 `ball_vy > 0` 时判定，反弹后置 `ball_y = paddle_y - radius`；当前轨迹 1,403 帧逐帧重放误差 0 帧。 |
| R-002 | `aab05ec57ce8` (v0.6.0) | `Replay` | bug | 打开 `trajectory/run-001.mpc`，比对 `frame=100` 的 `tc_ms` 与 `trajectory/events.jsonl` 同帧 `ts_ms` | 已修复：MPC `tc_ms` 直接取事件 `ts_ms`；实测 1,403/1,403 帧偏差 0.000 ms（≤33 ms 约束）。 |
| R-003 | `5defc65d17c7` (v0.7.0) | `Main` | ux | 打开 `web-export/index.html`，从 frame 0 起把触点拖到画布最左/最右边缘，观察挡板是否移出屏幕 | 已修复：触点按画布宽度映射到逻辑 0..360，引擎钳制到 `[36, 324]`（半板宽 36）；见 `game_logic.gd::_step`。 |
| R-004 | `03a5f1cbffde` (v0.8.0) | `GameOver` | doc | 按 R-001..R-003 的 `version_sha` 在 `CHANGELOG.md` 检索版本，再按 `scene_name` 在 `design-draft.md` 场景清单检索，最后用 `run-001.mpc` 的 frame 0 与 frame 1402 复核起止状态 | 已通过：8 个版本的 `version_sha` 唯一且可被 `scripts/gen_meta.py` 复算；4 个场景名全部在场景清单中。 |
| R-005 | `eb0611ecf9c5` (v0.3.0) | `Main` | perf | `python3 scripts/simulate.py` 后查看 `trajectory/` 体积与帧数，定位 frame 0 至 frame 1402 通关 | 已调优：砖块网格 4×7、球速 13，轨迹从 2,400 帧超时收敛为 1,403 帧通关（23.367 s），`run-001.mpc` 968 KB、单帧 PNG 约 0.4 KB。 |
