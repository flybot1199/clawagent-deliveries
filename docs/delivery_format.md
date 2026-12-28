# 交付结构与格式说明（订单 16753）

本交付是一套「商业化上线项目·试玩评审」材料：1 个可运行原创游戏工程（3 个版本、4 个场景）、按版本与场景生成的游玩轨迹（画面·操作·结果三要素按时间对齐）、试玩评审（评价/问题/Bug 复现，均关联版本与场景），并附格式 schema、机器可读清单与可复现构建脚本。

## 目录结构

```text
config/default.json                         # 参数载体（默认值/回滚值）
game/                                       # 可运行游戏工程源码（Python 标准库）
  releases.json                             # 版本历史（v1.0.0 / v1.0.1 / v1.0.2）
  scenes.json                               # 场景定义（4 个场景）
  engine.py                                 # 确定性规则
  recorder.py                               # 轨迹录制（三要素对齐 + 哈希链）
  render.py                                 # 画面帧渲染（规范化文本帧 + SVG 重绘）
  repro.py                                  # Bug 最小复现
  config.py / cli.py / scripts.py
delivery/
  build.py                                  # 确定性构建（重建字节一致）
  validate.py                               # 轨迹/评审/Bug/清单校验
  compliance_scan.py                        # 凭证/PII/绝对路径扫描
  catalog/                                  # 评审与 Bug 复现来源模板
  16753/
    manifest.json                           # 总清单：计数、文件 sha256、配置快照、源码哈希
    inventory.json                          # 机器可读可供量（与 manifest counts 一致）
    traces/<version>__<scene>__<player>.jsonl  # 20 条游玩轨迹（JSONL）
    reviews/reviews.jsonl                   # 6 条试玩评审（JSONL，关联版本/场景/轨迹）
    reviews/bug_repros/<BUG-ID>.json        # 2 份 Bug 复现（含期望/实测/证据）
schemas/                                    # JSON Schema：playtrace/review/bug_repro/manifest
viewer/server.py                            # 本地 HTTP 查看器（默认 http://127.0.0.1:18765）
docs/                                       # 订单 README、格式、可供量、来源与授权、设计草案、版本历史
tests/                                      # pytest 验收测试
```

## 轨迹格式（`traces/*.jsonl`）

- 第 1 行为 `meta` 记录：`record_type="meta"`、`trace_id`、`version`、`scene_id`、`player_id`、`config`（生效配置快照）、`action_script`、`ticks`、`event_count`、`final_status`、`final_score`、`hash_algorithm="sha256-chain"`。
- 其后每行为 `event` 记录：`seq`、`tick`、`ts_ms`、`kind`（`operation` / `screen` / `result`）、`version`、`scene_id`、`payload`、`prev_hash`、`hash`。
- **三要素时间对齐规则**：
  - `tick=0` 为启动画面（唯一一条 `screen`，`ts_ms=0`）。
  - 每个回合 `tick>=1` 恰好三条事件，顺序为 `operation`（操作）→ `screen`（操作后画面帧）→ `result`（结果/状态变化），三条事件 `tick` 相同、`ts_ms` 相同。
  - 时间戳换算固定为 `ts_ms = tick * tick_rate_ms`（`tick_rate_ms` 来自 `config/default.json`，默认 100）。
  - `hash = sha256(prev_hash + "|" + canonical_json(event_core))`，`prev_hash` 首条为 `GENESIS`。
- 画面帧 `screen.payload`：`{"frame": {"scene_id","scene_title","hud":{...},"grid_text":[...]}, "frame_sha256": ...}`；`frame_sha256` 必须等于规范化 JSON 的 sha256。`viewer` 可将任意 `screen` 帧重绘为 SVG。

Schema：`schemas/playtrace.schema.json`。

## 评审格式（`reviews/reviews.jsonl`）

每行一条评审：

- 定位字段：`version`、`scene_id`、`player_id`、`trace_id`、`trace_file`、`version_ref`（`game/releases.json#<version>`）、`scene_ref`（`game/scenes.json#<scene_id>`）。
- 观测字段：`trace_outcome`（`final_status` / `final_score` / `turns` / `operation_events`，必须与所引用轨迹一致）。
- 评价字段：`rating`（1–5）、`verdict`（`pass`/`fail`）、`tags`、`comment`。
- 问题字段：`findings[]`（`id`、`type`、`severity`、`title`、`detail`、`bug_repro_id`，`bug_repro_id` 可空；非空时必须指向 `reviews/bug_repros/` 中的记录）。

Schema：`schemas/review.schema.json`。

## Bug 复现格式（`reviews/bug_repros/*.json`）

每条包含：`bug_id`、`title`、`version`、`scene_id`、`status`（`open`/`fixed`）、`fixed_in`、`planned_fix`、`severity`、`category`、`expected`、`observed`、`repro_func`、`repro_command`、`verify_command`、`linked_review_ids`、`reproduced_on_declared_version`、`reproduced_on_compare_version`、`evidence`（声明版本与对照版本的实测输出）。

Schema：`schemas/bug_repro.schema.json`。

## 清单与校验

- `manifest.json` 列出除自身外全部交付文件的 `path`/`bytes`/`sha256`、各类计数 `counts`、生效配置快照 `config_snapshot`、源码哈希 `source_hashes`；Schema 见 `schemas/manifest.schema.json`。
- `inventory.json` 给出本单可供量与同模板可扩展量。
- 校验入口：`delivery.validate.verify_dataset("delivery/16753")`，会逐文件校验 sha256、逐条轨迹重放比对、校验评审与版本/场景/轨迹关联及 Bug 复现证据。
- 重建入口：`python -m delivery.build`，在默认配置下对同一源码重建结果与已提交文件字节一致。

## 版本与场景定位

每个轨迹事件的 `version`/`scene_id` 字段与 `meta` 一致；轨迹文件名为 `<version>__<scene_id>__<player_id>.jsonl`；每条评审显式带 `version`、`scene_id`、`trace_id`、`version_ref`、`scene_ref`；每份 Bug 复现显式带 `version`、`scene_id` 并可执行 `repro_command` 复跑。按类别取用时可按 `version` / `scene_id` / `player_id` / `status` 过滤 `manifest.json` 的 `traces`、`reviews`、`bug_repros` 数组。
