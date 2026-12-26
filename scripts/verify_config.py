#!/usr/bin/env python3
"""《岛建日志》配置校验：**没有硬编码可调参数** + 浏览器配置与工程配置一致。

# 干什么用的

```bash
python3 scripts/verify_config.py
```

# 校验两件事

1. **配置驱动**：`island-builder/*.py` 与 `web-export/*.{js,html}` 的**代码**
   里**不许出现** `config.json` 里那些可调参数的字面值（网格边长、帧数、
   帧长、帧率、画面尺寸、端口、工时上限、容差……）⇒ ⇒ 改参数**只改
   `config.json`**，代码不用动 ⇒ ⇒ 「行为可调」是**被查出来的**，不是嘴上说说。
   - 注释与文档字符串**不查**（那是给人读的，允许写「33 毫秒」这类说明）。
   - `web-export/config.js` **不查**（它就是配置的浏览器副本，本来就该有这些数）。
   - 可供量（每月几套、单套几天）**不查**：那是**文档里的数字**
     （`supply-capacity.md`），由 `scripts/verify_delivery.py` 与验收测试核对。
2. **两份配置一致**：`web-export/config.js`（浏览器侧）必须由
   `island-builder/config.json` **生成**出来且内容一致 ⇒ ⇒
   兜底构建与 Python 核心读的是同一份参数。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402

# 这些路径上的数值**不许**在代码里写死（只能来自 config.json）
TUNABLE_PATHS = [
    ("engine", "grid_size"),
    ("engine", "frames_per_run"),
    ("engine", "fps"),
    ("engine", "frame_duration_ms"),
    ("engine", "max_missing_frames"),
    ("engine", "alignment_tolerance_ms"),
    ("engine", "energy_start"),
    ("render", "frame_width"),
    ("render", "frame_height"),
    ("web", "port"),
]

# 扫描范围（`web-export/config.js` 是生成的配置副本 ⇒ 不查）
SCAN_TARGETS = [
    ("island-builder", ".py"),
    ("web-export", ".js"),
    ("web-export", ".html"),
]
SKIP_NAMES = {"config.js"}

PY_DOC_RE = re.compile(r'"""[\s\S]*?"""')
PY_LINE_COMMENT_RE = re.compile(r"#.*$", re.M)
JS_BLOCK_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
JS_LINE_COMMENT_RE = re.compile(r"//.*$", re.M)


def strip_comments(text: str, suffix: str) -> str:
    """去掉注释与文档字符串（只留**代码**）。"""
    if suffix == ".py":
        text = PY_DOC_RE.sub('""', text)
        return PY_LINE_COMMENT_RE.sub("", text)
    text = JS_BLOCK_COMMENT_RE.sub("", text)
    return JS_LINE_COMMENT_RE.sub("", text)


def tunable_values(config: dict):
    out = []
    for section, key in TUNABLE_PATHS:
        value = config[section][key]
        if isinstance(value, float) and value == int(value):
            out.append(("%s.%s" % (section, key), int(value)))
        elif isinstance(value, float):
            out.append(("%s.%s" % (section, key), value))
        else:
            out.append(("%s.%s" % (section, key), value))
    return out


def pattern_for(value) -> str:
    """一个数值在源码里的字面形态（整数 / 小数）。"""
    if isinstance(value, float):
        return re.escape(("%f" % value).rstrip("0").rstrip("."))
    return re.escape(str(value))


def main() -> int:
    config = engine.load_config()
    values = tunable_values(config)
    scanned = []
    violations = []

    for folder, suffix in SCAN_TARGETS:
        folder_path = os.path.join(ROOT, folder)
        if not os.path.isdir(folder_path):
            continue
        for name in sorted(os.listdir(folder_path)):
            if not name.endswith(suffix) or name in SKIP_NAMES:
                continue
            rel = os.path.join(folder, name)
            path = os.path.join(ROOT, rel)
            raw = open(path, encoding="utf-8").read()
            code = strip_comments(raw, suffix)
            scanned.append(rel)
            for label, value in values:
                rx = re.compile(r"(?<![\w.])%s(?![\w.])" % pattern_for(value))
                for m in rx.finditer(code):
                    line_no = code.count("\n", 0, m.start()) + 1
                    line = code.splitlines()[line_no - 1].strip()
                    violations.append("%s:%d 写死了 %s（=%s）：%s"
                                      % (rel, line_no, label, value, line))

    # ---- 浏览器配置与工程配置一致 ----
    proc = subprocess.run([sys.executable, os.path.join(HERE, "build_web_config.py"), "--check"],
                          capture_output=True, text=True)
    sync = proc.returncode == 0
    if not sync:
        violations.append("web-export/config.js 与 island-builder/config.json 不一致"
                          "（跑 python3 scripts/build_web_config.py 重新生成）")

    if violations:
        for v in violations:
            print("FAIL config: %s" % v)
        print("summary: tunables=%d scanned=%d literal_violations=%d config_js_sync=%s"
              % (len(values), len(scanned), len(violations), str(sync).lower()))
        return 1

    print("OK config: tunables=%d scanned_python=%d scanned_js=%d scanned_html=%d "
          "literal_violations=0 config_js_sync=true"
          % (len(values),
             len([s for s in scanned if s.endswith(".py")]),
             len([s for s in scanned if s.endswith(".js")]),
             len([s for s in scanned if s.endswith(".html")])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
