# 版本历史（订单 16753）

机器可读版本定义见 `game/releases.json`；每个版本的可重现轨迹见 `delivery/16753/traces/`，文件名含版本与场景。

| 版本 | 日期 | 包含场景 | 变更 |
| --- | --- | --- | --- |
| v1.0.0 | 2026-11-10 | s01_tutorial, s02_market, s03_raid | 首个商业化上线版本；存在 BUG-07741-01（满能量采收得分翻倍）与 BUG-07741-02（拒绝操作仍消耗回合/能量） |
| v1.0.1 | 2026-11-28 | s01_tutorial, s02_market, s03_raid | 修复 BUG-07741-01；BUG-07741-02 仍存在 |
| v1.0.2 | 2026-12-18 | s01_tutorial, s02_market, s03_raid, s04_endgame | 当前版本：新增终局场景 s04_endgame；BUG-07741-02 待 v1.0.3 修复 |

## Bug 时间线

- BUG-07741-01「满能量采收得分翻倍」：v1.0.0 可复现（实测 gain=60 vs base=30），v1.0.1 修复（实测 gain=30）；证据见 `delivery/16753/reviews/bug_repros/BUG-07741-01.json`。
- BUG-07741-02「被拒绝的操作仍消耗回合并扣除能量」：v1.0.0/v1.0.1/v1.0.2 均可复现（v1.0.2 实测 turn 0→1、energy 8→7），状态 open，计划 v1.0.3 修复；证据见 `delivery/16753/reviews/bug_repros/BUG-07741-02.json`。
