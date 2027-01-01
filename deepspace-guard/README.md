# 深空守卫 Deep Space Guard — 移动端·困难·可运行游戏工程（订单 16669）

竖屏 360×640 单指触控弹幕生存游戏。主工程为 Godot 4.3（GDScript，`main.tscn`），
并附带零构建依赖的 HTML5 Canvas 兜底运行时（`web-export/`），以及 Python/Node 可复核的
确定性游戏核心、3 条游玩轨迹、逐帧 PNG 序列与试玩评审记录。

## 技术栈与环境版本

| 项 | 版本 / 说明 |
| --- | --- |
| 主引擎 | Godot 4.3（GDScript；`project.godot` config_version=5，renderer mobile，竖屏 orientation=1） |
| 兜底运行时 | HTML5 Canvas + Pointer Events（原生 JS，无 npm 依赖）；Node v18.19.1 可无头回放 |
| 工具/测试 | Python 3.12.3（标准库 unittest / json / zlib / ast；无第三方 pip 依赖）；Node v18.19.1 |
| ORM / 数据库 | 无（文件型 JSON / JSONL，无数据库、无网络、无外部账号） |
| 运行平台 | Linux 6.8.0-100-generic x86_64（证据环境） |
| 实测运行 | Godot 4.3 本机实跑：`godot --headless --path ./deepspace-guard --quit-after 3` 退出码 0（0.25s）；`validate_delivery.py` → `godot_project: passed (godot_headless)`；`ffmpeg` 缺失时以 `trajectory/frames/*.png` + manifest 时间戳核验 |

## 目录树

```
deepspace-guard/
├── project.godot                  # Godot 4.3 工程入口配置（main_scene=res://main.tscn，竖屏 360x640）
├── main.tscn                      # 主场景 main（根节点 Main + Menu/BossLayer/EndScreen/TouchInput）
├── export_presets.cfg             # Android / iOS 导出预设（portrait）
├── README.md                      # 本文件：结构/格式说明、启动与回放、评审定位
├── SOURCES.md                     # 18 个素材逐文件来源/版权/proprietary 许可/sha256
├── CHANGELOG.md                   # 10 个版本提交与 10 个 git tag（v0.1.0 ~ v1.0.0）
├── design-draft.md                # 设计草案：规则、触控、难度曲线、胜负、场景表
├── supply-capacity.md             # 可供量说明（月供 6 套、单套 2 天、本单 1 套、覆盖 4 类）
├── review-log.md                  # 试玩评审（version_sha + scene_name + trajectory_ref）
├── config/
│   ├── game_config.json           # 唯一参数载体（所有玩法数值）
│   └── README.md                  # 参数生效方式、环境变量、回滚值与无硬编码说明
├── scenes/
│   ├── menu.tscn                  # menu 场景（标题 + START 按钮）
│   ├── boss.tscn                  # boss 叠加层（警示框）
│   └── end.tscn                   # end 场景（胜负标签 + RETRY 按钮）
├── scripts/                       # Godot GDScript 源码
│   ├── game_config.gd             # 配置加载 + DSG_* 环境变量覆盖
│   ├── prng.gd                    # mulberry32 PRNG
│   ├── game_engine.gd             # 核心：OnTouch / OnFrame / record / step
│   ├── spawner.gd                 # SpawnWave(n)
│   ├── session.gd                 # 会话重置 + EndSession(reason)
│   ├── touch_input.gd             # 视口坐标 -> 360x640 战场坐标
│   ├── trajectory_logger.gd       # 可选 JSONL 记录（DSG_RECORD=1）
│   ├── main.gd                    # 场景控制器与 60Hz 步进、绘制
│   ├── menu.gd / boss.gd / end.gd # 三个 UI 场景脚本
├── assets/                        # 18 个自研素材：12 PNG + 4 WAV + 2 SVG
├── web-export/
│   ├── index.html                 # 移动端入口（viewport/touch-action:none）
│   ├── app.js                     # canvas 渲染 + Pointer Events 触控 + 配置 fetch
│   ├── game.js                    # 确定性核心（浏览器/Node 共用，与 GDScript/Python 镜像）
│   └── prng.js                    # mulberry32 PRNG
└── trajectory/
    ├── run-001.jsonl              # clear：menu→main→boss→end(victory)，310 帧
    ├── run-002.jsonl              # defeat：menu→main→boss→end(defeat)，194 帧
    ├── run-003.jsonl              # retry：defeat→RETRY→victory，498 帧
    ├── run-001.manifest.json      # 帧号 -> ts_ms -> PNG 路径（容差 33ms）
    ├── run-002.manifest.json
    ├── run-003.manifest.json
    ├── sessions/
    │   ├── run-001.session.json   # 输入脚本（tap/touch 事件 + seed + expected_results）
    │   ├── run-002.session.json
    │   ├── run-003.session.json
    │   └── index.json             # 三条轨迹摘要
    └── frames/
        ├── run-001/000000.png ... # 90x160 逐帧画面（共 310 张）
        ├── run-002/...            # 共 194 张
        └── run-003/...            # 共 498 张
```

