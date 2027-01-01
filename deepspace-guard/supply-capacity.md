# 可供量说明 — 订单 16669

本单交付 1 套「移动端·困难·可运行游戏工程」材料。同类（Godot 4 竖屏移动端可运行游戏工程 +
轨迹 + 评审 + 来源授权）的可持续交付能力如下：

| item | value | note |
| --- | --- | --- |
| monthly_capacity_sets | 6 | 同类月供 6 套 |
| delivery_cycle_days | 2 | 单套交付周期 2 天（含 2 轮修订） |
| current_order_delivery_sets | 1 | 本单交付 1 套（《深空守卫》Deep Space Guard） |
| covered_acceptance_criteria | 4 | 覆盖验收标准 4 类（结构说明 / 可运行+轨迹对齐+评审定位 / 可供量 / 来源授权） |
| class | mobile_hard_runnable_game_project | 移动端 · 困难 · 可运行游戏工程 |
| monthly_capacity_note | 6 套/月按 2 人并行、单套 2 天估算，余量用于素材授权复核 | — |

## 口径

- **月供 6 套**：同类单套约 2 人日，按每月 20 个工作日、2 人并行估算为每月 6 套（保留复核余量）。
- **本单 1 套**：本次仅交付 1 套完整工程（源码、18 个自研素材、10 个版本提交与 tag、设计草案、
  3 条轨迹、评审记录、结构与格式说明、来源授权清单）。
- **覆盖 4 类验收**：验收标准 1~4 分别对应本仓库文件与测试（见 `README.md` 的验收标准对照表）。

## 本单真实产出清单（实测数字，支撑可供量口径）

本单已交付 1 套的实测产出如下（每条都有复核命令；数字由本机实跑得到）：

- GDScript 源码：**11 个 .gd 文件**（`ls deepspace-guard/scripts/*.gd | wc -l` → `11`）
- 自研素材：**18 个**（12 PNG + 4 WAV + 2 SVG；`ls deepspace-guard/assets | wc -l` → `18`）
- 版本提交与 tag：**10 个版本**（`git tag -l | wc -l` → `10`，`v0.1.0`..`v1.0.0`）
- 游玩轨迹：**3 条**（`wc -l deepspace-guard/trajectory/run-00*.jsonl` → `310 / 194 / 498`，合计 `1002` 帧）
- 逐帧 PNG：**1002 张** 90×160（`find deepspace-guard/trajectory -name '*.png' | wc -l` → `1002`）
- 试玩评审：**6 条** RV-001..RV-006（`validate_delivery.py` → `review_binding: passed (entries=6, git=True)`）
- 自动化测试：**18 个**（`python3 -m unittest discover -s tests -t . -v` → `Ran 18 tests in 0.919s` / `OK`）
- 交付校验项：**7 项**（`python3 scripts/validate_delivery.py --root ./deepspace-guard --strict` → `7 passed in 0.05s`）

月供 6 套的依据：单套 2 天（含 2 轮修订）× 2 人并行 × 每月 20 个工作日 → 6 套/月，
余量用于素材授权复核；以上数字为本单 1 套已真实产出的清单。

## 逐项拆解（可供量依据）

- **单套 2 天**：主工程 1 天（Godot 工程 + 11 个 GDScript + 18 个素材）+ 轨迹/评审 0.5 天 + 自测与 7 项校验 0.5 天；含 2 轮修订。
- **月供 6 套**：每月 20 个工作日 × 2 人并行 = 40 人日/月；单套 2 人日 ⇒ 理论上限 20 套/月；保守取约 30%（留 70% 余量给素材授权逐文件复核、试玩评审与修订）⇒ 承诺 6 套/月。
- **本单交付 1 套**：实测产出 11 个 GDScript、18 个素材、10 个 tag、3 条轨迹 1002 帧、1002 张逐帧 PNG、6 条评审、18 个测试、7 项校验（见上「本单真实产出清单」）。
- **覆盖 4 类验收**：结构/格式说明 → `README.md`；可运行+轨迹对齐+评审定位 → `web-export/` + `trajectory/` + `review-log.md`；可供量 → 本文件；来源与授权 → `SOURCES.md`。
