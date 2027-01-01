# BrickFall 崩落砖块 · 可运行游戏工程（移动端 · 中等）

竖屏单机打砖块游戏工程，交付物包含：Godot 4.3 工程源码、Web 兜底可玩导出、
15 个自研素材、8 条版本历史、设计草案、60 fps 逐帧游玩轨迹（JSONL + MPC/1 + PNG 帧序列）、
5 条可定位的试玩评审记录、结构/格式说明与可供量说明。

## 1. 技术栈与环境

| 项 | 版本 / 说明 |
|---|---|
| 引擎（主工程） | Godot 4.3，GDScript（`project.godot` 声明 `4.3` + `Mobile`） |
| 兜底可玩导出 | 原生 HTML5 Canvas + ES5 JavaScript（无第三方库） |
| 参考/校验实现 | Python 3.12.3（仅标准库；ORM/数据库：无） |
| 测试 | Python 3 标准库零依赖：`python3 -m tests.run_tests -v`（8 项）；pytest 9.2.0 为可选工具（无需 Pillow） |
| 辅助工具 | Node.js 18.19.1（仅用于 Web 内核 headless 复核）；jq 1.6 可选 |
| 录制/回放 | 内置 MPC/1 容器（无需 FFmpeg）；FFmpeg 6 可选，未使用 |
| 运行平台 | Linux（构建/验证环境）；Web 导出适配 Android/iOS 浏览器竖屏 |
| 网络依赖 | 无；全部数据由固定种子虚构生成 |

> 构建环境未安装 Godot 4.3 与 Android 模拟器，因此「工程能运行」通过两条可复核路径验证：
> ① Python 参考引擎与 JS Web 内核逐帧一致（1,403/1,403 帧完全相等）；
> ② `web-export/index.html` 可在任意现代浏览器运行与回放。Godot 工程文件按 4.3 语法提供，
> 未在本环境实机启动——偏差已在此说明。

## 2. 快速开始（从仓库根目录执行）

```bash
# 1) 重新生成素材（15 个，固定种子 20261014）
python3 scripts/gen_assets.py

# 2) 重新生成轨迹（events.jsonl + frames/*.png + run-001.mpc，固定种子 20261001）
python3 scripts/simulate.py

# 3) 由 config.json 生成浏览器配置（修改配置后需重跑）
python3 scripts/gen_web_config.py

# 4) 交付物预检（预期输出见 §6）
python3 scripts/verify_deliverables.py --project brickfall/

# 5) 跑测试（零依赖；有 pytest 时也可用 python3 -m pytest tests/ -v）
python3 -m tests.run_tests -v

# 6) Web 版运行（端口固定 8000，与下文连接串一致）
python3 -m http.server 8000
# 浏览器打开 http://localhost:8000/brickfall/web-export/index.html
# 点击「开始游戏」试玩（触屏拖动 / ←→），或「回放轨迹 run-001」逐帧回放

# 7) Web 内核 headless 复核（Node 18+）
node brickfall/web-export/game.js --headless
# 可选：--seed N --max-frames N --fps N --events（输出 JSONL 与 events.jsonl 同构）

# 8) 校验 MPC 回放容器（可选抽取为浏览器可播页面）
python3 scripts/play_mpc.py --mpc brickfall/trajectory/run-001.mpc
python3 scripts/play_mpc.py --mpc brickfall/trajectory/run-001.mpc --extract /tmp/brickfall_replay
```

Godot 4.3 环境：用编辑器打开 `brickfall/project.godot`，主场景 `Main.tscn`，
`F5` 运行；日志开关 `BRICKFALL_LOG=1`（写 `res://trajectory/events.jsonl`），
种子覆盖 `BRICKFALL_SEED=<int>`。Android 导出：项目设置 → Android，竖屏（已设
`window/handheld/orientation=1`），未在本环境构建 APK。

## 3. 目录结构（8 项交付物）

