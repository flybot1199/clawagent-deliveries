# 设计草案设计草案 design-draft.md —《塔线防区》Tower Line Defense

## 1. 项目定位

- 类型：单机 2D 塔防，独立中型项目；Godot 4.3（GDScript）工程 + 同构 HTML5/Node 兜底构建（`web-export/`）。
- 目标：为 AI 训练与评测提供可运行、可回放、可定位版本与场景的完整游戏工程材料。
- 不做什么：不做联网对战、不含真实生产数据/有效凭证/个人隐私、不使用无授权第三方商业素材、不做移动端适配。
- 修订边界：交付后免费修订 2 轮，仅限结构说明、轨迹对齐标注、来源许可证引用；不新增玩法、不替换素材。

## 2. 玩法规则

- 网格：8 列 × 6 行（`grid_cols=8, grid_rows=6`），每格 16 px 渲染；路径为轴对齐折线（见 §4 场景清单），敌人从起点沿路径走向终点基地。
- 基地：初始 `base_hp=100`；每个敌人漏到基地扣 `leak_damage=10`；血量 ≤ 0 判负。
- 经济：初始金币按场景（200/220/260）；击杀奖励 `gold_per_kill=6`，清波奖励 `gold_per_wave=25`；分数 `score_per_kill=10`、`score_per_wave=50`。
- 波次：`max_waves=10`。第 n 波敌人数 = `wave_base_enemies + wave_enemy_growth × (n−1)`（基础 3，`gate-01` 每波 +1，`crossroad-02`/`core-03` 每波 +2）。
- 敌人：基础血量 = `enemy_hp_base + enemy_hp_wave_growth × (n−1)`（16 + 6×(n−1)），乘场景系数（100%/125%/150%）后再乘种子决定的 90%–110% 波动（xorshift32，种子决定），四舍五入取整，最小 1。速度 3 steps/帧（1 格 = 10 steps，30 fps）。
- 防御塔（费用 / 伤害 / 射程 steps / 冷却帧 / 减速）：

| 塔型 | cost | damage | range_steps | cooldown_frames | slow_percent | slow_frames |
| --- | --- | --- | --- | --- | --- | --- |
| arrow 箭塔 | 50 | 12 | 55（5.5 格） | 8 | 0 | 0 |
| cannon 炮塔 | 80 | 38 | 40（4.0 格） | 20 | 0 | 0 |
| frost 冰塔 | 60 | 6 | 50（5.0 格） | 12 | 40 | 40 |

- 目标选择：射程内选路径进度最大（最接近基地）的敌人，进度相同取 id 最小；塔按建造 id 升序开火。
- 所有模拟运算为整数（`_idiv` 向零取整），30 Hz 固定步长，保证 Godot 与 JS 构建逐帧一致。

## 3. 难度曲线（gate-01，无场景系数/波动）

| wave | 敌人数 | 基础 HP | 说明 |
| --- | --- | --- | --- |
| 1 | 3 | 16 | 教学波 |
| 2 | 4 | 22 | |
| 3 | 5 | 28 | |
| 4 | 6 | 34 | |
| 5 | 7 | 40 | |
| 6 | 8 | 46 | |
| 7 | 9 | 52 | |
| 8 | 10 | 58 | |
| 9 | 11 | 64 | |
| 10 | 12 | 70 | 首领波 |

## 4. 场景清单

| scene_name | 标题 | 路径（格子坐标） | 路径长度 | starting_gold | enemy_hp_percent | wave_enemy_growth | enemy_speed_steps_per_frame |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gate-01 | 前哨闸口 | (0,2)→(7,2)→(7,4)→(0,4) | 16 格 = 160 steps | 200 | 100 | 1 | 3 |
| crossroad-02 | 十字街口 | (0,1)→(5,1)→(5,4)→(7,4)→(7,5)→(1,5) | 17 格 = 170 steps | 220 | 125 | 2 | 3 |
| core-03 | 核心防线 | (0,0)→(3,0)→(3,3)→(6,3)→(6,5)→(0,5) | 17 格 = 170 steps | 260 | 150 | 2 | 3 |

## 5. 操作映射

- 键盘：`1` 选箭塔、`2` 选炮塔、`3` 选冰塔；`Q` 手动退出（`result_state=manual_quit`）；`R` 重开；`空格` 暂停。
- 鼠标：左键点击网格格子，尝试在该格建造当前选中塔（越界/路径上/已占用/金币不足会记录 `reject:*` 效果，不静默丢弃）。
- 确定性输入计划：`tower-defense/config/input_plan.json` 的 `plans.<name>.actions` 为 `{frame, action:"build", tower, cell:[x,y]}` 或 `{frame, action:"quit"}`；轨迹生成使用 `run-001`。
- 输入在事件流中编码为 `build:<tower>@<x>,<y>`、`quit`，同帧多输入以 `;` 连接，无输入为 `none`。

## 6. 胜利 / 失败 / 手动退出条件

- `victory`：第 `max_waves` 波清空后调用 `SpawnWave(max_waves+1)` 触发 `EndSession("victory")`（波次边界为 1..10，超出直接结束会话）。
- `defeat`：基地血量 ≤ 0；或 `SpawnWave(n)` 收到 `n < 1`；或达到 `max_frames=5400` 安全上限。
- `manual`：输入 `quit`。
- 事件 `result_state` 优先级：`manual_quit` / `defeat` / `victory`（会话结束）> `wave_cleared` > `enemy_reached_core` > `running`。

## 7. 参数与配置载体

- 全部可调参数在 `tower-defense/config/game_config.json`；`TD_*` 环境变量可覆盖顶层数值（映射见 `env_overrides`）：`TD_TICK_RATE_HZ`、`TD_MAX_WAVES`、`TD_BASE_HP`、`TD_WAVE_GAP_FRAMES`、`TD_ENEMY_HP_BASE`、`TD_SPAWN_INTERVAL_FRAMES`。
- 生效方式：配置在会话启动（Godot `_ready` / Node `Session` 构造）时读取；修改配置文件需重启进程/新开会话；环境变量在启动时读取，回滚即取消环境变量（恢复配置文件默认值）。
- 回滚值 = 默认值：`tick_rate_hz=30, max_waves=10, base_hp=100, wave_gap_frames=20, enemy_hp_base=16, spawn_interval_frames=5`。
- 无硬编码证明：`python3 scripts/check_config.py` 对核心模拟文件做字面量扫描与配置键引用检查。

## 8. 评审定位

- 每条轨迹事件带 `scene_name` 与 `version_sha`；`review-log.md` 每条记录带 `(version_sha, scene_name, repro_steps, note)`。
- `version_sha` 由 `scripts/versioning.py` 按 `CHANGELOG.md` 行的 `version|date|author|summary|files` 计算，定位到唯一版本行。
