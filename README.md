# 订单 #16744 ·《岛建日志》——独立中型项目 · 试玩评审材料

一套**可运行、可复现、可逐帧核对**的建造类游戏工程 + 游玩轨迹 + 试玩评审 +
来源授权说明，供 AI 训练与评测使用。

- **本单**：#16744（`[客户代发] B3 试玩评审·独立中型项目·中等·#07732`）
- **交付形态**：一个公开仓库里的 `order-16744` 分支 + 一个 PR
- **复现要求**：只需 Python 3 标准库（可选 Node.js ≥ 18 用于复核兜底构建）

---

## 1. 目录树

```
.
├── island-builder/                  ① 工程源码（可运行 · 可复现）
│   ├── engine.py                   核心：RunSession / PlaceBlock / OnFrame
│   ├── recorder.py                 录制器：JSON Lines + MPC/1
│   ├── render.py                   渲染器：纯标准库 PNG
│   ├── run_session.py              入口：跑一个场景出一整段轨迹
│   ├── config.json                 全部可调参数
│   ├── scenes.json                 场景（种子 / 地形 / 目标 / 输入计划）
│   ├── README.md                   工程说明（字段格式）
│   ├── CHANGELOG.md                版本历史（12 条）
│   └── assets/                     6 张 PNG 纹理 + 3 段 WAV 音效
├── web-export/                      ② 同构 HTML5 兜底构建
│   ├── index.html                  浏览器里能玩（canvas）
│   ├── engine.js                   与 Python 核心同构的实现
│   ├── config.js                   由 config.json 生成（勿手改）
│   ├── run_headless.js             无头跑批（用于比对摘要）
│   └── serve.py                    零依赖本地服务器
├── trajectory/                      ③ 游玩轨迹（画面 · 操作 · 结果对齐）
│   ├── events.jsonl                逐帧三要素（180 行）
│   ├── run-001.mpc                 MPC/1 播放清单（180 条）
│   └── frames/frame-0000.png …     逐帧画面（180 张）
├── scripts/                         ④ 校验与生成脚本
│   ├── gen_assets.py               生成 9 个素材（固定种子）
│   ├── build_web_config.py         生成浏览器侧配置
│   ├── verify_delivery.py          按交付物清单逐项核对（7 项）
│   ├── verify_trajectory.py        三要素齐备 + 时间码对齐
│   ├── verify_sources.py           来源 / 授权 / 指纹核对
│   └── verify_config.py            参数没写死 + 两份配置一致
├── tests/                           ⑤ 验收测试（9 条）
│   ├── test_acceptance.py          逐条对应 4 条验收标准
│   ├── run_tests.py                不依赖 pytest 的跑法
│   └── fixtures/expected_summary.json  基准摘要（两端都要算出它）
├── docs/orders/16744.md            ⑥ 交付说明（验收↔测试映射 · 参数回滚）
├── design-draft.md                 ⑦ 设计草案（玩法 / 难度 / 操作 / 胜负）
├── review-log.md                   ⑧ 试玩评审（4 条，绑版本 SHA 与场景）
├── SOURCES.md                      ⑨ 来源与授权（逐条 + 指纹）
├── supply-capacity.md              ⑩ 可供量（每月 5 套 · 单套 1.1 天）
└── README.md                       本文件（结构 / 格式说明）
```

## 2. 字段定义

### 2.1 `trajectory/events.jsonl`（一行一个 JSON 对象）

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `frame` | int | 帧号（0 起、连续） |
| `t_ms` | int | 该帧毫秒时间戳 = `frame × 每帧毫秒`（40） |
| `input` | string | 输入：`idle` / `place(x,y,type)` |
| `visible_action` | string | 画面上看得见的动作：`place wood at (3,3)` / `rejected …: out_of_bounds` / `idle` |
| `result_state.placed` | int | 已放置块数 |
| `result_state.energy` | int | 剩余工时 |
| `result_state.errors` | int | 被拒次数 |
| `result_state.status` | string | `running` / `won` / `lost` |
| `result_state.digest` | string | 网格 sha256（Python 与浏览器端算出**同一个值**） |

### 2.2 `trajectory/run-001.mpc`（MPC/1）

`MPC/1` 头 + 每帧一个 `FILE:trajectory/frames/frame-XXXX.png` + 一个
`DURATION:00:00:00.040` ⇒ ⇒ **条目顺序 = 帧号顺序**。

### 2.3 `island-builder/config.json`（参数）

