# 素材来源与授权声明（bridge-crossing/assets）

- 本目录下 4 张 PNG 纹理（`textures/plank_*.png`）与 2 段 WAV 音效（`sounds/pick.wav`、`sounds/tide.wav`）
  全部由仓库内 `scripts/build_assets.py` 以固定种子 `16644` 程序化生成，**不含任何第三方采样、字体或图片**。
- 授权：**CC0 1.0 Universal**（公共领域贡献，<https://creativecommons.org/publicdomain/zero/1.0/>）。
  权利人放弃全部著作权及邻接权，明确允许用于 AI 模型训练、评测、复制、修改与再分发，无需署名。
- 可追溯：`assets/manifest.json` 记录每个文件的路径、字节数、sha256、尺寸/时长与来源；
  重新执行 `python3 scripts/build_assets.py` 可逐字节复现（sha256 不变）。
- 字体：渲染器使用的 5x7 点阵字体由 `bridge-crossing/engine/font.py` 内置定义，非第三方字体文件。

许可证全文与项目级说明另见仓库根目录 `THIRD_PARTY.md`。
