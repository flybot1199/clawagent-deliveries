# BrickFall 崩落砖块 · 来源与授权说明

## 1. 总声明

- 本项目全部素材（PNG / WAV / SVG）、源码、轨迹与文档均为**自研原创**，版权归本项目交付方所有，
  许可证标记为 `proprietary`（专有）。
- 授权范围覆盖：**AI 模型训练、评测、回放分析、以及改写加工**（允许修改、裁剪、重新生成衍生素材）。
- 不含真实生产数据、有效凭证、个人隐私、用户账号信息；全部数据由固定种子虚构生成。
- 不含第三方商业素材、字体、图片、音频或代码；无需向任何第三方获取授权。
- 运行依赖（Godot 4.3 MIT、Python 3.12 PSF-2.0、Node.js 18 MIT、FFmpeg 6 仅在可选时）不随工程再分发，
  仅作为工具使用。

## 2. 素材清单（15 项，逐条可核对）

生成脚本：`scripts/gen_assets.py`，固定种子 `ASSET_SEED=20261014`，清单 `assets/manifest.json`
记录每项字节数与 sha256。所有条目：来源=程序化生成（本仓库脚本），版权=本项目，
许可证=`proprietary`，AI 训练/评测/改写=允许。

| # | 文件 | 类型 | 尺寸/时长 | 来源 | 版权 | 许可证 | AI训练/评测/改写 |
|---|---|---|---|---|---|---|---|
| 1 | `assets/png/brick_blue.png` | PNG | 38×18 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 2 | `assets/png/brick_green.png` | PNG | 38×18 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 3 | `assets/png/brick_orange.png` | PNG | 38×18 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 4 | `assets/png/brick_red.png` | PNG | 38×18 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 5 | `assets/png/brick_purple.png` | PNG | 38×18 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 6 | `assets/png/paddle.png` | PNG | 72×12 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 7 | `assets/png/ball.png` | PNG | 16×16 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 8 | `assets/png/background.png` | PNG | 180×320 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 9 | `assets/png/particle_shard.png` | PNG | 8×8 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 10 | `assets/png/ui_panel.png` | PNG | 180×64 | `scripts/gen_assets.py`（seed 20261014） | 本项目 | proprietary | 允许 |
| 11 | `assets/wav/sfx_hit_brick.wav` | WAV | 0.16 s, 22050 Hz mono 16-bit | `scripts/gen_assets.py` 正弦合成 | 本项目 | proprietary | 允许 |
| 12 | `assets/wav/sfx_bounce_paddle.wav` | WAV | 0.12 s, 22050 Hz mono 16-bit | `scripts/gen_assets.py` 正弦合成 | 本项目 | proprietary | 允许 |
| 13 | `assets/wav/sfx_lose.wav` | WAV | 0.35 s, 22050 Hz mono 16-bit | `scripts/gen_assets.py` 正弦合成 | 本项目 | proprietary | 允许 |
| 14 | `assets/svg/icon_pause.svg` | SVG | 24×24 | 本项目手写矢量（脚本输出） | 本项目 | proprietary | 允许 |
| 15 | `assets/svg/icon_restart.svg` | SVG | 24×24 | 本项目手写矢量（脚本输出） | 本项目 | proprietary | 允许 |

## 3. 代码来源

| 模块 | 文件 | 来源 | 许可证 |
|---|---|---|---|
| Godot 玩法逻辑 | `game_logic.gd`, `main.gd`, `frame_logger.gd` | 自研 | proprietary |
| Python 参考引擎 | `engine/sim.py`, `engine/render.py`, `engine/mpc.py`, `engine/config.py` | 自研，仅标准库 | proprietary |
| Web 兜底导出 | `web-export/game.js`, `web-export/app.js`, `web-export/index.html`, `web-export/config.js` | 自研，无第三方库 | proprietary |
| 生成与校验脚本 | `scripts/gen_assets.py`, `scripts/simulate.py`, `scripts/verify_deliverables.py` 等 | 自研，仅标准库 | proprietary |
| 测试 | `tests/*.py` | 自研，仅标准库（pytest 可选，MIT，测试工具；不依赖 Pillow） | proprietary |

## 4. 复核方法

```bash
python3 scripts/gen_assets.py      # 以固定种子重建 15 个素材
python3 -c "import json; m=json.load(open('brickfall/assets/manifest.json')); print(m['counts'], m['total'])"
```
重建后逐文件 sha256 与 `assets/manifest.json` 一致；`tests/test_acceptance.py` 中的授权测试会逐条校验
上述 15 个文件均出现在本文件中且标记 `proprietary`、覆盖 AI 训练/评测/改写。
