# 版本历史（repo-log.md）

本文件由 `python3 scripts/gen_repo_log.py` 依据当前分支的真实 git 历史生成：
取基线提交（初始化交付仓库 README）之后的前 8 条工程提交；SHA、日期、作者、摘要与改动文件
均可用 `git show <sha>` 逐条复核。

## 1. 734cce2ab78265df745a2d6eaac25a5f45b23432
- 日期: 2026-12-25T21:12:19+08:00
- 作者: flybot1199
- 改动摘要: feat(config): 渡桥工程配置载体、场景注册与桥板/缺口数据表
- 改动文件 (5): `bridge-crossing/config/game.json`, `bridge-crossing/config/planks.json`, `bridge-crossing/engine/__init__.py`, `bridge-crossing/engine/config.py`, `bridge-crossing/scenes.json`

## 2. d133b1716260681a7eda114d29023affb9ce3e60
- 日期: 2026-12-25T21:13:47+08:00
- 作者: flybot1199
- 改动摘要: feat(engine): 实现限时渡桥确定性规则引擎（RunLevel/on_frame/PickPlank）
- 改动文件 (5): `bridge-crossing/engine/level.py`, `bridge-crossing/engine/replay.py`, `bridge-crossing/engine/replay_trace.py`, `bridge-crossing/engine/rng.py`, `bridge-crossing/engine/rules.py`

## 3. 32c95015a6905fd37590b27529e1ad59d5e13429
- 日期: 2026-12-25T21:14:24+08:00
- 作者: flybot1199
- 改动摘要: feat(render): 纯标准库帧渲染器与 CC0 程序化素材（4 纹理 + 2 音效）
- 改动文件 (13): `.gitignore`, `bridge-crossing/assets/NOTICE.md`, `bridge-crossing/assets/manifest.json`, `bridge-crossing/assets/sounds/pick.wav`, `bridge-crossing/assets/sounds/tide.wav`, `bridge-crossing/assets/textures/plank_bamboo.png`, ...（完整列表：git show --name-only 32c9501）

## 4. e9cb743f12f0b0e0763a213b265a65de53b521ff
- 日期: 2026-12-25T21:14:59+08:00
- 作者: flybot1199
- 改动摘要: feat(web): HTML5 Canvas 可玩版本（与 Python 引擎同构）及配置同步脚本
- 改动文件 (5): `bridge-crossing/web/config.js`, `bridge-crossing/web/game.js`, `bridge-crossing/web/index.html`, `bridge-crossing/web/style.css`, `scripts/sync_config.py`

## 5. d8629e8cdcf076f7857a9ed241c6993ff7d6c12e
- 日期: 2026-12-25T21:15:18+08:00
- 作者: flybot1199
- 改动摘要: fix(review): 修复 PickPlank 越界与终态未冻结，补承重标注、键位提示与参数调优回滚基线
- 改动文件 (9): `bridge-crossing/config/game.json`, `bridge-crossing/config/game.rollback.json`, `bridge-crossing/config/parameters.md`, `bridge-crossing/engine/level.py`, `bridge-crossing/engine/renderer.py`, `bridge-crossing/engine/rules.py`, ...（完整列表：git show --name-only d8629e8）

## 6. 3a27fdba467eb8e518dd303d6e496bad41120459
- 日期: 2026-12-25T21:17:08+08:00
- 作者: flybot1199
- 改动摘要: feat(trajectory): 录制 run-001 通关与 run-002 超时轨迹（JSONL+逐帧 PNG+H.264 MP4）
- 改动文件 (96): `bridge-crossing/engine/mp4_meta.py`, `scripts/record_trajectory.py`, `trajectory/events-timeout.jsonl`, `trajectory/events.jsonl`, `trajectory/frames/frame_0000.png`, `trajectory/frames/frame_0001.png`, ...（完整列表：git show --name-only 3a27fdb）

## 7. 7619084fa6e07b5b4e7272be39c85a83e3599378
- 日期: 2026-12-25T21:19:47+08:00
- 作者: flybot1199
- 改动摘要: test: 增加 unittest 套件、AST 硬编码审计与 verify_delivery 八项校验
- 改动文件 (19): `bridge-crossing/engine/layout.py`, `bridge-crossing/engine/level.py`, `bridge-crossing/engine/rules.py`, `bridge-crossing/tests/parity_test.js`, `bridge-crossing/tests/run_smoke.py`, `bridge-crossing/web/config.js`, ...（完整列表：git show --name-only 7619084）

## 8. 43129fc614b35897214c6359913e69c0cd14ca60
- 日期: 2026-12-25T21:20:23+08:00
- 作者: flybot1199
- 改动摘要: docs: 编写设计草案、来源授权、可供量、试玩评审表与项目结构说明
- 改动文件 (5): `THIRD_PARTY.md`, `bridge-crossing/README.md`, `bridge-crossing/design-draft.md`, `review-log.md`, `supply-capacity.md`
