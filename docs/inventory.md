# 可供量说明（订单 16753）

数据来源：`delivery/16753/inventory.json` 与 `delivery/16753/manifest.json` 的 `counts`（由 `python -m delivery.build` 生成，测试 `tests/test_delivery_format.py::test_inventory_matches_manifest_counts_and_capacity` 校验二者一致）。

## 本单交付量（this_order）

| 类别 | 数量 |
| --- | --- |
| 可运行游戏工程（projects） | 1 |
| 版本（versions） | 3（v1.0.0 / v1.0.1 / v1.0.2） |
| 场景（scenes） | 4（s01_tutorial / s02_market / s03_raid / s04_endgame） |
| 有效版本×场景组合 | 10（v1.0.0: 3，v1.0.1: 3，v1.0.2: 4） |
| 模拟玩家（players） | 2（P01 / P02） |
| 游玩轨迹（traces） | 20（10 组合 × 2 名模拟玩家） |
| 轨迹回合数（trace_ticks） | 275 |
| 画面事件（screen_events） | 295（含每条轨迹 1 帧启动画面） |
| 操作事件（operation_events） | 275 |
| 结果事件（result_events） | 275 |
| 试玩评审（reviews） | 6 |
| 评审问题（issues/findings） | 3 |
| Bug 复现（bug_repros） | 2（1 已修复 + 1 待修复） |

## 同类可供量（expandable_same_template）

同一工程模板内置 4 名模拟玩家配置（P01–P04），可按「版本×场景×模拟玩家」确定性扩展：

- 有效版本×场景组合：10
- 当前订单使用 2 名模拟玩家：20 条轨迹
- 使用全部 4 名内置模拟玩家：40 条轨迹（已由测试实际构建验证：`build_dataset(players=["P01","P02","P03","P04"])` 得到 40 条轨迹、4 名玩家）
- 评审模板目录：6 条；Bug 复现模板目录：2 份

如客户需要更多评审条目，可在 `delivery/catalog/reviews.json` 追加模板并由 `python -m delivery.build` 重建；内置上限为 40 条轨迹/单套工程，未夸大可按需继续造数据的承诺。
