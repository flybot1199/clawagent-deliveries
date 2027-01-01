# 参数与配置载体（config/game_config.json）

## 载体与生效方式

- **唯一配置载体**：`deepspace-guard/config/game_config.json`（JSON，schema_version=1）。
  Godot 端由 `scripts/game_config.gd` 读取，Web 端由 `web-export/app.js` 以
  `fetch('../config/game_config.json')` 读取，Python 参考实现由 `scripts/ref_engine.py`
  的 `load_config()` 读取。
- **切换配置文件**：设置环境变量 `DSG_CONFIG_PATH=/abs/path/game_config.json`（Godot 与 Python 均支持；
  Web 端用 URL 参数 `?config=../config/other.json`）。
- **单参数临时覆盖**：`game_config.json` 的 `env_overrides` 表声明了 10 个环境变量
  （`DSG_PLAYER_SPEED`、`DSG_HIT_RADIUS`、`DSG_MAX_HP`、`DSG_HIT_INVULN_FRAMES`、
  `DSG_BULLET_SPEED`、`DSG_BOSS_SPEED_MULTIPLIER`、`DSG_WAVE_FRAMES`、`DSG_CLEAR_FRAMES`、
  `DSG_BOSS_START_WAVE`、`DSG_MAX_FRAMES`），启动时由配置加载器按表自动应用。
  Web 端对应 `window.DSG_ENV = { DSG_CLEAR_FRAMES: "60" }`（在 `app.js` 之前设置）。
- **是否需要重启**：需要。配置在进程/页面启动时读取一次，修改 JSON 或环境变量后必须重启
  游戏进程（或刷新页面）才生效；不会热重载。轨迹 JSONL 由固定配置生成，改配置后需重新运行
  `python3 scripts/generate_trajectories.py && python3 scripts/render_frames.py` 才能保持一致。
- **触控边界参数**：`touch.margin = 8.0`（`OnTouch` 钳制边距）与 `touch.start_button` /
  `touch.retry_button` 矩形同样只存在于配置文件中；回滚值分别为 8.0、矩形 90/400/180/64 与 90/360/180/64。

## 回滚方法

1. 环境变量覆盖：`unset DSG_<NAME>` 即回到 `game_config.json` 中的值。
2. 配置文件：`git checkout -- deepspace-guard/config/game_config.json` 回到版本库默认值。
3. 回滚基准值（当前版本 v1.0.0 默认值）：

| 环境变量 | 配置路径 | 回滚值 |
| --- | --- | --- |
| DSG_PLAYER_SPEED | player.speed | 480.0 |
| DSG_HIT_RADIUS | player.hit_radius | 8.0 |
| DSG_MAX_HP | player.max_hp | 5 |
| DSG_HIT_INVULN_FRAMES | player.hit_invuln_frames | 2 |
| DSG_BULLET_SPEED | bullet.speed | 330.0 |
| DSG_BOSS_SPEED_MULTIPLIER | bullet.boss_speed_multiplier | 1.15 |
| DSG_WAVE_FRAMES | session.wave_frames | 80 |
| DSG_CLEAR_FRAMES | session.clear_frames | 300 |
| DSG_BOSS_START_WAVE | session.boss_start_wave | 3 |
| DSG_MAX_FRAMES | timing.max_frames | 900 |

## 无硬编码证明

`scripts/check_no_hardcode.py` 对 5 个逻辑文件做 AST/字面量扫描：
`scripts/ref_engine.py`、`deepspace-guard/web-export/game.js`、
`deepspace-guard/scripts/game_engine.gd`、`spawner.gd`、`session.gd`。
只允许单位/索引常量 `0, 1, 2, 10, 1000`；配置里的特征数值
（360, 640, 560, 480, 330, 80, 300, 180, 64, 500, 400, 24, 25, 18）不得作为字面量出现在逻辑代码中。

复核命令与输出（Python 3.12.3，2027-01-01 实测）：

```
$ python3 scripts/check_no_hardcode.py
{"ok": true, "violations": 0, "distinctive_hits": 0, "files": ["scripts/ref_engine.py", "deepspace-guard/web-export/game.js", "deepspace-guard/scripts/game_engine.gd", "deepspace-guard/scripts/spawner.gd", "deepspace-guard/scripts/session.gd"]}
```

`tests/test_delivery.py::DeliveryTests::test_config_env_override_takes_effect` 还会以
`DSG_CLEAR_FRAMES=24` 实测：不改代码即可让通关帧从 303 提前到 27（见 docs/orders/16669.md）。
