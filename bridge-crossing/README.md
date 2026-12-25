# 渡桥（bridge-crossing）· 限时渡桥 · 困难

一套可运行、可测试、可回放的休闲小品游戏工程（订单 16644 / #07632）。
10 秒内跨过 5 个缺口：每个缺口有 4 块候选桥板，**只有 1 块同时满足跨距与承重**；
错选扣 750 ms、越界/不可用索引扣 250 ms，每 2 秒潮汐会交换两块可用桥板的位置。

- 引擎与测试：Python 3.12 标准库（无第三方依赖、无 ORM/数据库/网络服务）
- 可玩前端：HTML5 Canvas（`web/`，无外部 CDN、无构建步骤）
- 渲染/视频：纯标准库软件渲染 → 逐帧 PNG → H.264 MP4（`trajectory/run-001.mp4`）
- 轨迹：`trajectory/events.jsonl`（逐帧 `frame` / `input` / `visible_action` / `result_state`）

## 快速开始

环境：Linux x86_64，Python 3.12.3（开发与实测版本），`unittest`（标准库），`jq` 1.6（可选），
Node.js 18+（仅可选 JS 对拍），ffmpeg 仅在**重录视频**时需要（校验已提交 MP4 不需要）。
无服务端进程、无数据库；`web/` 版可选静态服务端口 **8000**。

```bash
# 1) 无头冒烟（空闲超时 + 脚本通关）
PYTHONDONTWRITEBYTECODE=1 python3 bridge-crossing/tests/run_smoke.py

# 2) 全量测试（从仓库根目录执行）
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . -v

# 3) 8 项交付校验（纯 Python，无需 ffmpeg）
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify_delivery.py --root bridge-crossing --trajectory trajectory/run-001.mp4

# 4) 可选：浏览器试玩（端口 8000 与下方 URL 一致）
python3 -m http.server 8000 --directory bridge-crossing/web
# 打开 http://127.0.0.1:8000/ ，按键 1/2/3/4 选桥板，R 重开
```

## 目录树

```text
bridge-crossing/
├── README.md                 本文件：结构、格式定义、回放与评审定位
├── design-draft.md           设计草案：玩法规则/难度调节表/操作映射/失败条件
├── scenes.json               场景注册表：main(seed=7632)、smoke(seed=1)
├── config/
│   ├── game.json             当前困难级参数（唯一参数载体）
│   ├── game.rollback.json    回滚基线参数
│   ├── planks.json           4 种桥板属性 + 4 类缺口需求（唯一解）
│   └── parameters.md         参数载体/生效方式/回滚步骤/AST 审计说明
├── engine/                   纯标准库引擎
│   ├── config.py             配置加载、环境变量覆盖、校验
│   ├── rng.py                SplitMix64 确定性随机（与 JS 逐位一致）
│   ├── level.py              关卡计划、PickPlank、潮汐
│   ├── rules.py              RunLevel / on_frame / 快照与 visible_action
│   ├── replay_trace.py       events.jsonl 读写、schema、33ms 对齐检查
│   ├── replay.py             按输入重放并逐帧比对
│   ├── png.py / font.py      纯标准库 PNG 编码、5x7 点阵字体
│   ├── renderer.py           软件渲染器（320x180 RGB）
│   ├── layout.py             角色屏幕轨迹几何（像素，非玩法参数）
│   └── mp4_meta.py           纯标准库 MP4 box 解析（校验视频帧数/帧率）
├── web/                      HTML5 Canvas 可玩版
│   ├── index.html / style.css / game.js
│   └── config.js             由 scripts/sync_config.py 从 JSON 生成
├── assets/
│   ├── manifest.json         6 个素材的 sha256/尺寸/时长/许可证/来源
│   ├── NOTICE.md             素材来源与 CC0 声明
│   ├── textures/plank_{oak,pine,steel,bamboo}.png
│   └── sounds/{pick,tide}.wav
└── tests/
    ├── run_smoke.py          无头冒烟
    └── parity_test.js        浏览器核心与 Python 引擎逐帧对拍（Node）
```

仓库根目录：`THIRD_PARTY.md`（来源与授权）、`supply-capacity.md`（可供量）、`review-log.md`（试玩评审）、
`repo-log.md`（8 条版本历史）、`trajectory/`、`scripts/`、`tests/`（unittest）。

## 格式定义

### `trajectory/events.jsonl`（逐帧事件流，主轨迹）

每行一个 JSON 对象，**字段不允许为 null**（`input` 无操作时为 `[]`）。`run-001` 共 87 帧（0..86），
第 80 帧通关后第 81..86 帧为冻结帧。

