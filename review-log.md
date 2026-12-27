# 《岛建日志》——试玩评审

> 4 条试玩评审：每条都绑**版本 SHA**（仓库里真实存在的 commit）、**场景名**
> （`island-builder/scenes.json` 里真实存在的场景）、**问题类型**、**复现步骤**
> 与**备注** ⇒ ⇒ 评审能定位到「哪个版本的哪个场景的什么问题」。
>
> 口径（对应投标 §3）：回放时按帧号取画面（`trajectory/frames/frame-XXXX.png`），
> 按同一帧号取 `trajectory/events.jsonl` 的 `input` 与 `visible_action`
> ⇒ ⇒ 画面 / 操作 / 结果三要素对得上 ⇒ ⇒ 复现步骤可被逐帧核对。

### 评审 1 · 越界放置必须被拦

- **版本 SHA**：`27f7f27fb2f8635feefbdbb76684fc30a99e46d3`（feat(engine): 建造规则与状态机）
- **版本记录**：#2（`island-builder/CHANGELOG.md` 的第 2 条）
- **场景**：`scene-harbor-build`
- **问题类型**：规则边界（越界放置）
- **复现步骤**：
  1. 跑 `python3 island-builder/run_session.py --scene scene-harbor-build --out trajectory`；
  2. 在 `trajectory/events.jsonl` 里取 **帧 150**（输入 `place(16,3,wood)`）；
  3. 看这一行的 `visible_action` ⇒ `rejected wood at (16,3): out_of_bounds`，
     `result_state.errors` 由 0 变 1、`energy` 不变、`placed` 不变；
  4. 看 `trajectory/frames/frame-0150.png` ⇒ 画面上**没有**多出一块木料。
- **备注**：网格是 16×16，合法坐标是 `0 ≤ x < 16` 且 `0 ≤ y < 16`。早期版本
  没有这道判定 ⇒ 越界坐标会写进网格并让 `placed` 虚增 ⇒ 目标会被「假达成」。
  现在越界 / 占用 / 工时不足三种拒绝各有各的计数（`errors`），
  **先判边界再写网格**。

### 评审 2 · 兜底构建必须与核心同构

- **版本 SHA**：`d282d0beea114afd3bbb93a093d6679f301afb19`（feat(web): 同构 HTML5 兜底构建）
- **版本记录**：#7（`island-builder/CHANGELOG.md` 的第 7 条）
- **场景**：`scene-forest-build`
- **问题类型**：同构不一致（工时消耗对不上）
- **复现步骤**：
  1. `node web-export/run_headless.js --scene scene-forest-build`；
  2. `python3 island-builder/run_session.py --scene scene-forest-build --out /tmp/forest --no-frames`；
  3. 比两份输出的 `placed` / `energy` / `errors` / `status` / `digest` ⇒ **五个字段全同**
     （`digest` = 网格 sha256，两端算出同一个值）；
  4. 交叉验证：`python3 tests/run_tests.py` 里的
     `test_ac2_web_export_serves_on_documented_port_and_matches_python` 会自动做这个比对。
- **备注**：早期浏览器端把「贵重块」写死成一份列表，和
  `config.blocks.expensive_types` 不同步 ⇒ ⇒ 石料工时消耗不一致 ⇒
  **两端的 `energy` 对不上**。现在贵重块由配置驱动，两端读同一份参数
  （`web-export/config.js` 由 `island-builder/config.json` 生成）。

### 评审 3 · 工时必须够用（较难场景）

- **版本 SHA**：`85e241545bd77aadeb41c4ce8bea1fb3eb9724d5`（feat(trajectory): 录制 scene-harbor-build 轨迹）
- **版本记录**：#11（`island-builder/CHANGELOG.md` 的第 11 条）
- **场景**：`scene-volcano-build`
- **问题类型**：难度失衡（工时不足以达成目标）
- **复现步骤**：
  1. 把 `island-builder/config.json` 的 `engine.energy_start` 调小（例如 20）；
  2. 重跑 `python3 island-builder/run_session.py --scene scene-volcano-build --out /tmp/volcano --no-frames`；
  3. 看输出的 `status` ⇒ 变成 `lost`（工时在收尾前耗尽），
     `visible_action` 里出现 `rejected stone at (…): no_energy`；
  4. 调回 36 再跑 ⇒ `status` 回到 `won`。
- **备注**：`scene-volcano-build` 的计划要放 23 块（其中石料 10 块、工时 2），
  最坏情况消耗 34 ⇒ ⇒ `energy_start` 取 36 才够用，留 2 点余量。
  这也是「较难」难在哪：不是格子少，是**工时紧** ⇒ ⇒ 设计草案 §3 的难度曲线
  就是按这个来的。

### 评审 4 · 素材必须可追溯

- **版本 SHA**：`29b6dd855e71e40dd9dfa5e486d5954dfc600d46`（feat(verify): 交付物/轨迹/来源三件校验脚本）
- **版本记录**：#9（`island-builder/CHANGELOG.md` 的第 9 条）
- **场景**：`scene-harbor-build`
- **问题类型**：授权不可追溯（素材没有指纹登记）
- **复现步骤**：
  1. `python3 scripts/verify_sources.py` ⇒ `OK sources: required=9 rows=9 hashes_ok=9 licenses_ok=9 coverage_ok=9`；
  2. 故意改一个素材（比如把 `island-builder/assets/tile_wood_a.png` 覆盖成别的内容）再跑一次
     ⇒ ⇒ 脚本报 `FAIL sources: tile_wood_a.png 的 sha256 与磁盘不一致`；
  3. `python3 scripts/gen_assets.py` 重新生成 ⇒ ⇒ 指纹恢复一致，脚本报 OK；
  4. 看 `SOURCES.md` 的素材清单 ⇒ 每行都有来源 / 版权 / 许可证 / 覆盖范围（AI 训练 / 评测 / 改写）/ sha256。
- **备注**：早期 `assets/` 是手工放置的二进制 ⇒ ⇒ 「来源与授权」只能靠嘴说。
  现在 9 个素材全部由 `scripts/gen_assets.py` 按固定种子生成
  ⇒ ⇒ 逐字节可复现 ⇒ ⇒ 指纹可核对 ⇒ ⇒ 授权那一条是**查出来的**。

### 评审 5 · 帧数与画面对齐（补充一条）

- **版本 SHA**：`65c5d5a1df1bce33009f115b37b58b544bb9ad69`（feat(tests): 9 条验收测试 + 基准摘要）
- **版本记录**：#10（`island-builder/CHANGELOG.md` 的第 10 条）
- **场景**：`scene-harbor-build`
- **问题类型**：轨迹与画面对不齐（帧数与 PNG 数量不一致）
- **复现步骤**：
  1. `python3 scripts/verify_trajectory.py` ⇒ `OK trajectory: frames=180 … images_ok=180 png_size=160x120`；
  2. 删掉 `trajectory/frames/` 里的一张 PNG 再跑 ⇒ ⇒ 脚本报
     `FAIL trajectory: PNG 179 张 ≠ 180`；
  3. `python3 island-builder/run_session.py --scene scene-harbor-build --out trajectory` 重跑 ⇒ ⇒ 恢复。
- **备注**：MPC 清单的条目数、事件流的行数、PNG 的张数**三处必须相等** ⇒ ⇒
  评审按「第 N 个条目 = 第 N 帧」回放时才对得上画面。验收口径是
  「时间码偏差 ≤ 33 毫秒」，实测 **0 毫秒**（同一帧号同源换算）。
