# 设计草案 · 《渡桥》（限时渡桥 · 困难）

- 选题一句话：10 秒内读懂每块桥板的跨距/承重并选对唯一合格桥板，跨过 5 个缺口抵达对岸。
- 类型：休闲小品（单人、单局 10 秒、可重复挑战）；难度档：困难。
- 全部数据为虚构种子生成（`seed=7632`），无真实生产数据、无外部账号、无网络依赖。

## 1. 玩法规则

1. 桥面有 **5 个缺口**（`gap_count=5`），从 0 开始依次通过。
2. 每个缺口同时展示 **4 块候选桥板**（`plank_options=4`，显示序号 0–3）；每块桥板有属性
   **跨距 `span_m`** 与 **承重 `load_kg`**，每个缺口有需求窗口 `span_min_m ≤ span_m ≤ span_max_m`
   且 `load_kg ≥ load_min_kg`。
3. **唯一解**：困难档下每个缺口恰好只有 1 块桥板同时满足跨距与承重（`config/planks.json` 由
   `load_planks()` 在加载时强制校验；测试 `test_hard_config_has_unique_valid_plank_per_gap`）。
4. 选对：桥板写入桥面数组 `bridge[gap]`，角色进入 `walking` 状态，耗时 `walk_ms=350ms`，
   期间输入被拒绝（`pick_blocked`）；走到对岸后进入下一缺口。
5. 选错（合法索引但不是唯一解）：该桥板作废（`available=false`），累计罚时 `wrong_pick_penalty_ms=750ms`，
   `visible_action=plank_rejected:...`。
6. 非法索引（越界 `<0` 或 `≥4`、非整数、已作废/不可用）：返回 `false` 且不修改桥面，累计罚时
   `invalid_pick_penalty_ms=250ms`，`visible_action=pick_invalid:...`。
7. 潮汐：每 `tide_period_ms=2000ms`（30fps 下每 60 帧）在当前缺口仍可用的桥板中随机选两块交换显示序号，
   作废/不可用桥板不参与交换，唯一解保持可用；玩家需重读盘面。`visible_action=tide_swapped:...`。
8. `RunLevel(seed)` 生成确定性关卡：SplitMix64(seed) 先洗牌 [0,1,2,3] 作为前 4 个缺口的解，
   第 5 个缺口再随机补 1 个；每个缺口的显示顺序再各自洗牌。相同 `seed` 必得相同计划。

### 桥板属性与缺口需求（`config/planks.json`）

| 桥板 (id) | 跨距 span_m | 承重 load_kg | 对应缺口需求（span_min–span_max / load_min） |
|---|---:|---:|---|
| OAK (0) | 2.0 | 40 | 2.00–2.25 m / ≥40 kg |
| PINE (1) | 3.0 | 25 | 2.75–3.25 m / ≥25 kg |
| STEEL (2) | 2.5 | 60 | 2.25–2.75 m / ≥60 kg |
| BAMBOO (3) | 3.5 | 35 | 3.25–3.75 m / ≥35 kg |

唯一解校验：每个需求窗口内恰好 1 块桥板满足（例如 2.25–2.75 m / ≥60 kg 只匹配 STEEL 2.5 m/60 kg）。

## 2. 难度调节表

| 档位 | time_limit_ms | wrong_pick_penalty_ms | invalid_pick_penalty_ms | walk_ms | tide_period_ms | 说明 |
|---|---:|---:|---:|---:|---:|---|
| 简单（设计参照） | 15000 | 0 | 0 | 250 | 3000 | 无罚时、慢潮汐 |
| 普通（设计参照） | 12000 | 500 | 200 | 300 | 2000 | 与回滚基线一致 |
| **困难（本单交付）** | **10000** | **750** | **250** | **350** | **2000** | `config/game.json` |
| 回滚基线 | 12000 | 500 | 200 | 300 | 2000 | `config/game.rollback.json` |

> 只有困难档被实例化到 `config/game.json`；其余档位是同类可交付变体的设计参照。
> 实测（`run-001`）：脚本玩家 1 次错选 + 1 次越界后，通关帧 80、`elapsed_ms=3666.667`
> （基时 2666.667 + 罚时 1000）；空闲玩家第 301 帧 `elapsed_ms=10033.333` 判负。
> 调参前（1500/400）同脚本通关 `elapsed_ms=4566.667`、罚时 1900 ms（见 `review-log.md` R-003）。

## 3. 操作映射

| 输入 | 引擎事件 `input` | 作用 |
|---|---|---|
| 键盘 `1` / `2` / `3` / `4`（或点击第 0–3 张卡片） | `["pick:0"]` .. `["pick:3"]` | 选择当前缺口显示序号 0–3 的桥板 |
| 键盘 `R`（或“重新开始”按钮） | 重置为新 `BridgeGame`/`RunLevel`（`frame=0`） | 重开本局 |
| 无操作 | `[]` | 等待/观察（潮汐与计时照常推进） |
| 终态后任意按键 | 仍记录尝试输入如 `["pick:0"]` | `frozen=true`，`visible_action=input_frozen:attempted=pick:0`，状态不变 |

每个输入在本帧 `on_frame` 中生效并写入该帧事件的 `input`；`visible_action` 给出同一帧画面上的可见反馈。

## 4. 失败条件与状态机

- 状态：`select`（选板）→ `walking`（过桥，350 ms）→ 下一缺口 `select`；`slot == gap_count` 且最后一段
  行走完成后进入 `win`。
- **失败条件**：`elapsed_ms > time_limit_ms`（严格大于）且尚未 `win` → `fail`。`elapsed_ms = frame*1000/fps + penalty_ms`。
  - 30 fps 下第 300 帧恰为 `10000.0 ms`（不失败），第 301 帧为 `10033.333 ms`（`> 10000` → `fail`）。
  - 罚时即时计入 `elapsed_ms`，因此错选会直接压缩剩余时间。
- 终态（`win` / `fail`）后输入冻结：`frozen=true`，`frame`/`t_ms` 继续推进以与视频逐帧对齐，
  其余字段（`elapsed_ms`、`bridge`、`slot`、`penalty_ms`）保持不变。
- 时间轴：`fps=30`，`t_ms = round(frame * 1000 / 30, 3)`；视频第 `n` 帧、PNG `frame_%04d.png`、
  `events.jsonl` 第 `n` 行三者按帧号对齐。

## 5. 场景与种子

| 场景 | seed | 解序列 `gap_types` | 首缺口显示顺序 | 用途 |
|---|---:|---|---|---|
| `main` | 7632 | `[pine, steel, bamboo, oak, pine]` = `[1,2,3,0,2]` | `[2,3,1,0]` | 本单主场景 `run-001` / `run-002-timeout` |
| `smoke` | 1 | `[bamboo, oak, bamboo, pine, bamboo]` | `[0,3,2,1]` | 烟测与 JS 对拍 |

## 6. 试玩评审与修订记录

4 条评审记录见仓库根 `review-log.md`（R-001 越界异常、R-002 终态未冻结、R-003 惩罚过重、
R-004 承重不可读），均在修复版本 `d8629e8` 中关闭，并各有回归测试。