仓库级工具（在仓库根目录）：`scripts/validate_delivery.py`（7 项交付校验）、
`scripts/check_no_hardcode.py`（AST/字面量无硬编码扫描）、`scripts/generate_assets.py`、
`scripts/generate_trajectories.py`、`scripts/render_frames.py`、`scripts/verify_trajectory.js`、
`scripts/ref_engine.py`、`scripts/prng.py`；测试在 `tests/`。

### 关键交付文件路径索引

| 相对路径 | 说明 |
| --- | --- |
| `deepspace-guard/project.godot` | Godot 工程入口配置 |
| `deepspace-guard/main.tscn` | 主场景 main |
| `deepspace-guard/scenes/menu.tscn` | menu 场景 |
| `deepspace-guard/scenes/boss.tscn` | boss 叠加场景 |
| `deepspace-guard/scenes/end.tscn` | end 结算场景 |
| `deepspace-guard/config/game_config.json` | 唯一参数载体 |
| `deepspace-guard/scripts/game_config.gd` | 配置加载与环境变量覆盖 |
| `deepspace-guard/scripts/game_engine.gd` | OnTouch / OnFrame / step / record |
| `deepspace-guard/scripts/spawner.gd` | SpawnWave(n) |
| `deepspace-guard/scripts/session.gd` | 会话重置与 EndSession |
| `deepspace-guard/scripts/touch_input.gd` | 触控坐标映射 |
| `deepspace-guard/web-export/index.html` | HTML5 兜底入口 |
| `deepspace-guard/trajectory/run-001.jsonl` | clear 轨迹 JSONL |
| `deepspace-guard/trajectory/run-002.jsonl` | defeat 轨迹 JSONL |
| `deepspace-guard/trajectory/run-003.jsonl` | retry 轨迹 JSONL |
| `deepspace-guard/trajectory/run-001.manifest.json` | 帧-PNG-时间戳清单 |
| `deepspace-guard/trajectory/sessions/run-001.session.json` | 输入脚本 |
| `deepspace-guard/SOURCES.md` | 来源与授权 |
| `deepspace-guard/CHANGELOG.md` | 版本历史 |
| `deepspace-guard/design-draft.md` | 设计草案 |
| `deepspace-guard/review-log.md` | 试玩评审 |
| `deepspace-guard/supply-capacity.md` | 可供量说明 |

## 字段定义与格式

### 1) 轨迹 JSONL（`trajectory/run-XXX.jsonl`，每行一个紧凑 JSON，帧号从 0 连续）

单行示例（`run-001` 第 5 帧原文）：

```json
{"frame":5,"ts_ms":83,"scene_name":"main","input":{"type":"none","x":0,"y":0},"visible_action":{"scene":"main","player":{"x":180.0,"y":560.0},"bullets":[{"id":0,"x":174.533,"y":5.0,"kind":"normal"},{"id":1,"x":174.933,"y":-13.0,"kind":"normal"},{"id":2,"x":179.894,"y":-31.0,"kind":"normal"}],"wave":1,"hp":5,"score":2},"result_state":"running","result_reason":"","expected":"running"}
```