段：`engine`（网格 / 帧数 / 帧长 / 工时 / 验收容差）、`blocks`（块的种类与
贵重块）、`render`（画面尺寸与配色）、`recorder`（轨迹文件名与时间码帧率）、
`paths`（目录）、`supply`（可供量）、`web`（兜底构建的地址）。
**代码里不写死这些值**（`scripts/verify_config.py` 会扫）。

### 2.4 `island-builder/scenes.json`（场景）

`name`（**评审表按它定位**）、`title`、`difficulty`、`seed`（地形与初始状态）、
`terrain`、`goal.placed_blocks`（目标）、`goal.frames`、`plan`（逐帧输入计划）。

### 2.5 `review-log.md`（评审条目）

每条含：**版本 SHA**（40 位，仓库里真实存在的 commit）、**场景名**、
**问题类型**、**复现步骤**、**备注**。

## 3. 怎么跑 / 怎么回放 / 评审怎么定位

### 3.1 跑一遍（重跑应当逐字节相同）

```bash
python3 island-builder/run_session.py --scene scene-harbor-build --out trajectory
```

### 3.2 回放画面

```bash
# 零依赖本地服务器（端口 8907 写在 config.json 里）
python3 web-export/serve.py
# 浏览器打开 http://127.0.0.1:8907/web-export/index.html
```

也可以直接用 MPC 清单：`trajectory/run-001.mpc` 用 VLC 之类播放器打开即按
帧序回放（时间码与事件流偏差 0 毫秒）。

### 3.3 评审定位到具体版本场景

1. 在 `review-log.md` 里找到那条评价 ⇒ 拿到**版本 SHA** 与**场景名**；
2. 用 SHA 定位代码：`git show <SHA>`（SHA 是仓库里真实存在的 commit）；
3. 用场景名定位输入计划：`island-builder/scenes.json` 的 `scenes[].plan`
   （哪个帧做了什么）；
4. 用帧号定位画面：`trajectory/frames/frame-<帧号>.png`，
   同时在 `trajectory/events.jsonl` 里取同一帧的 `input` 与 `visible_action`
   ⇒ ⇒ **画面、操作、结果**三者对得上。

### 3.4 核对交付物与授权

```bash
python3 scripts/verify_delivery.py     # 7 项交付物逐项核对
python3 scripts/verify_trajectory.py   # 三要素齐备 + 时间码对齐
python3 scripts/verify_sources.py      # 来源 / 授权 / 指纹
python3 scripts/verify_config.py       # 参数没写死 + 两份配置一致
python3 tests/run_tests.py             # 9 条验收测试
```

## 4. 验收标准 ↔ 测试

| 验收标准 | 测试函数 |
| --- | --- |
| 1. 交付一套「独立中型项目·试玩评审」材料并附结构/格式说明 | `test_ac1_bundle_complete_and_format_documented`、`test_ac1_order_doc_acceptance_mapping_and_reproducible` |
| 2. 工程能运行 / 轨迹三要素可对齐 / 评审可定位到版本场景 | `test_ac2_engine_runs_deterministically_across_scenes`、`test_ac2_trajectory_three_elements_aligned`、`test_ac2_reviews_locate_version_and_scene`、`test_ac2_config_driven_and_no_hardcoded_tunables`、`test_ac2_web_export_serves_on_documented_port_and_matches_python` |
| 3. 写明可供量 | `test_ac3_supply_capacity_quantified` |
| 4. 附来源与授权说明 | `test_ac4_sources_and_licensing_traceable` |

## 5. 偏差说明（对投标 §3 兜底条款的引用）

投标方案写的是 Godot 4.3（C#）+ FFmpeg。**构建环境实测两者都没有**
⇒ ⇒ 按 §3 的兜底条款落地：

| 投标 §3 的兜底 | 本单落地 |
| --- | --- |
| Godot 4.3 不可用 ⇒ 提供 `web-export/` 同构 HTML5 构建 | 已提供：`web-export/`（与 Python 核心**同构**，摘要逐字段可比对） |
| FFmpeg 缺位 ⇒ 提供逐帧 PNG 序列并保留 JSON Lines 时间戳对齐标注 | 已提供：`trajectory/frames/`（180 张 PNG）+ `events.jsonl` 的 `t_ms` + MPC 时间码（偏差 0 毫秒） |

**没有降级的地方**：三要素（画面 / 操作 / 结果）逐帧齐全、时间码对齐 ≤ 33 毫秒、
评审可定位到版本与场景 —— 这三条是硬验收口径，兜底不影响它们。
