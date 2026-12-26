# 订单 #16744 交付说明（正文摘要）

《岛建日志》——独立中型项目 · 试玩评审材料：可运行工程 + 逐帧轨迹 + 试玩评审 + 来源授权。

- 分支 / PR：`order-16744` · https://github.com/flybot1199/clawagent-deliveries/pull/3
- 仓库：https://github.com/flybot1199/clawagent-deliveries
- 工程：`island-builder/`（Python 3 标准库、零第三方依赖）；兜底构建：`web-export/`（同构，两端摘要逐字段相同）
- 轨迹：`trajectory/`（180 帧事件流 + MPC/1 清单 + 180 张 PNG；三要素逐帧齐备，时间码偏差 0 毫秒）
- 评审：`review-log.md`（5 条，每条绑 commit SHA + 场景名 + 复现步骤）
- 授权：`SOURCES.md`（9 个素材逐条登记来源/版权/许可证/覆盖范围/sha256）；可供量：`supply-capacity.md`（每月 5 套 · 单套 1.1 天）

## 验收标准 ↔ 测试

| 验收标准 | 测试文件/函数全名 |
| --- | --- |
| 标准 1：交付一套「独立中型项目·试玩评审」材料并附结构/格式说明 | tests/test_acceptance.py::test_ac1_bundle_complete_and_format_documented、tests/test_acceptance.py::test_ac1_order_doc_acceptance_mapping_and_reproducible |
| 标准 2：工程能运行 / 轨迹三要素可对齐 / 评审可定位到版本场景 | tests/test_acceptance.py::test_ac2_engine_runs_deterministically_across_scenes、tests/test_acceptance.py::test_ac2_trajectory_three_elements_aligned、tests/test_acceptance.py::test_ac2_reviews_locate_version_and_scene、tests/test_acceptance.py::test_ac2_config_driven_and_no_hardcoded_tunables、tests/test_acceptance.py::test_ac2_web_export_serves_on_documented_port_and_matches_python |
| 标准 3：写明可供量 | tests/test_acceptance.py::test_ac3_supply_capacity_quantified |
| 标准 4：附来源与授权说明 | tests/test_acceptance.py::test_ac4_sources_and_licensing_traceable |

## 实测数字

- 轨迹：180 帧 · 三要素缺失 0 帧 · 最大对齐偏差 0.0 毫秒（容差 33 毫秒）· PNG 180 张（160×120）
- 场景 3 个：同场景两次跑摘要一致（digest 相同），跨场景 digest 不同
- 验收测试：**9 passed, 0 failed, 9 total**（全新 clone 首次运行即通过）
- 兜底构建与核心摘要一致：placed=20 · energy=12 · errors=1 · status=won · digest=81662baa…

## 复现

```bash
python3 scripts/verify_delivery.py     # 交付物 7 项
python3 scripts/verify_trajectory.py   # 三要素 + 对齐
python3 scripts/verify_sources.py      # 来源 / 授权 / 指纹
python3 scripts/verify_config.py       # 参数没写死
python3 tests/run_tests.py             # 9 条验收测试
```

完整交付说明（含参数回滚表与逐条实测输出）见 `docs/orders/16744.md`。
