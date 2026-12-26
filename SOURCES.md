# 《岛建日志》——来源与授权说明

> 逐条登记交付物里的**每一个素材**：来源 / 版权 / 许可证 / 覆盖范围 / 文件指纹。
> 验收标准 4 的口径：素材与代码来源可追溯，授权覆盖 AI 模型训练与评测并允许
> 改写加工；不得含真实生产数据、有效凭证或无权对外交付的第三方内容。

## 1. 素材清单

| 文件 | 来源 | 版权 | 许可证 | 覆盖范围 | sha256 |
| --- | --- | --- | --- | --- | --- |
| `sfx_place.wav` | 自研合成（scripts/gen_assets.py，正弦波 + 包络） | 自有版权（自研脚本产出） | CC0-1.0 | 放置音效：允许 AI 训练 / 评测 / 改写加工 | `2236268d73bd9895f591cf09a9ba9aa0967981344f1c9c61bd3051c354efa600` |
| `sfx_reject.wav` | 自研合成（scripts/gen_assets.py，正弦波 + 包络） | 自有版权（自研脚本产出） | CC0-1.0 | 拒绝音效：允许 AI 训练 / 评测 / 改写加工 | `d3730b1bd2a2d5d18c5caa23678289a74927568ce89ce93f401a6bfd521164ab` |
| `sfx_win.wav` | 自研合成（scripts/gen_assets.py，正弦波 + 包络） | 自有版权（自研脚本产出） | CC0-1.0 | 达成音效：允许 AI 训练 / 评测 / 改写加工 | `4609ea5aeb51a49f5f3de5cc22c5465ce719100607fe4d16ea978435f61ebd52` |
| `tile_stone_a.png` | 自研生成（scripts/gen_assets.py，固定种子 21） | 自有版权（自研脚本产出） | CC0-1.0 | 石料纹理 A：允许 AI 训练 / 评测 / 改写加工 | `7a869a2286e2d27cc2d182da17b688d04c321ee8c5ab698ba8b7e33e9194faa2` |
| `tile_stone_b.png` | 自研生成（scripts/gen_assets.py，固定种子 22） | 自有版权（自研脚本产出） | CC0-1.0 | 石料纹理 B：允许 AI 训练 / 评测 / 改写加工 | `dea6a8d47f4e41b46ef2a45d2c1a49b2a266a75b89bcb6e2a0ce1f2f6c67789a` |
| `tile_water_a.png` | 自研生成（scripts/gen_assets.py，固定种子 31） | 自有版权（自研脚本产出） | CC0-1.0 | 水面纹理 A：允许 AI 训练 / 评测 / 改写加工 | `8dea4bc6696cb5ee8d012d04864e5da4edfb64ce1a02e67bb3c910d9cf6e8af0` |
| `tile_water_b.png` | 自研生成（scripts/gen_assets.py，固定种子 32） | 自有版权（自研脚本产出） | CC0-1.0 | 水面纹理 B：允许 AI 训练 / 评测 / 改写加工 | `b70f393c7c4d66244dd5e731ea6d3481e5e193022f6cc699c72de3f59119a858` |
| `tile_wood_a.png` | 自研生成（scripts/gen_assets.py，固定种子 11） | 自有版权（自研脚本产出） | CC0-1.0 | 木纹纹理 A：允许 AI 训练 / 评测 / 改写加工 | `7246ecc99333a30d91a75f9f5b57d50850ed64be3666cd83c8a9cebe24e9ad09` |
| `tile_wood_b.png` | 自研生成（scripts/gen_assets.py，固定种子 12） | 自有版权（自研脚本产出） | CC0-1.0 | 木纹纹理 B：允许 AI 训练 / 评测 / 改写加工 | `5cf86396a69e2d53a72661e4584612106f1ef58e71e8e822896d59ba98e00195` |

## 2. 代码与文档

| 对象 | 来源 | 版权 | 许可证 | 覆盖范围 |
| --- | --- | --- | --- | --- |
| `island-builder/*.py`、`web-export/*`（代码） | 本单自研（见 `island-builder/CHANGELOG.md`） | 自有版权 | 专有（交付方保留所有权，授予评审方使用权） | 允许 AI 训练 / 评测 / 改写加工 |
| `README.md`、`design-draft.md`、`review-log.md`、`supply-capacity.md`、`docs/orders/16744.md`（文档） | 本单自研 | 自有版权 | 专有（同上） | 允许 AI 训练 / 评测 / 改写加工 |
| `trajectory/*`（轨迹、帧序列） | 本单用自研工程生成（数据全部虚构） | 自有版权 | 专有（同上） | 允许 AI 训练 / 评测 / 改写加工 |
| 测试数据（地形、输入计划、评审条目） | 本单虚构生成（种子见 `island-builder/scenes.json`） | 自有版权 | 专有（同上） | 允许 AI 训练 / 评测 / 改写加工 |

## 3. 第三方内容：**没有**

- 本单**不含任何第三方素材、第三方代码或第三方数据集** ⇒ ⇒ 不存在
  「来源不明 / 无授权 / 商业可用性存疑」的内容。
- 依赖只有 **Python 3 标准库**（`zlib` / `struct` / `wave` / `json` /
  `hashlib` / `http.server`）⇒ ⇒ 这些是 Python 自身的许可（PSF），
  不随本交付物分发。
- 可选的 **Node.js ≥ 18** 只用于复核兜底构建与核心同构（不产生交付物）。

## 4. 合规自查（逐条）

| 红线 | 结论 |
| --- | --- |
| 含真实生产数据 | **无** —— 全部数据由 `scripts/gen_assets.py` 与 `island-builder/scenes.json` 的固定种子虚构生成 |
| 含个人隐私 | **无** —— 没有姓名、联系方式、身份信息 |
| 含有效凭证 | **无** —— 仓库里没有密钥、口令、令牌或连接串 |
| 无授权第三方内容 | **无** —— 素材与代码均为本单自研（见 §1 / §2） |
| 授权是否覆盖 AI 训练 / 评测 / 改写 | **覆盖** —— §1、§2 每一行都写明覆盖范围 |
| 素材指纹是否可核对 | **可核对** —— §1 的 sha256 与磁盘文件一致（`python3 scripts/verify_sources.py` 会核对） |
