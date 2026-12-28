# 塔线防区 Tower Line Defense — 工程结构与格式说明

本目录是「独立中型项目·可运行游戏工程」交付物（订单 16649）。
Godot 4.3 工程与 `web-export/` 同构 HTML5 构建共享同一套确定性整数模拟和同一份配置。

## 1. 技术栈与环境

- 游戏引擎：Godot 4.3（GDScript，GL Compatibility），入口 `main.tscn` / `main.gd`。
- 兜底运行环境：HTML5 Canvas + 原生 JS（`web-export/`），Node.js 18 无头运行器 `run_headless.js`。
- 工具与测试：Python 3.12.3（标准库脚本）、pytest 9.2.0、jq 1.7（可选）；无数据库、无 ORM（不适用）。
- 运行平台记录：Ubuntu 24.04.4 LTS（x86_64），Node v18.19.1，Python 3.12.3，pytest 9.2.0。

## 2. 快速开始（可在全新空环境复查）

```bash
# 1) Python 环境（仅 pytest 一个第三方依赖）
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# 2) 跑验收测试（7 项）
pytest -q tests/test_alignment.py

# 3) 单项校验脚本
python3 scripts/check_supply.py
python3 scripts/verify_sources.py
python3 scripts/check_config.py
python3 scripts/versioning.py verify

# 4) 无头运行游戏并输出事件流（Node 18）
node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/events.jsonl --summary-out /tmp/summary.json

# 5) 浏览器游玩 / 回放：固定端口 8137（与 scripts/serve_web.py 的 DEFAULT_PORT 一致）
python3 scripts/serve_web.py            # 等价于 PORT=8137 python3 scripts/serve_web.py
# 打开 http://127.0.0.1:8137/web-export/index.html
# 可用环境变量 PORT 覆盖端口；回放读取 http://127.0.0.1:8137/trajectory/events.jsonl

# 6) Godot 4.3（可选）：godot --path tower-defense
#    无头模拟：godot --headless --path tower-defense -- --simulate --plan=run-001 --out=/tmp/godot-events.jsonl
```

重新生成派生文件（均应输出确定性字节）：

```bash
python3 scripts/gen_assets.py
python3 scripts/gen_trajectory.py
python3 scripts/gen_review.py
```

## 3. 目录树与文件说明

```text
tower-defense/
├── project.godot              # Godot 4.3 工程配置（主场景 res://main.tscn，768x576，gl_compatibility）
├── main.tscn                  # 场景 main.tscn：Node2D + main.gd
├── main.gd                    # 入口：RunSession(seed) / OnFrame(dt) / EndSession(reason) / SpawnWave / 渲染 / 输入
├── wave_logic.gd              # 波次逻辑 SpawnWave(n) 与难度曲线（1..10 波，越界结束会话）
├── event_recorder.gd          # 帧事件记录器（五字段 JSON Lines + ts_ms 计算 + visible_action 生成）
├── config/game_config.json    # 全部可调参数（波次/敌人/塔/场景/环境变量映射），无硬编码
├── config/input_plan.json     # 确定性演示输入计划（run-001 / crossroad-probe / core-probe）
├── assets/                    # 自研素材：8 PNG + 4 WAV + 2 SVG（见 SOURCES.md）
├── web-export/                # 同构 HTML5 构建：index.html / main.js / style.css / engine.js / wave_logic.js / event_recorder.js / run_headless.js
├── trajectory/
│   ├── events.jsonl           # 逐帧事件流（707 帧，run-001）
│   ├── frames/frame-0000.png … frame-0706.png   # 逐帧 PNG（192x144）
│   ├── run-001.mpc            # MPC1 定时帧容器（707 帧 + ts_ms 时间码索引）
│   └── manifest.json          # 帧数/时间差/校验和清单
├── design-draft.md            # 设计草案：玩法规则、难度曲线、操作映射、胜负条件、场景清单
├── CHANGELOG.md               # 版本历史：10 条记录（日期/作者/摘要/涉及文件/version_sha）
├── SOURCES.md                 # 来源与授权说明（素材/代码/工具逐条）
├── review-log.md              # 试玩评审（version_sha + scene_name + problem_type + repro_steps + note）
├── supply-capacity.md         # 可供量说明（月可供量/单套周期/当前单交付/修订轮次）
└── README.md                  # 本文件：结构/格式说明、回放方法、评审定位步骤
```

仓库根另有：`scripts/`（生成与校验脚本）、`tests/test_alignment.py`（7 项验收测试）、`docs/orders/16649.md`（订单交付说明与验收映射）。

## 4. 文件格式定义

### 4.1 `trajectory/events.jsonl`

每行一个 JSON 对象，一帧一行；五字段（`frame`、`input`、`visible_action`、`result_state`、`ts_ms`）必填：

| 字段 | 类型 | 定义 |
| --- | --- | --- |
| `frame` | int | 帧序号，从 0 连续递增 |
| `ts_ms` | int | 该帧时间码（毫秒）= round(frame×1000 / tick_rate_hz)；30 Hz 下为 0,33,67,100,… |
| `input` | string | 玩家输入：`none` / `build:<type>@<x>,<y>` / `quit`，同帧多个用 `;` 连接 |
| `visible_action` | string | 画面摘要：`draw|scene=…|wave=…|wave_state=…|base_hp=…|gold=…|score=…|towers=N|enemies=N|fx=…`；对应同帧 `frames/frame-XXXX.png` 与 MPC 帧 |
| `result_state` | string | 结果状态枚举：`running` / `enemy_reached_core` / `wave_cleared` / `victory` / `defeat` / `manual_quit` |
| `scene_name` | string | 场景名：`gate-01` / `crossroad-02` / `core-03` |
| `version_sha` | string | 版本快照号（对应 `CHANGELOG.md` 的 `version_sha`） |
| `seed` | int | 随机种子（决定敌人 HP 90%–110% 波动） |
| `state` | object | 绘制/复核状态：`wave`、`wave_state`（spawning/gap/idle）、`base_hp`、`gold`、`score`、`enemies`（`[id,hp,pos,slow_frames,slow_percent]`）、`towers`（`[id,type,x,y,cooldown]`）、`fx`（本帧效果列表，如 `spawn:3`、`shot:1->3`、`kill:3`、`leak:28`、`wave_clear:1`、`reject:no_gold:…`、`end:victory`） |

