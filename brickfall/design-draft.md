# BrickFall 崩落砖块 · 设计草案

## 1. 一句话定位

竖屏单机打砖块：手指左右拖动挡板反弹小球，清空 4×7 砖块即通关；球落出底边即失败。
面向移动端（360×640 逻辑分辨率、60 fps、竖屏），离线运行，无联网与账号。

## 2. 玩法规则

- **挡板**：宽 72、高 12，位于 y=600，每帧按输入 dx ∈ {-1,0,+1} 平移 9 逻辑像素，
  钳制在 `[36, 324]`（左右各留半个板宽）。
- **球**：半径 6，速率 13 逻辑像素/帧；撞左/右/上墙反弹；撞挡板时按接触点偏移
  `offset = clamp((ball_x - paddle_x)/(paddle_width/2), -1, 1)` 重算水平分量
  `vx = offset × 0.75 × 13`，竖直分量 `vy = -sqrt(13² - vx²)`。
- **砖块**：4 行 × 7 列 = 28 块；每块 38×18，格间距 2，起点 (41, 72)。
  种子经 mulberry32 决定每块血量：`brick_hp_choices=[1,1,1,1,2]`，约 20% 为 2 血（白色描边）。
- **计分**：每命中一次 +10；清空全部砖块额外 +100（本轨迹最终 430 分）。

## 3. 难度曲线

| 阶段 | 剩余砖块 | 说明 |
|---|---|---|
| 开局 | 28 | 砖块满屏，反弹路径随机性低 |
| 中局 | 8–20 | 2 血砖块集中在顶部两行，需二次命中 |
| 收尾 | 1–7 | 单球搜索残余砖块，是轨迹最长阶段 |

调参全部在 `config.json`（`ball_speed`、`bounce_max_factor`、`brick_hp_choices`、`max_frames` 等），
修改后重跑 `scripts/simulate.py` 即生效。

## 4. 触控映射

- 移动端：`pointerdown/pointermove` 将触点 x 映射到逻辑坐标 `0..360` 作为目标点；
  每帧 `dx = sign(target - paddle_x)`，死区 `paddle_deadzone=4`，松手即停。
- 桌面调试：`←/→` 或 `A/D` 直接给 dx。
- 自动演示：`autopilot_offsets=[0,-18,18,-9,9]` 按挡板反弹次数轮换偏移，复现录制轨迹。

## 5. 胜负条件

- **胜**：`bricks_alive == 0` → `EndSession("win")`，状态 `win`，+100 分。
- **负**：球心 `ball_y - radius > 640` → `EndSession("ball_lost")`，状态 `lose`。
- **超时**：达到 `max_frames`（默认 1500）→ `EndSession("timeout")`，状态 `timeout`。

## 6. 场景清单

| scene_name | 说明 | 载体 |
|---|---|---|
| `Main` | 主玩法场景（砖块、挡板、球、HUD） | `Main.tscn` / `web-export/index.html` |
| `Pause` | 暂停态（冻结物理，保留当前 `result_state`） | `web-export/app.js` 暂停按钮 / `main.gd` |
| `GameOver` | 结算覆盖层（胜/负/超时 + 得分 + 结束原因） | `web-export/app.js` overlay |
| `Replay` | 回放 `trajectory/events.jsonl` / `run-001.mpc` | `web-export/app.js` 回放按钮 / `scripts/play_mpc.py` |

`review-log.md` 中每条记录的 `scene_name` 必须取自本表。

## 7. 确定性约定

- 逻辑帧固定 60 fps，`dt = 1/60`；`OnFrame(dt)` 内 `steps = round(dt * fps)`。
- PRNG 为 mulberry32（Python / JS / GDScript 三端同实现），种子 `20261001`。
- `result_state` 浮点保留 3 位小数（统一 round-half-up），保证跨语言逐帧一致。
