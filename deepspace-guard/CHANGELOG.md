# 版本历史 — 《深空守卫》Deep Space Guard

10 个提交版本与 10 个 git tag（v0.1.0 ~ v1.0.0）一一对应；`sha` 为可用
`git cat-file -e <sha>^{commit}` 验证的完整提交哈希。所有日期为 2027-01-01（虚构演示工程）。

| version | tag | sha | date | author | summary | files |
| --- | --- | --- | --- | --- | --- | --- |
| v0.1.0 | v0.1.0 | 24cf744460c0b5fe4af6df21c4f5b63e7667d723 | 2027-01-01 | clawagent <clawagent@local> | 工程骨架：Godot 4.3 竖屏 360x640、场景表 menu/main/boss/end、Android/iOS 导出预设、默认配置 | project.godot; export_presets.cfg; config/game_config.json; main.tscn; scenes/menu.tscn; scenes/boss.tscn; scenes/end.tscn; scripts/menu.gd; scripts/boss.gd; scripts/end.gd |
| v0.2.0 | v0.2.0 | b927211740059da250e74adeeb26cedfc87619b5 | 2027-01-01 | clawagent <clawagent@local> | 配置加载器（DSG_CONFIG_PATH + DSG_* 环境变量覆盖）、mulberry32 PRNG、OnTouch 触控映射、会话重置/结算辅助 | scripts/game_config.gd; scripts/prng.gd; scripts/touch_input.gd; scripts/session.gd |
| v0.3.0 | v0.3.0 | d7dc58a65dede9be825c526085f8198401676cf5 | 2027-01-01 | clawagent <clawagent@local> | SpawnWave(n)：逐波递增弹量、自机狙偏移、Boss 波速度倍率，全部读取配置 | scripts/spawner.gd |
| v0.4.0 | v0.4.0 | 94795c34b6b55446bfeb8a5ca63e0bce7a02b067 | 2027-01-01 | clawagent <clawagent@local> | OnFrame(dt)：玩家跟随触控、弹幕推进、碰撞与无敌帧、存活计分、波次与场景切换 | scripts/game_engine.gd |
| v0.5.0 | v0.5.0 | b466c9f8fb807c697b78f82ae2349362e84b27a5 | 2027-01-01 | clawagent <clawagent@local> | 主场景控制器（menu/main/boss/end 切换、RETRY 重开）、固定 60Hz 步进、JSONL 轨迹记录器 | scripts/main.gd; scripts/trajectory_logger.gd |
| v0.6.0 | v0.6.0 | 3548117da3ad8ec2ec3e0a682d6da94bf3442b82 | 2027-01-01 | clawagent <clawagent@local> | 18 个自研素材（12 PNG + 4 WAV + 2 SVG）与确定性程序化生成脚本 | assets/*; scripts/generate_assets.py |
| v0.7.0 | v0.7.0 | fae8a54852af0def8c66ed1c609888d921e34a41 | 2027-01-01 | clawagent <clawagent@local> | SOURCES.md：逐文件来源、版权、proprietary 许可与 sha256，覆盖 AI 训练/评测/改写加工 | SOURCES.md |
| v0.8.0 | v0.8.0 | 680b8605bd89ec5766a7ca166595d33971a7d2fe | 2027-01-01 | clawagent <clawagent@local> | HTML5 Canvas 移动端兜底运行时（触摸拖动、菜单/结算按钮、配置 fetch、canvas 渲染） | web-export/index.html; web-export/app.js |
| v0.9.0 | v0.9.0 | aa17d7da3e89938c54277160ad9f29f0524f43b2 | 2027-01-01 | clawagent <clawagent@local> | 3 条确定性轨迹（clear/defeat/retry）JSONL、session 输入、1002 帧 PNG + manifest、跨语言回放校验 | scripts/prng.py; scripts/ref_engine.py; scripts/generate_trajectories.py; scripts/render_frames.py; scripts/verify_trajectory.js; trajectory/* |
| v1.0.0 | v1.0.0 | 6c2a678df0d2f6dc0744995288c5e97327e363fd | 2027-01-01 | clawagent <clawagent@local> | 设计草案、参数载体与回滚说明、可供量说明、无硬编码扫描器、交付校验脚本 | design-draft.md; config/README.md; supply-capacity.md; scripts/check_no_hardcode.py; scripts/validate_delivery.py |

## 说明

- 后续交付整理提交（README、评审记录、测试与订单报告）不计入游戏版本 tag；
  评审记录中的 `version_sha` 均指向上表 10 个版本之一。
- 版本 SHA 可通过 `git rev-parse v1.0.0^{commit}` 等方式复核。
