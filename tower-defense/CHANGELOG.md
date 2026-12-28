# 版本历史 CHANGELOG

字段：`version`（版本号）、`date`（日期）、`author`（作者）、`version_sha`（内容寻址快照号，`scripts/versioning.py` 校验）、`summary`（改动摘要）、`files`（涉及文件，相对 `tower-defense/`，分号分隔）。

| version | date | author | version_sha | summary | files |
| --- | --- | --- | --- | --- | --- |
| v0.1.0 | 2026-11-18 | tuline-defense@local | e26b5c9671ed | 工程骨架：project.godot、main.tscn、目录结构与配置加载 | project.godot;main.tscn;main.gd;config/game_config.json |
| v0.2.0 | 2026-11-21 | tuline-defense@local | 5d2f4bfc1b47 | 波次逻辑 SpawnWave(1..10) 与难度曲线接入配置文件 | wave_logic.gd;web-export/wave_logic.js;config/game_config.json |
| v0.3.0 | 2026-11-24 | tuline-defense@local | fe9657275e25 | 帧事件记录器：五字段 JSON Lines 与 30Hz ts_ms 对齐 | event_recorder.gd;web-export/event_recorder.js |
| v0.4.0 | 2026-11-27 | tuline-defense@local | a8042daa200e | 三场景地图 gate-01 / crossroad-02 / core-03 与路径寻路 | config/game_config.json;web-export/engine.js;main.gd |
| v0.5.0 | 2026-11-30 | tuline-defense@local | d0999447ac92 | 塔类型 arrow/cannon/frost 与整数化伤害/减速模拟 | web-export/engine.js;main.gd;config/game_config.json |
| v0.6.0 | 2026-12-03 | tuline-defense@local | 3bca7d73a2c8 | 同构 HTML5 构建（web-export）与 headless 运行器 | web-export/index.html;web-export/main.js;web-export/run_headless.js;web-export/style.css |
| v0.7.0 | 2026-12-07 | tuline-defense@local | e041ef54cd62 | 自研素材 14 件（8 PNG/4 WAV/2 SVG）与事件流录制管线 | assets/base_core.png;assets/enemy_grunt.png;assets/enemy_runner.png;assets/enemy_tank.png;assets/hit.wav;assets/icon_heart.svg;assets/icon_tower.svg;assets/shot.wav;assets/tile_ground.png;assets/tower_arrow.png;assets/tower_cannon.png;assets/tower_frost.png;assets/victory.wav;assets/wave_start.wav;scripts/gen_assets.py;scripts/gen_trajectory.py |
| v0.8.0 | 2026-12-11 | tuline-defense@local | 2588dd8bd3eb | 修复：箭塔射程 45→55、炮塔冷却 26→20（评审 #R-02 复测通过） | config/game_config.json |
| v0.9.0 | 2026-12-16 | tuline-defense@local | 2b2f860b49c3 | 修复：冰塔减速计时逻辑与种子 HP 波动 90%–110% 迁入配置 | web-export/engine.js;main.gd;config/game_config.json |
| v1.0.0 | 2026-12-27 | tuline-defense@local | a2bc8281c3d3 | 发布：主线 run-001 10 波通关轨迹、评审日志、来源与供量说明、7 项对齐测试 | trajectory/events.jsonl;trajectory/run-001.mpc;review-log.md;SOURCES.md;supply-capacity.md;scripts/gen_trajectory.py;tests/test_alignment.py |
