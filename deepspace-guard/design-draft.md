# 设计草案 — 《深空守卫》Deep Space Guard（订单 16669）

## 1. 一句话定位

竖屏 360×640 的移动端弹幕生存游戏：玩家用单指拖动操控飞船，在 5 秒内躲开逐波增强的
自机狙弹幕并撑到结算即为胜利，生命归零即失败。Godot 4.3 (GDScript) 为主工程，
HTML5 Canvas 为无 Godot 环境的可运行兜底。

## 2. 玩法规则

- 玩家飞船在 360×640 竖向战场内移动，初始位置 `(player.start_x, player.start_y) = (180, 560)`，
  移动速度 `player.speed = 480 px/s`，碰撞半径 `player.hit_radius = 8`。
- 生命 `player.max_hp = 5`，被弹命中扣 `bullet.damage = 1`，命中后无敌帧
  `player.hit_invuln_frames = 2` 帧，命中扣分 `score.hit_penalty = 25`。
- 每帧存活得分 `score.survive_per_frame = 1`；存活到 `session.clear_frames = 300` 帧（60fps 下 5.0 秒）
  结算胜利并加 `score.clear_bonus = 500`。
- 敌方弹幕由 `SpawnWave(n)` 生成：`count = waves.base_count + (n-1) * waves.count_step`；
  第 `n` 波每发子弹按 mulberry32 随机数决定瞄准偏移，自机狙 `x = player_x + (r*2-1)*aim_jitter`
  （`aimed_modulo=1` 时全部自机狙，`aim_jitter=10`），纵向间隔 `waves.spawn_spacing=18`，
  下落速度 `bullet.speed=330 px/s`；当 `n >= session.boss_start_wave (3)` 进入 Boss 波，速度乘
  `bullet.boss_speed_multiplier = 1.15`。
- 每 `session.wave_frames = 80` 帧进入下一波；波次编号 `wave = floor((game_frame-1)/wave_frames)+1`。

## 3. 触控映射

- `OnTouch(pos)` 把屏幕坐标钳制到 `[touch.margin, width-margin] × [touch.margin, height-margin]`
  （`margin = 8`）后作为玩家移动目标；`OnFrame(dt)` 每帧向目标移动至多 `speed*dt` 像素。
- 顶部菜单的 START 按钮与结算页的 RETRY 按钮矩形来自 `config.touch.start_button` /
  `retry_button`，命中判定在 `Engine.apply_input()` 内以 tap 事件完成。
- Godot 端 `scripts/touch_input.gd` 把视口坐标按 `playfield_size` 归一化到 360×640；
  Web 端 `web-export/app.js` 用 Pointer Events 做同样映射（`pointerdown/pointermove`）。

## 4. 难度曲线

| 阶段 | 触发条件 | 波次弹量 | 弹速倍率 | 场景 |
| --- | --- | --- | --- | --- |
| 教学/第 1 波 | gameplay frame 1..80 | 3 | ×1.0 | main |
| 第 2 波 | gameplay frame 81..160 | 4 | ×1.0 | main |
| Boss 第 3 波 | gameplay frame 161..240 | 5 | ×1.15 | boss |
| Boss 第 4 波 | gameplay frame 241..300 | 6 | ×1.15 | boss |

精确数值以 `config/game_config.json` 为准；上表由公式推出，修改配置即改变曲线。

## 5. 胜负条件

- **胜利**：`game_frame >= session.clear_frames` → `EndSession("time_survived")` →
  `result_state = "victory"`，`scene = "end"`，加 `score.clear_bonus`。
- **失败**：`hp <= 0` → `EndSession("hp_depleted")` → `result_state = "defeat"`，`scene = "end"`。
- **重开**：end 场景点 RETRY → `retry_session()` 使 `session_index += 1`，重置血量/分数/弹幕/RNG，
  回到 main；轨迹 `expected` 按 `session_index` 取会话期望（run-003 为 `["defeat","victory"]`）。

## 6. 场景表

| scene_name | 对应文件 | 说明 | 可观测判据 |
| --- | --- | --- | --- |
| menu | `scenes/menu.tscn` + `scripts/menu.gd` | 标题与 START 按钮 | `visible_action.scene == "menu"`，`result_state == "menu"` |
| main | `main.tscn` + `scripts/main.gd` | 战斗主循环（wave 1..2） | `scene == "main"`，`result_state == "running"` |
| boss | `scenes/boss.tscn` + `scripts/boss.gd` | Boss 波叠加警示框（wave >= 3） | `scene == "boss"`，`result_state == "running"` |
| end | `scenes/end.tscn` + `scripts/end.gd` | 胜负结算与 RETRY | `scene == "end"`，`result_state ∈ {victory, defeat}` |

## 7. 三要素与回放

- 轨迹字段：`frame`（帧号）、`ts_ms`（`round(frame*1000/fps)`，60fps 相邻差 16/17ms，容差 ≤33ms）、
  `input`（操作）、`visible_action`（画面：玩家、弹幕、波次、血量、分数）、
  `result_state`（结果）与 `expected`（会话期望）。
- 回放：`web-export/index.html` 可实时触控游玩；`trajectory/frames/run-XXX/NNNNNN.png` +
  `run-XXX.manifest.json` 可按时间戳逐帧核对画面；`run-XXX.jsonl` 提供逐帧操作与结果。
- 评审定位：`review-log.md` 每行含 `version_sha`（对应 CHANGELOG 的 git 提交与 tag）与
  `scene_name`，并用 `trajectory_ref = run-XXX#frame` 指向具体轨迹帧；测试会校验该帧的
  `scene_name` 与评审一致、且 `version_sha` 在 git 历史中存在。
