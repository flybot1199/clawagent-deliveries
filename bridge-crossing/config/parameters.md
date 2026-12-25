# 参数载体说明（bridge-crossing）

本文件说明参数改在哪里、怎么生效、怎么回滚。**所有可调参数只存在于 JSON 配置文件中**；
`engine/level.py`、`engine/rules.py`、`engine/replay_trace.py`、`engine/replay.py` 不包含任何
平衡数值字面量（由 `scripts/ast_audit.py` 的 AST 扫描证明，结果见 `docs/orders/16644.md`）。

## 1. 载体

| 文件 | 作用 |
|---|---|
| `config/game.json` | 本单交付使用的困难级参数（当前生效值见下表） |
| `config/game.rollback.json` | 回滚基线（上一稳定参数，完整可加载的配置） |
| `config/planks.json` | 桥板属性表与缺口需求表（规则数据，非调参项） |
| `scenes.json` | 场景注册表：`main`（seed 7632）、`smoke`（seed 1） |

## 2. 当前值与回滚值

| 参数 | 当前值（`config/game.json`） | 回滚值（`config/game.rollback.json`） | 生效方式 |
|---|---:|---:|---|
| `time_limit_ms` | 10000 | 12000 | 下一次 `RunLevel` 立即生效 |
| `wrong_pick_penalty_ms` | 750 | 500 | 同上 |
| `invalid_pick_penalty_ms` | 250 | 200 | 同上 |
| `walk_ms` | 350 | 300 | 同上 |
| `tide_period_ms` | 2000 | 2000 | 同上 |
| `fps` | 30 | 30 | 同上 |
| `gap_count` | 5 | 5 | 同上 |
| `plank_options` | 4 | 4 | 同上 |
| `seed` | 7632 | 7632 | 同上 |

回滚值是上一稳定版参数（更低惩罚、更宽松时限），写入于第 5 条修复提交（见 `repo-log.md`）。

## 3. 怎么生效

- **Python 引擎**：`load_config()` 在每次构造 `RunLevel` 时读取配置，**无需重启**任何服务。
  - 单次运行覆盖：环境变量 `BRIDGE_<FIELD>`（字段名大写），支持
    `BRIDGE_TIME_LIMIT_MS`、`BRIDGE_WRONG_PICK_PENALTY_MS`、`BRIDGE_INVALID_PICK_PENALTY_MS`、
    `BRIDGE_WALK_MS`、`BRIDGE_TIDE_PERIOD_MS`、`BRIDGE_FPS`、`BRIDGE_GAP_COUNT`、
    `BRIDGE_PLANK_OPTIONS`、`BRIDGE_SEED`、`BRIDGE_CANVAS_WIDTH`、`BRIDGE_CANVAS_HEIGHT`。
  - 换配置文件：`BRIDGE_CONFIG=bridge-crossing/config/game.rollback.json`。
  - 非法值（类型错误、越界、未知 `BRIDGE_*` 变量）在加载时抛 `ConfigError`，不会静默回退。
- **HTML5 Web 版**：配置由 `python3 scripts/sync_config.py` 从 JSON 生成 `web/config.js`；
  改 JSON 后重跑该脚本并刷新页面即可，无服务端进程、无需重启。

## 4. 怎么回滚

```bash
# 方式 A：临时回滚（单次运行）
BRIDGE_CONFIG=bridge-crossing/config/game.rollback.json python3 bridge-crossing/tests/run_smoke.py

# 方式 B：持久回滚（覆盖当前配置后重新生成 web/config.js）
cp bridge-crossing/config/game.rollback.json bridge-crossing/config/game.json
python3 scripts/sync_config.py
```

恢复当前值：把上表「当前值」一列写回 `config/game.json`（10000 / 750 / 250 / 350），再跑一次
`python3 scripts/sync_config.py`。