```
brickfall/
├── project.godot            # Godot 4.3 移动端工程配置（360x640 竖屏）
├── Main.tscn                # 主场景（挂 main.gd）
├── main.gd                  # 入口：加载 config、输入、主循环、绘制
├── game_logic.gd            # 核心玩法：RunSession/ApplyInput/OnFrame/EndSession
├── frame_logger.gd          # 逐帧写 events.jsonl（frame/input/result_state/ts_ms）
├── config.json              # 唯一的玩法参数载体（见 §5）
├── engine/                  # Python 参考引擎（仅标准库）
│   ├── config.py            #   配置加载 + 环境变量覆盖
│   ├── sim.py               #   与 game_logic.gd 同构的确定性核心
│   ├── render.py            #   stdlib 调色板 PNG 帧渲染器
│   └── mpc.py               #   MPC/1 读写
├── web-export/              # HTML5 兜底可玩导出（index.html + game.js + app.js + config.js）
├── assets/                  # 10 PNG + 3 WAV + 2 SVG + manifest.json
├── trajectory/
│   ├── events.jsonl         # 游玩轨迹事件流（1,403 行）
│   ├── frames/frame_0000.png ... frame_1402.png   # 逐帧画面（180x320）
│   └── run-001.mpc          # MPC/1 自包含回放容器（内嵌全部帧）
├── design-draft.md          # 设计草案（规则/难度/触控/胜负/场景清单）
├── CHANGELOG.md             # 8 条版本历史（version_sha/日期/摘要/文件）
├── review-log.md            # 5 条试玩评审（version_sha/scene_name/problem_type/repro_steps/note）
├── SOURCES.md               # 15 项素材 + 代码的来源/版权/许可证
├── supply-capacity.md       # 可供量（月供 12 套、单套 1.1 工作日）
└── README.md                # 本文件：结构/格式/复现/定位说明
```

配套：`scripts/`（生成/校验/回放脚本）、`tests/`（验收测试）、`docs/orders/16666.md`（订单交付说明）。

## 4. 文件格式定义

### 4.1 `trajectory/events.jsonl`（每行一个 JSON 对象，UTF-8）

| 字段 | 类型 | 定义 |
|---|---|---|
| `frame` | int | 从 0 递增的帧号（60 fps 固定步长） |
| `input` | object | `{"dx": -1\|0\|1}`：该帧施加的挡板输入 |
| `result_state` | object | 该帧结束后的完整画面/结果状态：`ball`[x,y]、`vel`[vx,vy]、`paddle`(x)、`bricks_alive`(位图 bit i=row*7+col)、`bricks_tough`(位图，剩余 2 血砖块)、`score`、`status`(`running`/`win`/`lose`/`timeout`) |
| `ts_ms` | float | 帧时间戳（ms）= `frame × 1000 / 60`，保留 3 位小数，统一 round-half-up |

三要素对齐关系：`frame`（时间）× `input`（操作）× `result_state`（画面/结果）。

### 4.2 `trajectory/run-001.mpc`（MPC/1，JSON）

```json
{
  "format": "MPC/1",
  "meta": {"run_id":"run-001","scene_name":"Main","version_sha":"03a5f1cbffde",
           "seed":20261001,"fps":60,"dt_ms":16.667,"logical_width":360,"logical_height":640,
           "width_px":180,"height_px":320,"frame_count":1403,"final_status":"win",
           "end_reason":"win","final_score":430,"generator":"scripts/simulate.py"},
  "frames": [{"frame":0,"tc_ms":0.0,"timecode":"00:00:00.000","input":{"dx":0},
              "result_state":{...},"png_base64":"...","png_sha256":"..."}]
}
```

`tc_ms` 与 `events.jsonl` 的 `ts_ms` 一一相等；`timecode` 为 `HH:MM:SS.mmm`。
`frames/*.png` 为同帧的 8-bit 调色板 PNG（180×320），可作为无 FFmpeg 时的逐帧兜底。

### 4.3 `review-log.md`

每条记录字段：`version_sha`（必须在 `CHANGELOG.md` 中）、`scene_name`（必须在
`design-draft.md` §6 场景清单中）、`problem_type`、`repro_steps`、`note`。

### 4.4 `assets/manifest.json`

列出 15 项素材的 `path`、`type`、`bytes`、`sha256`、`license`、`source`、`generator`、`asset_seed`。

## 5. 参数载体、生效方式与回滚

- **载体**：`brickfall/config.json`（唯一来源）。玩法数值位于 `game.*`，轨迹/版本位于 `trajectory.*`。
  `web-export/config.js` 由 `scripts/gen_web_config.py` 从它生成；Godot 由 `main.gd` 读取 `res://config.json`；
  Python 由 `engine/config.py` 读取。
