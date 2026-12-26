#!/usr/bin/env python3
"""《岛建日志》来源与授权校验：逐条核对 `SOURCES.md`。

# 干什么用的

```bash
python3 scripts/verify_sources.py
```

# 校验口径（对应验收标准 4）

`SOURCES.md` 的每一行必须写清 5 件事：

| 列 | 要求 |
| --- | --- |
| 文件 | 必须是 `island-builder/assets/` 下真实存在的文件 |
| 来源 | 写明（自研生成 / 第三方） |
| 版权 | 写明（自有 / 第三方） |
| 许可证 | 写明（CC0 / 专有 / …） |
| 覆盖范围 | 必须写明是否覆盖 **AI 训练 / 评测 / 改写加工** |

另外：**sha256 必须与磁盘上的文件一致** ⇒ ⇒ 说明登记的不是随手写的。

# 硬红线

- 不允许出现真实生产数据、个人隐私、有效凭证
- 不允许出现没有授权来源的第三方商业素材
"""

from __future__ import annotations

import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402

ASSETS_DIR = os.path.join(ROOT, "island-builder", "assets")
COVERAGE_KEYWORDS = ("训练", "评测", "改写")


def main() -> int:
    config = engine.load_config()
    assets_rel = config["paths"]["assets_dir"]
    assets_dir = os.path.join(ROOT, assets_rel)
    if not os.path.isdir(assets_dir):
        print("FAIL sources: 缺素材目录 %s" % assets_rel)
        return 1
    required = sorted(f for f in os.listdir(assets_dir) if not f.startswith("."))

    sources_path = os.path.join(ROOT, "SOURCES.md")
    if not os.path.exists(sources_path):
        print("FAIL sources: 缺 SOURCES.md")
        return 1
    text = open(sources_path, encoding="utf-8").read()

    # ⚠️ **只取「素材清单」那张表**（文档里还有代码/文档/红线的表 ⇒ ⇒
    #    那些行不是素材行 ⇒ ⇒ 混进来会误判）。
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and "素材" in line:
            start = i + 1
            break
    if start is None:
        print("FAIL sources: SOURCES.md 里没有「素材清单」小节")
        return 1
    table_lines = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        table_lines.append(line)

    rows = []
    for line in table_lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if cells[0] in ("文件", "---") or set(cells[0]) <= set("-: "):
            continue
        rows.append(cells)

    problems = []
    hashes_ok = 0
    licenses_ok = 0
    coverage_ok = 0
    seen = set()
    for cells in rows:
        name = os.path.basename(cells[0])
        seen.add(name)
        if name not in required:
            problems.append("%s 不是素材目录里的文件" % name)
            continue
        joined = " | ".join(cells)
        digest = hashlib.sha256(open(os.path.join(assets_dir, name), "rb").read()).hexdigest()
        if digest in joined:
            hashes_ok += 1
        else:
            problems.append("%s 的 sha256 与磁盘不一致" % name)
        if len(cells) >= 4 and cells[3] and cells[3] not in ("—", "-", "许可证"):
            licenses_ok += 1
        else:
            problems.append("%s 的许可证列为空" % name)
        if any(k in joined for k in COVERAGE_KEYWORDS):
            coverage_ok += 1
        else:
            problems.append("%s 没写覆盖范围（训练/评测/改写）" % name)

    missing_rows = [n for n in required if n not in seen]
    for n in missing_rows:
        problems.append("SOURCES.md 没登记 %s" % n)

    if problems:
        for p in problems:
            print("FAIL sources: %s" % p)
        return 1

    print("OK sources: required=%d rows=%d hashes_ok=%d licenses_ok=%d coverage_ok=%d"
          % (len(required), len(rows), hashes_ok, licenses_ok, coverage_ok))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