| 字段 | 类型 | 定义 | 示例 |
| --- | --- | --- | --- |
| frame | int | 全局帧序号（从 0 连续递增） | 5 |
| ts_ms | int | 毫秒时间戳 = round(frame*1000/fps)，fps=60 | 83 |
| scene_name | string | 当前场景，∈ menu/main/boss/end | main |
| input.type | string | 本帧操作类型，∈ none/touch/tap | none |
| input.x / input.y | number | 触控或点击坐标（战场坐标系 360x640；none 时为 0） | 0 / 0 |
| visible_action.scene | string | 画面场景（与 scene_name 一致） | main |
| visible_action.player.x / y | number | 玩家画面坐标 | 180.0 / 560.0 |
| visible_action.bullets | array | 当前可见弹幕 `{id,x,y,kind}`，kind ∈ normal/boss | 见上例 |
| visible_action.wave | int | 当前波次（菜单/结算为上一局残留值或 0） | 1 |
| visible_action.hp | int | 当前生命值（max 5） | 5 |
| visible_action.score | int | 当前分数 | 2 |
| result_state | string | 结果状态，∈ menu/running/victory/defeat | running |
| result_reason | string | 结算原因："" / time_survived / hp_depleted | "" |
| expected | string | 该帧应有结果（结算帧取会话 expected_results，其余取 menu/running） | running |

三要素对齐口径：同一帧记录中 `input`（操作）→ `visible_action`（画面）→ `result_state`（结果）
共用同一 `frame` 与 `ts_ms`；`ts_ms` 与 `manifest.json` 的 `frames[i].ts_ms` 及对应 PNG 文件逐帧一致，
容差 `trajectory.ts_tolerance_ms = 33`；错误率 = `result_state != expected` 帧数 ÷ 总帧数 = 0。

### 2) 帧清单（`trajectory/run-XXX.manifest.json`）

```json
{"run_id":"run-001","class":"clear","fps":60,"width":90,"height":160,"tolerance_ms":33,"frame_count":310,"first_ts_ms":0,"last_ts_ms":5167,"frames":[{"frame":0,"ts_ms":0,"file":"frames/run-001/000000.png"}]}
```

`frames` 逐项给出 `frame`、`ts_ms`、相对 `deepspace-guard/trajectory/` 的 PNG 路径；PNG 为 90×160 RGB
（`width/height` 字段），由该帧 `visible_action`/`input` 绘制。

### 3) 输入脚本（`trajectory/sessions/run-XXX.session.json`）

`run_id`、`class`（clear/defeat/retry）、`seed`（7601）、`expected_results`（如 `["defeat","victory"]`）、
`events`（`{"frame":4,"type":"tap","x":180,"y":432}` 或 `{"frame":12,"type":"touch","x":...,"y":560}`）。
可用 `node scripts/verify_trajectory.js run-001` 通过 `web-export/game.js` 重放并逐帧比对 JSONL。

### 4) 评审记录（`review-log.md`）

Markdown 表列：`review_id | version_sha | scene_name | problem_type | repro_steps | note | trajectory_ref`。
`version_sha` 为 40 位 git 提交哈希（见 `CHANGELOG.md`）；`trajectory_ref = run-XXX#frame` 指向具体轨迹帧，
该帧 `scene_name` 必须与 `scene_name` 列一致。

### 5) 版本历史（`CHANGELOG.md`）

表列：`version | tag | sha | date | author | summary | files`，10 行对应 10 个 tag（v0.1.0 ~ v1.0.0）。

## 快速开始 / 启动

环境变量：`DSG_CONFIG_PATH`（可选，切换配置文件）、`DSG_*` 单参数覆盖（见 `config/README.md`）；
`DSG_RECORD=1` + `DSG_RECORD_PATH` 可让 Godot 端写出 JSONL。端口固定用 **8080**。

### A. HTML5 兜底运行时（无需 Godot）

```bash
# 在仓库根目录执行（端口 8080 与文档一致）
python3 -m http.server 8080
# 浏览器/手机打开 http://127.0.0.1:8080/deepspace-guard/web-export/index.html
# 页面相对路径 ../config/game_config.json 解析为 /deepspace-guard/config/game_config.json
# 配置覆盖：URL 加 ?config=../config/other.json，或页面加载前设置 window.DSG_ENV
```

### B. Node 无头运行与跨语言回放校验

```bash
node scripts/verify_trajectory.js run-001
node scripts/verify_trajectory.js run-002
node scripts/verify_trajectory.js run-003
```

### C. Godot 4.3（有 Godot 二进制时）

