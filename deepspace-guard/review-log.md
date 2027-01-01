# 试玩评审记录 — 订单 16669

全部为虚构演示评审；每条绑定 `version_sha`（见 `CHANGELOG.md`）与 `scene_name`
（menu/main/boss/end 四类场景），并用 `trajectory_ref = run-XXX#frame` 定位到具体轨迹帧。
`repro_steps` 中的帧号、坐标与按钮矩形均可在对应轨迹 JSONL / PNG 中复核。

| review_id | version_sha | scene_name | problem_type | repro_steps | note | trajectory_ref |
| --- | --- | --- | --- | --- | --- | --- |
| RV-001 | b927211740059da250e74adeeb26cedfc87619b5 | main | input_mapping | 1. 打开 v0.2.0；2. 在 main 场景把触点拖到 (0, 0)；3. 核对玩家坐标被钳制在 (8, 8) 而不是越出 360x640 战场 | 触点越界会导致飞船贴边出界；已在 OnTouch 用 touch.margin=8 钳制，run-001 第 10 帧可见玩家 x=180.0 在合法范围内 | run-001#10 |
| RV-002 | d7dc58a65dede9be825c526085f8198401676cf5 | main | difficulty_balance | 1. 打开 v0.3.0；2. 从开局静止站桩到第 81 个游戏帧（全局第 84 帧）；3. 统计第 2 波弹量应为 base_count 3 + count_step 1 = 4 发 | 原第 2 波仍为 3 发、难度曲线平坦；改为基线 3 发、每波 +1、每 80 帧一波后，波次弹量 3/4/5/6 递增，run-001 第 90 帧 wave=2 且 4 发均在下落 | run-001#90 |
| RV-003 | 94795c34b6b55446bfeb8a5ca63e0bce7a02b067 | boss | collision_bug | 1. 打开 v0.4.0；2. 在 boss 场景（游戏帧 161 起）站桩受击；3. 连续两发间隔 3 帧的子弹不应同时结算，检查 hp 每 2 帧最多扣 1 | 同一帧多颗子弹命中曾一次扣多血；加入 hit_invuln_frames=2 后 run-002 在 boss 场景第 200 帧 hp 稳定递减且无重复扣血 | run-001#200 |
| RV-004 | b466c9f8fb807c697b78f82ae2349362e84b27a5 | end | ui_flow | 1. 打开 v0.5.0 用 run-002 输入站桩；2. 全局第 187 帧结算 DEFEAT；3. 点 RETRY 按钮中心 (180, 392) 后应回到 main 且血量恢复 5 | 此前 RETRY 不清空弹幕与血量导致立即再次失败；retry_session 重置 hp/score/bullets/RNG 后，run-003 第 192 帧起进入第二局并最终通关 | run-002#187 |
| RV-005 | 680b8605bd89ec5766a7ca166595d33971a7d2fe | menu | layout | 1. 用 HTTP 服务打开 web-export/index.html（360x640 视口）；2. 菜单第 0 帧点 START 按钮中心 (180, 432)；3. 检查第 4 帧切到 main 且按钮矩形等于 config.touch.start_button 90,400,180,64 | 早期按钮写死在脚本里，改配置后不生效；现由 apply_config/start_button 配置矩形驱动，帧 0 与帧 4 的场景切换可逐帧核对 | run-001#0 |
| RV-006 | aa17d7da3e89938c54277160ad9f29f0524f43b2 | boss | trajectory_alignment | 1. 打开 v0.9.0 轨迹 run-003；2. 检查 boss 场景第 399-401 帧 ts_ms 差值应为 17 与 16 毫秒；3. 对照 manifest.json 同名帧 PNG 时间戳误差应 <= 33ms | 早期用浮点累加导致时间戳漂移；改为 round(frame*1000/fps) 后整条轨迹最大相邻间隔误差 0.67ms，三要素逐帧对齐 | run-003#400 |
