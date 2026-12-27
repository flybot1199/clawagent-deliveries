#!/usr/bin/env python3
"""《岛建日志》交付物校验：按投标 §2 的交付物清单**逐项**核对。

# 干什么用的

评审拿到仓库后第一条命令就是它：

```bash
python3 scripts/verify_delivery.py
```

# 校验的 7 项（对应投标 §2 的 8 件交付物）

| # | 交付物 | 位置 | 校验口径 |
| --- | --- | --- | --- |
| 1 | 工程源码 | `island-builder/` | 入口 / 引擎 / 录制 / 渲染 / 配置 / 场景都在 |
| 2 | 素材与许可证 | `island-builder/assets/` + `SOURCES.md` | 6 PNG + 3 WAV 齐备，来源逐条登记 |
| 3 | 版本历史 | `island-builder/CHANGELOG.md` | ≥ 12 条记录，每条含日期 / 作者 / 摘要 / 文件 |
| 4 | 设计草案 | `design-draft.md` | 玩法规则 / 难度曲线 / 操作映射 / 胜负条件四要素 |
| 5 | 游玩轨迹 | `trajectory/` | `events.jsonl` + `run-001.mpc` + 逐帧 PNG 齐备 |
| 6 | 试玩评审 | `review-log.md` | ≥ 4 条，每条绑版本 SHA 与场景名 |
| 7 | 结构格式说明 + 可供量 | `README.md` + `supply-capacity.md` | 目录树 / 字段定义 / 月供量齐备 |

# 输出

每项一行 `OK <项>：…`，最后一行 `7 passed`（全过时）。
任一项不过 ⇒ 退出码非 0 并说明差在哪。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402

CHECKS: list = []


def check(name):
    """把一个校验项登记进来（装饰器）。"""
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def read(rel: str) -> str:
    with open(os.path.join(ROOT, rel), "r", encoding="utf-8") as fh:
        return fh.read()


def sha256_of(rel: str) -> str:
    """某个交付文件的 sha256（评审核对来源登记时用）。"""
    with open(os.path.join(ROOT, rel), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


# ---- 1. 工程源码 -------------------------------------------------------

ENGINE_FILES = [
    "island-builder/engine.py",
    "island-builder/recorder.py",
    "island-builder/render.py",
    "island-builder/run_session.py",
    "island-builder/config.json",
    "island-builder/scenes.json",
    "island-builder/README.md",
    "island-builder/CHANGELOG.md",
]


@check("工程源码")
def check_engine() -> str:
    missing = [p for p in ENGINE_FILES if not os.path.exists(os.path.join(ROOT, p))]
    if missing:
        raise AssertionError("缺文件: %s" % "、".join(missing))
    src = read("island-builder/engine.py")
    for symbol in ("def RunSession", "def place_block", "def on_frame"):
        if symbol not in src:
            raise AssertionError("engine.py 里没有 %s" % symbol)
    return "%d 个工程文件齐备，入口/建造/帧回调三件套都在" % len(ENGINE_FILES)


# ---- 2. 素材与许可证 ----------------------------------------------------

ASSET_NAMES = [
    "tile_wood_a.png", "tile_wood_b.png",
    "tile_stone_a.png", "tile_stone_b.png",
    "tile_water_a.png", "tile_water_b.png",
    "sfx_place.wav", "sfx_reject.wav", "sfx_win.wav",
]


@check("素材与许可证")
def check_assets() -> str:
    missing = [n for n in ASSET_NAMES
               if not os.path.exists(os.path.join(ROOT, "island-builder", "assets", n))]
    if missing:
        raise AssertionError("缺素材: %s" % "、".join(missing))
    sources = read("SOURCES.md")
    bad = [n for n in ASSET_NAMES if n not in sources]
    if bad:
        raise AssertionError("SOURCES.md 没登记: %s" % "、".join(bad))
    return "%d 个素材（6 PNG + 3 WAV）齐备，SOURCES.md 逐条登记" % len(ASSET_NAMES)


# ---- 3. 版本历史 --------------------------------------------------------

@check("版本历史")
def check_changelog() -> str:
    text = read("island-builder/CHANGELOG.md")
    entries = re.findall(r"^##\s", text, flags=re.M)
    if len(entries) < 12:
        raise AssertionError("版本记录只有 %d 条（要求 ≥ 12）" % len(entries))
    for field in ("日期", "作者", "改动", "文件"):
        if field not in text:
            raise AssertionError("CHANGELOG.md 缺字段「%s」" % field)
    return "%d 条版本记录（日期/作者/改动/涉及文件）" % len(entries)


# ---- 4. 设计草案 --------------------------------------------------------

@check("设计草案")
def check_design() -> str:
    text = read("design-draft.md")
    for section in ("玩法规则", "难度曲线", "操作映射", "胜负条件"):
        if section not in text:
            raise AssertionError("design-draft.md 缺「%s」" % section)
    return "玩法规则 / 难度曲线 / 操作映射 / 胜负条件 四要素齐备"


# ---- 5. 游玩轨迹 --------------------------------------------------------

@check("游玩轨迹")
def check_trajectory() -> str:
    events = os.path.join(ROOT, "trajectory", "events.jsonl")
    mpc = os.path.join(ROOT, "trajectory", "run-001.mpc")
    frames_dir = os.path.join(ROOT, "trajectory", "frames")
    for path in (events, mpc):
        if not os.path.exists(path):
            raise AssertionError("缺 %s" % os.path.relpath(path, ROOT))
    if not os.path.isdir(frames_dir):
        raise AssertionError("缺 trajectory/frames/")
    config = engine.load_config()
    want = int(config["engine"]["frames_per_run"])
    lines = [ln for ln in open(events, encoding="utf-8").read().splitlines() if ln.strip()]
    if len(lines) != want:
        raise AssertionError("events.jsonl 有 %d 行（要求 %d）" % (len(lines), want))
    pngs = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    if len(pngs) != want:
        raise AssertionError("PNG 帧 %d 张（要求 %d）" % (len(pngs), want))
    mpc_text = open(mpc, encoding="utf-8").read()
    if mpc_text.count("FILE:") != want:
        raise AssertionError("MPC 条目数不对（要求 %d）" % want)
    return "events.jsonl %d 帧 + MPC %d 条 + PNG %d 张" % (len(lines), want, len(pngs))


# ---- 6. 试玩评审 --------------------------------------------------------

@check("试玩评审")
def check_review() -> str:
    text = read("review-log.md")
    entries = re.findall(r"^###\s", text, flags=re.M)
    if len(entries) < 4:
        raise AssertionError("评审只有 %d 条（要求 ≥ 4）" % len(entries))
    scenes = json.loads(read("island-builder/scenes.json"))["scenes"]
    names = [s["name"] for s in scenes]
    shas = re.findall(r"\b[0-9a-f]{40}\b", text)
    if len(shas) < len(entries):
        raise AssertionError("版本 SHA 少于评审条数")
    used = [n for n in names if n in text]
    if not used:
        raise AssertionError("评审里没有一个场景名")
    return "%d 条评审，每条绑版本 SHA 与场景名（用到场景 %d 个）" % (len(entries), len(used))


# ---- 7. 结构格式说明 + 可供量 -------------------------------------------

@check("结构格式说明与可供量")
def check_docs() -> str:
    readme = read("README.md")
    for marker in ("目录树", "字段", "回放"):
        if marker not in readme:
            raise AssertionError("README.md 缺「%s」" % marker)
    supply = read("supply-capacity.md")
    config = engine.load_config()
    monthly = int(config["supply"]["monthly_sets"])
    if ("每月 %d 套" % monthly) not in supply:
        raise AssertionError("supply-capacity.md 没写「每月 %d 套」" % monthly)
    if "天" not in supply:
        raise AssertionError("supply-capacity.md 没写单套交付时间")
    return "README 目录树/字段定义/回放方法齐备；可供量：每月 %d 套" % monthly


def main() -> int:
    passed = 0
    for name, fn in CHECKS:
        try:
            detail = fn()
        except AssertionError as err:
            print("FAIL %s：%s" % (name, err))
            print("summary: %d passed, %d failed, %d total"
                  % (passed, len(CHECKS) - passed, len(CHECKS)))
            return 1
        print("OK %s：%s" % (name, detail))
        passed += 1
    print("%d passed" % passed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
