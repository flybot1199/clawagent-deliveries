# BrickFall 崩落砖块 · 版本历史

`version_sha` 是本项目的内容寻址版本标识：`sha256("<version>|<date>|<summary>")[:12]`，
由 `scripts/gen_meta.py` 重新计算，可在任意机器上复核（不是 git SHA）。

| 版本 | 日期 | version_sha | 摘要 | 涉及文件 |
|---|---|---|---|---|
| v0.1.0 | 2026-10-05 | `e5652719da14` | 工程骨架：project.godot、Main.tscn、main.gd | `project.godot`, `Main.tscn`, `main.gd` |
| v0.2.0 | 2026-10-09 | `cdc20fde22d3` | 核心玩法：game_logic.gd（RunSession/ApplyInput/OnFrame/EndSession） | `game_logic.gd` |
| v0.3.0 | 2026-10-14 | `eb0611ecf9c5` | 素材生成：scripts/gen_assets.py 与 10 PNG / 3 WAV / 2 SVG | `scripts/gen_assets.py`, `assets/**` |
| v0.4.0 | 2026-10-20 | `3a5aa8e8a27c` | 设计草案：design-draft.md | `design-draft.md` |
| v0.5.0 | 2026-10-26 | `c8755e024e01` | 轨迹记录：frame_logger.gd、engine/sim.py | `frame_logger.gd`, `engine/sim.py` |
| v0.6.0 | 2026-11-02 | `aab05ec57ce8` | MPC 回放容器：engine/mpc.py、trajectory/run-001.mpc | `engine/mpc.py`, `trajectory/run-001.mpc` |
| v0.7.0 | 2026-11-09 | `5defc65d17c7` | Web 兜底导出：web-export/index.html、web-export/game.js | `web-export/index.html`, `web-export/game.js` |
| v0.8.0 | 2026-11-16 | `03a5f1cbffde` | 验收文档与评审：README.md、SOURCES.md、review-log.md、supply-capacity.md | `README.md`, `SOURCES.md`, `review-log.md`, `supply-capacity.md` |

当前最新版本：**v0.8.0** (`03a5f1cbffde`)，对应 `config.json` 中
`trajectory.version_sha` 与 `review.latest_version_sha`。
