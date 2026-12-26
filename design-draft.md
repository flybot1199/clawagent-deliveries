# 《岛建日志》——设计草案

> 玩法规则 / 难度曲线 / 操作映射 / 胜负条件。
> 与实现一一对应：`island-builder/engine.py`（规则）、`island-builder/scenes.json`
> （场景与难度）、`island-builder/config.json`（可调参数）。

## 1. 一句话

在一座 16×16 的海岛上，用有限的**工时**把木料、石料、水渠摆成一座像样的
聚落；摆够目标块数就算赢。全程逐帧留痕（画面 · 操作 · 结果三要素对齐），
评审能按帧回看。

## 2. 玩法规则

| 规则 | 内容 | 落在哪 |
| --- | --- | --- |
| 网格 | 16×16（`config.engine.grid_size`），坐标 `x` 向右、`y` 向下，从 0 起 | `engine.Session.size` |
| 块种类 | 木料（wood，工时 1）、石料（stone，工时 2）、水渠（water，工时 1） | `config.blocks` |
| 工时 | 开局 36（`config.engine.energy_start`），放一块扣一块 | `Session.energy` |
| 地形 | 由种子生成高度图，**只影响画面**，不影响建造规则 | `Session._make_terrain` |
| 建造 | 在空格上放块；越界 / 占用 / 工时不足都会被拒并记一次错 | `Session.place_block` |
| 目标 | 每个场景一个「摆够多少块」 | `scenes.json` 的 `goal.placed_blocks` |

### 为什么工时是唯一的约束

工时把「摆得漂亮」和「摆得多」变成**同一件事**：想多摆就得省着点用贵重块，
想用石料就得少摆木料。这样每个场景的解法不唯一 ⇒ ⇒ 轨迹才有意思，
评审也才有「问题 / 复现步骤」可写。

## 3. 难度曲线

难度**只由场景参数决定**（种子 + 地形粗糙度 + 目标 + 工时）⇒ ⇒ 可复现、可比较。

| 场景 | 难度 | 种子 | 地形基高 / 粗糙度 / 岸行 | 目标块数 | 工时消耗结构 | 帧数 | 预期用时 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `scene-harbor-build` | 中等 | 20261221 | 3 / 2 / 3 | 12 | 木料为主，石料 4 块 | 180 | 约 3.4 小时 |
| `scene-forest-build` | 中等 | 731 | 2 / 4 / 2 | 14 | 木石各半，水渠 2 块 | 180 | 约 3.8 小时 |
| `scene-volcano-build` | 较难 | 4519 | 1 / 6 / 2 | 16 | 石料最多（10 块，工时 2） | 180 | 约 4.6 小时 |

难度在**一段内**也是曲线：

1. **开局（帧 0–20）**：先铺木料探路，成本低、容错高；
2. **中段（帧 20–120）**：骨架成形，开始用石料（水渠补地形）；
3. **收尾（帧 120–180）**：工时见底 ⇒ **必须省**（这就是「较难」场景的
   压力来源）；基准场景里最后一刻还有一次**故意的越界尝试**（帧 150），
   用来演示被拒路径 ⇒ ⇒ 轨迹里能看到错误分支，而不是一条平滑的成功线。

> 基准场景（`scene-harbor-build`）的实际数字：工时 36 → 12，放置 20 块，
> 拒绝 1 次，状态 `won`。

## 4. 操作映射

| 输入（`input` 字段） | 画面动作（`visible_action` 字段） | 结果（`result_state`） |
| --- | --- | --- |
| `idle` | `idle` | 状态不变（仍记一条，省得评审按帧号找时踩空） |
| `place(x,y,wood)` 成功 | `place wood at (x,y)` | `placed` +1、`energy` −1 |
| `place(x,y,stone)` 成功 | `place stone at (x,y)` | `placed` +1、`energy` −2 |
| `place(x,y,water)` 成功 | `place water at (x,y)` | `placed` +1、`energy` −1 |
| `place(x,y,type)` 越界 | `rejected wood at (16,3): out_of_bounds` | `errors` +1、`energy` 不变 |
| `place(x,y,type)` 占格 | `rejected stone at (3,3): occupied` | `errors` +1 |
| `place(x,y,type)` 工时不足 | `rejected stone at (7,2): no_energy` | `errors` +1 |

**键鼠映射**（兜底构建的浏览器版同样如此）：

| 操作 | 键 | 效果 |
| --- | --- | --- |
| 选块 | `1` / `2` / `3` | 切换 木料 / 石料 / 水渠 |
| 放置 | 鼠标左键点格子 | 在该格放当前块 |
| 撤销本帧 | `Backspace` | 不支持（轨迹是只读回放） |

## 5. 胜负条件

| 结局 | 判据 | 轨迹里看得到 |
| --- | --- | --- |
| 赢 | `placed >= goal.placed_blocks`（`status` 置 `won`） | `result_state.status` 变 `won` |
| 输 | 帧用完仍未达标（`status` 置 `lost`） | `result_state.status` 变 `lost` |
| 无效操作 | 越界 / 占用 / 工时不足 | `errors` 累加，`visible_action` 写 `rejected …` |

**错误率口径**（与投标 §3 一致）：`错误率 = result_state 不等于预期的帧数 ÷ 总帧数`。
基准场景里预期帧 = 180 − 1（那一次故意的越界）⇒ ⇒ 错误率 ≈ 0.56%。

**边界值口径**：取失败前最后一帧 ⇒ ⇒ 评审看 `trajectory/events.jsonl` 的
最后一行即是。

## 6. 评审怎么用这份设计

1. 按 `scene` 找到对应场景 ⇒ 看 `island-builder/scenes.json` 的 `plan`；
2. 在 `trajectory/events.jsonl` 里按 `frame` 找到那一帧 ⇒ 看 `input` 与
   `visible_action`；
3. 用 `trajectory/run-001.mpc` 的第 N 个条目（或 `trajectory/frames/frame-XXXX.png`）
   对上画面 ⇒ 时间码偏差 ≤ 33 毫秒（实测 0）；
4. 每条评价在 `review-log.md` 里都能找到：版本 SHA + 场景名 + 问题类型 +
   复现步骤 ⇒ ⇒ **可定位到具体版本场景**。