### 4.2 `trajectory/run-001.mpc`（MPC1 容器）

FFmpeg 的 `mpc` 编解码器是 Musepack 音频，且本环境无 FFmpeg 6，故采用自描述的 MPC1（Motion Picture Container）：

| 偏移 | 长度 | 内容 |
| --- | --- | --- |
| 0 | 4 | 魔数 `MPC1` |
| 4 | 4 | 头部长度（uint32 小端） |
| 8 | header_len | UTF-8 JSON：`format,version,fps,width,height,frame_count,duration_ms,scene_name,version_sha,seed,frames[]`；每项 `{frame,ts_ms,offset,length,sha256}`（offset 相对 payload 起点） |
| payload | 变长 | 依序拼接的 707 个 PNG（192×144 RGB） |

读取/解包：`python3 scripts/mpc_format.py tower-defense/trajectory/run-001.mpc /tmp/frames_out`。
`mpc.frames[i].ts_ms` 与 `events.jsonl[i].ts_ms` 一一对应（实测最大差 0 ms ≤ 33 ms）。

### 4.3 `review-log.md`

表格列：`id`、`version_sha`（对应 CHANGELOG 行）、`scene_name`（对应 `config/game_config.json` 的 scenes 键）、`problem_type`、`repro_steps`（复现命令 + `plan=… frame=…`）、`note`（定位帧 `frame=… result_state=…` 与结论）。

### 4.4 `CHANGELOG.md`

表格列：`version`、`date`、`author`、`version_sha`、`summary`、`files`；`version_sha = sha256("version|date|author|summary|file1;file2;…")[:12]`，由 `scripts/versioning.py verify` 校验；最新行写入 `version.json`。

### 4.5 `config/input_plan.json`

`plans.<name> = {scene, seed, description, actions[]}`；`actions` 项为 `{frame, action:"build", tower, cell:[x,y]}` 或 `{frame, action:"quit"}`。

### 4.6 `config/game_config.json` 参数载体

| 参数键 | 默认值 | 环境变量覆盖 | 生效方式 / 回滚值 |
| --- | --- | --- | --- |
| `tick_rate_hz` | 30 | `TD_TICK_RATE_HZ` | 会话启动读取；回滚=30 |
| `max_waves` | 10 | `TD_MAX_WAVES` | 会话启动读取；回滚=10 |
| `base_hp` | 100 | `TD_BASE_HP` | 会话启动读取；回滚=100 |
| `wave_gap_frames` | 20 | `TD_WAVE_GAP_FRAMES` | 会话启动读取；回滚=20 |
| `enemy_hp_base` | 16 | `TD_ENEMY_HP_BASE` | 会话启动读取；回滚=16 |
| `spawn_interval_frames` | 5 | `TD_SPAWN_INTERVAL_FRAMES` | 会话启动读取；回滚=5 |
| `max_frames` / `leak_damage` / `wave_base_enemies` / `enemy_hp_wave_growth` / `enemy_hp_variance_percent_min/max` / `score_*` / `gold_*` | 见文件 | — | 改文件后重启进程生效；回滚=文件内默认值 |
| `towers.<type>.*` / `scenes.<name>.*` | 见文件 | — | 改文件后重启进程生效；回滚=文件内默认值 |

环境变量为进程级覆盖，优先级高于配置文件；取消环境变量即回滚。修改配置/环境变量在 Godot 需重启进程，在 web-export 需新建 `Session`（浏览器点击“开始/重开”）。

## 5. 回放方法

1. 浏览器（推荐）：`python3 scripts/serve_web.py`，访问 `http://127.0.0.1:8137/web-export/index.html`；点击“加载回放”读取 `trajectory/events.jsonl`，滑块/播放逐帧显示画面（canvas 绘制 `state`）、`input`、`result_state`、`ts_ms` 与完整帧 JSON。
2. 命令行逐帧图片：`python3 -m http.server 8137 --directory tower-defense` 后访问 `/trajectory/frames/frame-0000.png`…；或用 `scripts/mpc_format.py` 从 `run-001.mpc` 解包。
3. 用任意 JSONL 工具核对：`jq -c 'select(.frame==706)' tower-defense/trajectory/events.jsonl`。

## 6. 评审定位步骤

1. 在 `review-log.md` 取一条记录，得到 `version_sha` 与 `scene_name`。
2. 在 `CHANGELOG.md` 按 `version_sha` 找到唯一版本行（`scripts/versioning.py verify` 保证唯一）；`scene_name` 在 `config/game_config.json` 的 `scenes` 中唯一定位路径/难度参数。
3. 按 `repro_steps` 运行 `run_headless.js --plan <名>`，按 `note` 中 `frame=…` 在输出 JSONL 中定位该帧，核对 `result_state` 与 `visible_action`；`run-001` 可直接在 `trajectory/run-001.mpc` 用同帧号/`ts_ms` 对齐画面。
