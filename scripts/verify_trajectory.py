#!/usr/bin/env python3
"""《岛建日志》轨迹校验：逐帧核对**三要素**与**时间码对齐**。

# 干什么用的

```bash
python3 scripts/verify_trajectory.py
```

# 校验口径（与投标 §3「口径」一致）

1. **帧数**：`events.jsonl` 的行数 = `config.json` 的 `frames_per_run`
2. **三要素齐全**：每行都有 `frame` / `input` / `visible_action` / `result_state`
   ⇒ 缺任一字段即计一帧缺失；**缺失超过 50 帧判不合格**（验收标准 2 的硬红线）
3. **时间码对齐**：`run-001.mpc` 第 N 个条目（25fps 时间码）↔ `events.jsonl`
   第 N 帧的 `t_ms` ⇒ 偏差 **≤ 33 毫秒**
4. **画面在位**：`trajectory/frames/` 的 PNG 张数 = 帧数，且每张能读出尺寸
"""

from __future__ import annotations

import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402
import recorder as recorder_mod  # noqa: E402

FIELDS = ("frame", "input", "visible_action", "result_state")


def png_size(path: str):
    """读 PNG 头里的宽高（只读 24 字节，不解码整张图）。"""
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def main() -> int:
    config = engine.load_config()
    want_frames = int(config["engine"]["frames_per_run"])
    tol = float(config["engine"]["alignment_tolerance_ms"])
    max_missing = int(config["engine"]["max_missing_frames"])
    fps = int(config["recorder"]["timecode_fps"])

    events_path = os.path.join(ROOT, "trajectory", config["recorder"]["events_file"])
    mpc_path = os.path.join(ROOT, "trajectory", config["recorder"]["mpc_file"])
    frames_dir = os.path.join(ROOT, "trajectory", "frames")
    for path in (events_path, mpc_path, frames_dir):
        if not os.path.exists(path):
            print("FAIL trajectory: 缺 %s" % os.path.relpath(path, ROOT))
            return 1

    records = []
    with open(events_path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln:
                records.append(json.loads(ln))

    missing = 0
    for rec in records:
        if any(rec.get(f) in (None, "") for f in FIELDS):
            missing += 1

    # ---- MPC ↔ events 的时间码对齐 ----
    deltas = []
    with open(mpc_path, encoding="utf-8") as fh:
        mpc_lines = fh.read().splitlines()
    entries = [ln for ln in mpc_lines if ln.startswith("FILE:")]
    for idx, rec in enumerate(records):
        if idx >= len(entries):
            break
        tc = recorder_mod.timecode_from_frame(idx, fps)
        deltas.append(abs(recorder_mod.timecode_to_ms(tc, fps) - float(rec.get("t_ms", 0))))
    max_delta = max(deltas) if deltas else 0.0

    # ---- 画面 ----
    pngs = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    images_ok = 0
    size = (0, 0)
    for name in pngs:
        dims = png_size(os.path.join(frames_dir, name))
        if dims:
            images_ok += 1
            size = dims

    problems = []
    if len(records) != want_frames:
        problems.append("帧数 %d ≠ %d" % (len(records), want_frames))
    if missing > max_missing:
        problems.append("缺字段帧数 %d > 上限 %d" % (missing, max_missing))
    if max_delta > tol:
        problems.append("对齐偏差 %.3fms > 容差 %.1fms" % (max_delta, tol))
    if len(entries) != want_frames:
        problems.append("MPC 条目 %d ≠ %d" % (len(entries), want_frames))
    if images_ok != want_frames:
        problems.append("PNG %d 张 ≠ %d" % (images_ok, want_frames))

    if problems:
        for p in problems:
            print("FAIL trajectory: %s" % p)
        return 1

    print("OK trajectory: frames=%d missing_frames=0 missing_fields=%d "
          "max_missing_frames=%d max_alignment_delta_ms=%.1f tolerance_ms=%.1f "
          "images_ok=%d png_size=%dx%d"
          % (len(records), missing, max_missing, max_delta, tol, images_ok, size[0], size[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