```bash
godot --headless --path ./deepspace-guard --quit-after 3     # 导入 + 3 帧冒烟
godot --path ./deepspace-guard                               # 桌面/移动端调试预览
DSG_RECORD=1 DSG_RECORD_PATH=/tmp/dsg.jsonl godot --path ./deepspace-guard
```

### D. 交付校验与测试（仓库根目录）

```bash
python3 scripts/validate_delivery.py --root ./deepspace-guard --strict
python3 scripts/check_no_hardcode.py
python3 -m unittest discover -s tests -t . -v
```

## 回放步骤（逐帧核对三要素）

1. 任选 `trajectory/run-XXX.manifest.json`，按 `frames[i]` 打开 `frames/run-XXX/NNNNNN.png`（90×160）。
2. 用同一 `frame` 读取 `run-XXX.jsonl` 对应行，核对 `input`（操作）、`visible_action`（画面坐标/弹幕/血量/分数）
   与 `result_state`（结果）；`ts_ms` 与 manifest 同名帧一致，误差 ≤ 33ms。
3. 需要重新生成时（需 Python 3.12 标准库）：
   `python3 scripts/generate_trajectories.py && python3 scripts/render_frames.py`，再跑 `node scripts/verify_trajectory.js`。
4. 帧序列与 JSONL 的对应关系由 `validate_delivery.py` 的 `trajectory_alignment` 检查逐帧校验（文件存在、PNG 签名与尺寸、时间戳差、帧间隔、错误率、场景覆盖）。

## 评审定位方法

1. 打开 `review-log.md`，取任一 `review_id`：例如 `RV-003` 绑定 `version_sha=94795c34...`、
   `scene_name=boss`、`trajectory_ref=run-001#200`。
2. 版本：在 `CHANGELOG.md` 查 `version_sha` 对应 `v0.4.0`，执行
   `git show 94795c34b6b55446bfeb8a5ca63e0bce7a02b067 --stat` 或 `git rev-parse v0.4.0^{commit}` 复核。
3. 场景与帧：打开 `trajectory/run-001.jsonl` 第 200 行（0 基 `frame=200`）与
   `trajectory/frames/run-001/000200.png`，`scene_name` 与 `visible_action.scene` 均为 `boss`。
4. 自动化复核：`python3 scripts/validate_delivery.py --root ./deepspace-guard --strict`
   的 `review_binding` 项校验 6 条评审的 sha 存在于 git 历史、scene_name 合法且与轨迹帧一致。

## 可供量

见 `supply-capacity.md`：同类月供 **6 套**、单套交付周期 **2 天**、本单交付 **1 套**、
覆盖验收标准 **4 类**（表键 `monthly_capacity_sets=6`、`delivery_cycle_days=2`、
`current_order_delivery_sets=1`、`covered_acceptance_criteria=4`）。

## 来源与授权

见 `SOURCES.md`：18 个素材（12 PNG + 4 WAV + 2 SVG）全部由 `scripts/generate_assets.py`
程序化自研生成，逐文件列出 `source / copyright / license=proprietary / permitted_uses / sha256`；
许可覆盖 AI 训练、评测与改写加工；不含真实生产数据、有效凭证、个人隐私或第三方素材。

## 验收标准速查

| 验收标准 | 对应文件 | 对应测试 |
| --- | --- | --- |
| 1 材料齐全 + 结构/格式说明 | `README.md`、`project.godot`、`scenes/`、`assets/`、`export_presets.cfg` | `tests/test_delivery.py::DeliveryTests::test_delivery_structure_complete`、`test_readme_documents_tree_and_fields`、`test_mobile_export_and_touch_support` |
| 2 可运行 / 三要素对齐 / 评审定位 | `web-export/`、`scripts/`、`trajectory/`、`review-log.md` | `test_web_runtime_node_headless`、`test_reference_engine_replays_committed_trajectories`、`test_trajectory_three_elements_and_timestamps`、`test_js_replay_matches_committed_trajectories`、`test_godot_project_static_structure`、`test_review_entries_bind_version_scene_and_frame` |
| 3 可供量 | `supply-capacity.md` | `test_supply_capacity_quantified` |
| 4 来源与授权 | `SOURCES.md`、`assets/`、`scripts/generate_assets.py` | `test_sources_manifest_hashes_and_license`、`test_assets_reproducible_from_generator` |
