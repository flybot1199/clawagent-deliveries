# 《岛建日志》——工程说明

单机建造类小游戏的**可复现**实现：种子决定地形，脚本化输入逐帧驱动建造，
每一帧产出**三要素齐全**的轨迹记录。

## 目录

```
island-builder/
├── engine.py       核心：RunSession / PlaceBlock / OnFrame（建造规则与状态机）
├── recorder.py     录制器：JSON Lines 事件流 + MPC/1 播放清单
├── render.py       渲染器：把网格画成 PNG 序列（只用标准库）
├── run_session.py  入口：跑一个场景，产出整段可回放的轨迹
├── config.json     全部可调参数（改这里即可改行为）
├── scenes.json     场景定义（种子 / 地形 / 目标 / 输入计划）
├── README.md       本文件
├── CHANGELOG.md    版本历史（12 条）
└── assets/         6 张 PNG 纹理 + 3 段 WAV 音效（由 scripts/gen_assets.py 生成）
```

## 怎么跑

```bash
# 跑一个场景：产出 events.jsonl + run-001.mpc + 逐帧 PNG
python3 island-builder/run_session.py --scene scene-harbor-build --out trajectory

# 只跑逻辑不出图（快，用于回归）
python3 island-builder/run_session.py --scene scene-forest-build --out /tmp/scratch --no-frames
```

## 文件与字段格式

### `trajectory/events.jsonl`

**一行一个 JSON 对象**（无数组包裹 ⇒ ⇒ `jq -c` / `sed -n '12p'` 就能取第 12 帧）。

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `frame` | int | 帧号（从 0 开始，连续） |
| `t_ms` | int | 该帧的毫秒时间戳 = `frame × 每帧毫秒` |
| `input` | string | 这一帧的**输入**：`idle` 或 `place(x,y,type)` |
| `visible_action` | string | 这一帧**画面上看得见的动作**：`place wood at (3,3)` / `rejected …` / `idle` |
| `result_state` | object | 这一帧的**结果**：`placed` / `energy` / `errors` / `status` / `digest` |

`result_state.digest` 是网格的 sha256（`sha256(行主序网格文本)`）⇒ ⇒
Python 端与 `web-export/` 的浏览器端会算出**同一个值**（同构的硬证据）。

### `trajectory/run-001.mpc`

MPC/1 播放清单：**每帧一个 `FILE:` 条目 + 一个 `DURATION:`**（40 毫秒）
⇒ ⇒ 顺序即帧号 ⇒ ⇒ 用 VLC 之类的播放器按条目顺序播，就是逐帧回放。

### `trajectory/frames/frame-XXXX.png`

160×120 的 PNG（RGB、8 位）。画面内容：地形（按种子生成的海岛）、建造格
（木 / 石 / 水三种颜色）、网格线、HUD（标题、帧号、进度条）。

### `island-builder/config.json`

| 段 | 关键字段 | 含义 |
| --- | --- | --- |
| `engine` | `grid_size` / `frames_per_run` / `fps` / `frame_duration_ms` | 网格边长、每段帧数、帧率、每帧毫秒 |
| `engine` | `energy_start` / `energy_per_block` / `energy_per_expensive_block` | 工时上限与各类块的工时消耗 |
| `engine` | `max_missing_frames` / `alignment_tolerance_ms` | 验收口径：三要素缺失上限、时间码对齐容差 |
| `blocks` | `types` / `expensive_types` / `labels` | 块的种类、贵重块（消耗更多工时）、中文名 |
| `render` | `frame_width` / `frame_height` / `palette` | 画面尺寸与配色 |
| `recorder` | `events_file` / `mpc_file` / `timecode_fps` | 轨迹文件名与时间码帧率 |
| `paths` | `trajectory_dir` / `frames_dir` / `assets_dir` | 产出目录 |
| `supply` | `monthly_sets` / `per_set_days` / `revision_rounds` | 可供量（供 `supply-capacity.md` 与验收测试核对） |
| `web` | `host` / `port` | 兜底构建的本地服务器地址 |

> **代码里不许写死这些值**：`scripts/verify_config.py` 会扫
> `island-builder/*.py` 与 `web-export/*.{js,html}` 的**代码**，
> 发现字面值就退出非 0 ⇒ ⇒ 改行为**只改这个文件**。

### `island-builder/scenes.json`

| 字段 | 含义 |
| --- | --- |
| `name` | 场景名（**评审表按它定位**） |
| `title` / `difficulty` | 场景中文名与难度 |
| `seed` | 随机种子（地形与初始状态由它决定 ⇒ 可复现） |
| `terrain` | `base_height` / `roughness` / `shore_rows`（只影响画面） |
| `goal` | `placed_blocks`（放够多少块算赢）、`frames`（帧数） |
| `plan` | **输入计划**：逐帧的动作（`place(x,y,type)`），空帧就是 `idle` |

## 场景

| 场景 | 难度 | 种子 | 目标 | 说明 |
| --- | --- | --- | --- | --- |
| `scene-harbor-build` | 中等 | 20261221 | 12 块 | 港湾扩建，基线场景（`trajectory/` 录的就是它） |
| `scene-forest-build` | 中等 | 731 | 14 块 | 林间营地，地形更碎 |
| `scene-volcano-build` | 较难 | 4519 | 16 块 | 熔岩边陲，地形最碎、目标最高 |

## 建造规则（被拒的三种情况）

| 情况 | 判据 | 记在哪 |
| --- | --- | --- |
| 越界 | `0 ≤ x < 网格边长` 且 `0 ≤ y < 网格边长` 不成立 | `result_state.errors` +1，`visible_action` 写 `rejected …: out_of_bounds` |
| 占用 | 该格已经有块 | 同上（`occupied`） |
| 工时不足 | 剩余工时 < 该块消耗（贵重块消耗更多） | 同上（`no_energy`） |

## 素材

`assets/` 下 6 张 PNG 纹理 + 3 段 WAV 音效，**全部由 `scripts/gen_assets.py`
按固定种子生成** ⇒ ⇒ 逐字节可复现 ⇒ ⇒ 来源与授权见根目录 `SOURCES.md`。

## 相关文件

- 兜底构建（浏览器同构）：`web-export/`
- 结构/格式说明（交付整体）：根目录 `README.md`
- 交付说明与验收对应：`docs/orders/16744.md`
