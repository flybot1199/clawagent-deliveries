#!/usr/bin/env python3
"""把 `island-builder/config.json` 生成成浏览器能直接用的 `web-export/config.js`。

# 为什么要有这一步

兜底构建必须在**浏览器里**拿到同一份配置 ⇒ ⇒ 而浏览器不能读本地 JSON 文件
（要 `fetch`，还得配 CORS）⇒ ⇒ 于是把同一份配置**生成**成一段 JS
（`var ISLAND_CONFIG = {...}`）⇒ ⇒ 浏览器 `<script src="config.js">` 就能用。

# 为什么要「生成」而不是「手抄」

手抄的那份迟早和 `config.json` 不同步 ⇒ ⇒ `scripts/verify_config.py` 会
核对两份**内容一致**（键值逐个比）⇒ ⇒ 不同步就退出非 0。

# 用法

```bash
python3 scripts/build_web_config.py          # 写 web-export/config.js
python3 scripts/build_web_config.py --check  # 只核对，不写
```
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402

CONFIG_JSON = os.path.join(ROOT, "island-builder", "config.json")
CONFIG_JS = os.path.join(ROOT, "web-export", "config.js")

HEADER = """// 《岛建日志》——浏览器侧的工程配置。
//
// ⚠️ **本文件是生成的**（`python3 scripts/build_web_config.py`）⇒ ⇒ 别手改
// ⇒ ⇒ 改 `island-builder/config.json`，然后重新生成 ⇒ ⇒
// ⇒ `scripts/verify_config.py` 会核对两份是否一致。
"""


def render_js(config: dict) -> str:
    body = json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True)
    return "%s\nvar ISLAND_CONFIG = %s;\n\nif (typeof module !== 'undefined' && module.exports) {\n  module.exports = ISLAND_CONFIG;\n}\n" % (HEADER, body)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="生成 / 核对 web-export/config.js")
    p.add_argument("--check", action="store_true", help="只核对，不写")
    args = p.parse_args(argv)

    config = engine.load_config(CONFIG_JSON)
    wanted = render_js(config)
    if args.check:
        if not os.path.exists(CONFIG_JS):
            print("FAIL config_js_missing: %s 不存在" % CONFIG_JS)
            return 1
        with open(CONFIG_JS, "r", encoding="utf-8") as fh:
            have = fh.read()
        if have != wanted:
            print("FAIL config_js_out_of_sync: web-export/config.js 与 island-builder/config.json 不一致")
            print("     重新生成：python3 scripts/build_web_config.py")
            return 1
        print("OK config_js: 与 island-builder/config.json 一致")
        return 0

    os.makedirs(os.path.dirname(CONFIG_JS), exist_ok=True)
    with open(CONFIG_JS, "w", encoding="utf-8") as fh:
        fh.write(wanted)
    print("OK config_js: 已生成 %s" % os.path.relpath(CONFIG_JS, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