| 字段 | 类型 | 含义 |
|---|---|---|
| `run` | string | 轨迹 ID（`run-001` / `run-002-timeout`） |
| `frame` | int | 帧序号，从 0 连续递增，与视频第 `frame` 帧、`frame_%04d.png` 一一对应 |
| `t_ms` | number | 帧时间码 `round(frame * 1000 / fps, 3)`（30fps 下与视频 PTS 误差 ≤ 0.0003 ms） |
| `fps` | int | 30 |
| `scene` / `seed` | string / int | 场景名（`scenes.json`）与随机种子（7632） |
| `elapsed_ms` / `remaining_ms` | number | 已用时间（基时+罚时）与剩余时间（下限 0） |
| `input` | string[] | 本帧操作，如 `["pick:2"]`；无操作为 `[]`；终态后仍记录尝试输入以证明冻结 |
| `visible_action` | string | 本帧可见动作，如 `level_start`、`plank_placed:gap=0:index=2:plank=pine`、`plank_rejected:...`、`pick_invalid:index=9:reason=out_of_range:penalty_ms=250`、`tide_swapped:gap=0:a=2:b=3`、`bank_reached:...`、`timeout:...`、`input_frozen:attempted=pick:0`、`frozen_idle`、`walking:gap=0`、`idle` |
| `result_state` | string | `playing` / `win` / `fail`（终态后不再变化） |
| `frozen` | bool | 终态后为 `true`（输入冻结） |
| `slot` / `bridge` | int / array | 当前缺口序号（0..5）与桥面已铺桥板类型 ID 数组 |
| `penalty_ms` | int | 累计罚时 |
| `gap_need` | object | 当前缺口需求：`span_min_m`、`span_max_m`、`load_min_kg`、`required` |
| `options` | array | 4 个候选：`index`、`plank`、`span_m`、`load_kg`、`available` |
| `character_x` | number | 角色屏幕横坐标（像素，渲染输入） |
| `version` / `config_sha256` | string | 录制时的引擎 git SHA 与生效配置指纹 |

### 其它格式

- `trajectory/inputs.jsonl`：`{"frame": k, "input": [...]}`，与 `events.jsonl` 等长（含冻结帧尝试）。
- `trajectory/manifest.json`：`config`（完整生效参数）、`config_sha256`、`engine_version`、`recorded_at`，
  以及 `runs.run-001` / `runs.run-002-timeout` 的 events/inputs/video/frames 路径、字节数、sha256、
  视频元数据（codec/宽高/fps/sample_count/duration_ms）和对齐指标。
- `trajectory/run-001.mp4`：H.264（`avc1`）320x180，30 fps，87 帧，时长 2900.0 ms，无音轨。
- `trajectory/frames/frame_0000.png` .. `frame_0086.png`：与 `events.jsonl` 逐帧对应的 320x180 RGB PNG。
- `trajectory/events-timeout.jsonl` / `run-002-timeout.mp4`：空闲超时轨迹（308 帧，第 301 帧 10033.333 ms 判负）。
- `config/game.json`：见 `config/parameters.md`；`assets/manifest.json`：见 `assets/NOTICE.md` 与 `THIRD_PARTY.md`。
- `review-log.md`：8 列 Markdown 表（`id, version_sha, scene, problem_type, repro_steps, status, fixed_in_sha, note`）。

## 回放与评审定位

1. **看视频**：用 VLC / 浏览器打开 `trajectory/run-001.mp4`，第 `n` 帧画面对应 `events.jsonl` 第 `n` 行
   （`t_ms = n * 1000 / 30`，实测最大偏差 0.0003 ms）；`trajectory/frames/frame_%04d.png` 可逐帧放大核对。
2. **重放校验**（无需 ffmpeg）：`engine.replay.replay_events()` 用 `events[*].input` 重跑引擎，
   逐帧比对 `result_state`、`visible_action`、`slot`、`bridge`、`penalty_ms`、`character_x`、`elapsed_ms`；
   实测 run-001 87/87 帧、run-002 308/308 帧一致，错误率 0.0。
3. **定位版本与场景**：每条事件带 `version`（引擎 git SHA）与 `scene`；`review-log.md` 每条评价带
   `version_sha`（发现问题的版本）、`scene` 与 `fixed_in_sha`（修复版本），均可用
   `git cat-file -e <sha>^{commit}` 在仓库历史中核验。
4. **一键校验**：
   ```bash
   python3 scripts/verify_delivery.py --root bridge-crossing --trajectory trajectory/run-001.mp4
   # 兼容投标命令写法：--trajectory trajectory/run-001.mpc 会解析到同名 .mp4 并打印 [note]
   ```
5. **测试**：从仓库根目录 `python3 -m unittest discover -s tests -t . -v`；单测文件在根 `tests/`。

## 参数与回滚

所有平衡参数只存在于 `config/*.json`；`engine/level.py` 与 `engine/rules.py` 中 0 个硬编码平衡字面量
（`scripts/ast_audit.py` AST 扫描）。环境变量 `BRIDGE_<FIELD>` 对下一次 `RunLevel` 立即生效，无需重启；
回滚见 `config/parameters.md`（`BRIDGE_CONFIG=bridge-crossing/config/game.rollback.json` 或覆盖 `game.json` 后
重跑 `python3 scripts/sync_config.py`）。

## 偏差说明（相对投标方案）

- 投标写的是 Godot 4.3 C#；本环境无 Godot/.NET，交付改为 **Python 3.12 标准库引擎 + HTML5 Canvas 可玩版**，
  保留 `RunLevel` / `OnFrame(on_frame)` / `PickPlank` 命名与同一玩法规则，可无头运行、可测试、可浏览器试玩。
- 投标写的是 “MPC 视频”；交付为 **MP4（H.264/avc1）** `trajectory/run-001.mp4`（VLC/浏览器可播），
  并保留 `--trajectory ...run-001.mpc` 兼容解析。
- ffmpeg 仅用于录制时把 PNG 帧编码为 MP4，不在仓库内分发；复核 MP4 只需 Python 标准库（`engine/mp4_meta.py`）。
- 素材为程序化自生成（CC0-1.0），无第三方商业素材。

## 素材与授权

6 个素材（4 PNG + 2 WAV）均由 `scripts/build_assets.py`（seed 16644）生成，CC0-1.0，逐文件 sha256 见
`assets/manifest.json`。代码与素材来源、AI 训练/评测/改写加工授权声明见仓库根 `THIRD_PARTY.md`。