- **无硬编码证明**：`python3 scripts/ast_scan_config.py` 用 Python `ast` 扫描 `engine/*.py`，
  并扫描 `game_logic.gd` / `web-export/game.js`，确认玩法参数数值只出现在 `config.json` / 生成的 `config.js` 中
  （见 §6 实测输出）。
- **生效方式**：
  - Python CLI/模拟：下次运行即生效，无需重启服务；环境变量覆盖 `BRICKFALL_CONFIG`（配置文件路径）、
    `BRICKFALL_SEED`、`BRICKFALL_MAX_FRAMES`、`BRICKFALL_FPS`（进程启动时读取一次）。
  - Web：修改 `config.json` 后跑 `python3 scripts/gen_web_config.py`；运行时可用 URL 参数
    `?seed=20261001&maxFrames=1500&fps=60` 临时覆盖（在 `app.js` 加载时读取一次）。
  - Godot：`main.gd::_ready()` 读取 `res://config.json`；`BRICKFALL_SEED` 覆盖种子，`BRICKFALL_LOG=1` 打开日志。
- **回滚值**（默认值，改坏时改回或 `git checkout -- brickfall/config.json`）：
  `width=360, height=640, fps=60, max_frames=1500, paddle_width=72, paddle_height=12, paddle_y=600,
  paddle_speed=9, paddle_deadzone=4, ball_radius=6, ball_speed=13, launch_vx_factor=0.5,
  bounce_max_factor=0.75, brick_rows=4, brick_cols=7, brick_width=38, brick_height=18,
  brick_left=41, brick_top=72, brick_gap_x=2, brick_gap_y=2, brick_hp_choices=[1,1,1,1,2],
  score_per_hit=10, score_clear_bonus=100, render_scale=0.5,
  trajectory.seed=20261001, trajectory.version_sha=03a5f1cbffde`。
  环境变量回滚：`unset BRICKFALL_CONFIG BRICKFALL_SEED BRICKFALL_MAX_FRAMES BRICKFALL_FPS`。

## 6. 实测验证记录

命令与原始输出（Python 3.12.3 / 仅标准库 / Node 18.19.1 / Linux）：

```text
$ python3 scripts/verify_deliverables.py --project brickfall/
8 passed, 0 failed; all fields aligned; review records locatable
```

```text
$ python3 -m tests.run_tests -v
8 passed, 0 failed, 0 skipped
（8 项逐条 ok 输出见 docs/orders/16666.md §6）
```

```text
$ node brickfall/web-export/game.js --headless
{"frames":1403,"status":"win","end_reason":"win","score":430,"final_result_state":{"ball":[62.875,86],"vel":[8.125,-10.148],"paddle":63,"bricks_alive":0,"bricks_tough":0,"score":430,"status":"win"}}
```

轨迹关键实测值：
- 事件帧数 1,403；四字段缺失 0；`ts_ms` 最大偏差 0.000333 ms（≤33 ms）。
- MPC 帧数 1,403；`tc_ms` 与 `events.jsonl` `ts_ms` 最大偏差 0.000 ms；PNG sha256 不匹配 0 帧。
- 逐帧重放比对：错误帧 0 / 1,403（错误率 0.000%），最终 `status=win`、`score=430`。
- Python 与 JS 事件流逐帧全等：1,403 / 1,403 帧。

## 7. 回放与评审定位步骤

1. 打开 `review-log.md`，任选一条记录，记下 `version_sha` 与 `scene_name`。
2. 在 `CHANGELOG.md` 中按 `version_sha` 查到版本行（如 `03a5f1cbffde` → v0.8.0）。
3. 在 `design-draft.md` §6 场景清单中按 `scene_name` 查到场景（如 `Main`）。
4. 按 `repro_steps` 定位帧号：在 `trajectory/events.jsonl` 第 `frame+1` 行，或
   `run-001.mpc.frames[frame]`，核对 `frame` / `input` / `result_state` / `ts_ms`。
5. 画面回放：浏览器打开 `/brickfall/web-export/index.html` 点「回放轨迹 run-001」；
   或 `python3 scripts/play_mpc.py --mpc brickfall/trajectory/run-001.mpc --extract DIR` 生成可播页面。
