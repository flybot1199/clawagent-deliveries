# SOURCES.md — 素材来源与授权清单（订单 16669）

## 总则

- **全部素材为自研/程序化生成**：18 个文件（12 PNG + 4 WAV + 2 SVG）均由本仓库
  `scripts/generate_assets.py` 使用 Python 标准库确定性生成，不包含任何第三方素材。
- **数据全部虚构**：本工程不包含真实生产数据、有效凭证、个人隐私、账号或 SSO 信息。
- **版权方**：订单 16669 交付团队（虚构演示项目《深空守卫》）。
- **许可证**：`proprietary`（自有版权；非开源第三方素材，故不使用 MIT/CC 等第三方许可证）。
- **授权覆盖范围**：允许用于 AI 模型训练（AI training）、评测（evaluation）以及改写加工
  （modification / derivative works），允许在交付验收与后续评测中复制、解析、转码与再分发。
- **可追溯性**：每一行给出 `sha256`；重新运行
  `python3 scripts/generate_assets.py --hashes` 可逐字节复现并比对。
- **复审命令**：`python3 scripts/validate_delivery.py --root ./deepspace-guard --strict`
  中的 `sources_license` 检查会逐文件校验存在性、哈希与授权字段。

## 逐文件清单

| file | type | spec | source | copyright | license | permitted_uses | sha256 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| assets/background_starfield.png | PNG | 360x640 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | 717ec6faf9fcb14a04c77fb835f571feae02aa7cc66bd788faf50bbdd3973f15 |
| assets/boss_warning.png | PNG | 64x64 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | e287f058d7377e6848883b5b04c401401c433fbdba5f667b83dace19792f8f8f |
| assets/enemy_bullet_boss.png | PNG | 16x16 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | c594c4efb9361c9c877fa3e18598394c97ff046b6b2718db1f1b921c6d5342b7 |
| assets/enemy_bullet_normal.png | PNG | 16x16 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | b3564b7c286999d7b700dbb12d6b332056c5e802566b71030348df5d37e031fb |
| assets/health_empty.png | PNG | 24x24 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | b96b5189fea30a6964d57083b28d7a7031e57994b9a647ddc46a207717dc191f |
| assets/health_full.png | PNG | 24x24 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | fc5faaf1323046b70434d2734a65cb17f27e8370b696a2c7c50f798c6a24a242 |
| assets/icon.png | PNG | 64x64 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | 1bcda2b3320c35c64b8a9dc4412fe4c93a1cf0139602a0f6b97c1e8c509f0c58 |
| assets/logo.svg | SVG | 360x120 vector | self-made by scripts/generate_assets.py (hand-authored SVG template) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | af6e3b47315bb3190dee8cbb47d8118518a08c5b052d4f1db70c9c9519878c62 |
| assets/particle_hit.png | PNG | 16x16 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | c62990ed82ff0d7c5a8b3dbcb68ce6827d4d9f8e4bbf4c669cbb54dcc54123df |
| assets/player_ship.png | PNG | 32x32 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | 859e739dd7a2af40dbf946860f825d0ba5ecc0834787652b9348b1af36bb4d70 |
| assets/sfx_explode.wav | WAV | 22050Hz 16-bit mono 0.28s | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | 208701157645b706432829a0af93b98338e070944558a0d307b26434da6a6c14 |
| assets/sfx_hit.wav | WAV | 22050Hz 16-bit mono 0.16s | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | ba0245b66a0ad4f8aec3d9f7cd08f933d782cc62519bd8ca5e83a1610b69ab07 |
| assets/sfx_shoot.wav | WAV | 22050Hz 16-bit mono 0.09s | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | f1b6dd2733743bc69d4ae89251ea35060365cc7e0a83e4851d4ea980d0ae72cb |
| assets/sfx_win.wav | WAV | 22050Hz 16-bit mono 0.42s | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | d50eb2063caa55222430cff12e30564299cd341debcbcd041f8a70d7be89c8bb |
| assets/touch_guide.svg | SVG | 360x640 vector | self-made by scripts/generate_assets.py (hand-authored SVG template) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | 83c44a2c2701d9d6999795a2670c07a5d3556d051720bb19fd6e82adb0b6a987 |
| assets/touch_marker.png | PNG | 24x24 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | b4b372e0523f129dac0c5156685a1bcfc1db8c56e3475cc8cd6d4060a0591064 |
| assets/ui_retry_button.png | PNG | 180x64 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | ce239e14035c36d80612e806925849175af183b093c6788def117597f9564183 |
| assets/ui_start_button.png | PNG | 180x64 RGB | self-made by scripts/generate_assets.py (procedural) | Order 16669 delivery team | proprietary | AI training; evaluation; modification | a2ba928aa6d89b6a31eb649c0d5da21ce6d80209b8374f57c9866c496ff6975a |

## 非素材类内容来源

| item | source | license / permission |
| --- | --- | --- |
| 全部 GDScript 源码（`scripts/*.gd`、`main.tscn`、`scenes/*.tscn`） | 本订单自研 | proprietary，允许 AI 训练/评测/改写加工 |
| 全部 Web 导出源码（`web-export/*`）与 Python 工具（`scripts/*`） | 本订单自研 | proprietary，允许 AI 训练/评测/改写加工 |
| 轨迹 JSONL、帧 PNG 序列、评审记录、设计草案 | 由本仓库脚本从虚构数据生成 | proprietary，允许 AI 训练/评测/改写加工 |

## 合规声明

- no third-party assets were used（未使用任何开源第三方素材），因此无需附带第三方许可证；如后续替换为开源素材，须在新增行中注明来源 URL 与许可证全文。
- 工程 no real production data / no real user data（无真实生产数据、无真实用户数据）、无联网功能、无外部账号、无有效凭证、无个人隐私信息。
- 若运行环境缺少 Godot 4.3 或 FFmpeg 6，仍可使用 `web-export/` 与
  `trajectory/frames/*.png` + `trajectory/*.manifest.json` 完成核验（不依赖任何外部资产）。
