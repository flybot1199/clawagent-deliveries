#!/usr/bin/env python3
"""《岛建日志》——试玩会话入口（把一个场景跑成一整段可回放的轨迹）。

# 用法

```bash
# 跑一个场景，产出 events.jsonl + run-001.mpc + PNG 帧序列
python3 island-builder/run_session.py --scene scene-harbor-build --out trajectory

# 只跑逻辑，不出图（快，用于回归）
python3 island-builder/run_session.py --scene scene-forest-build --out /tmp/scratch --no-frames
```

# 产出

| 文件 | 内容 |
| --- | --- |
| `<out>/events.jsonl` | 逐帧三要素（`frame` / `input` / `visible_action` / `result_state`） |
| `<out>/run-001.mpc` | MPC/1 播放清单（时间码与 `events.jsonl` 对齐） |
| `<out>/frames/frame-XXXX.png` | 逐帧画面 |

# 复现性

同一个场景名 ⇒ 同一份输出（**逐字节**）⇒ ⇒ 评审可以自己重跑并比对
（`scripts/verify_trajectory.py` 就是这么核的）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import engine  # noqa: E402
import recorder as recorder_mod  # noqa: E402
import render as render_mod  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="《岛建日志》试玩会话入口")
    p.add_argument("--scene", default=None, help="场景名（默认用 scenes.json 的第一个）")
    p.add_argument("--out", required=True, help="产出目录")
    p.add_argument("--seed", type=int, default=None, help="覆盖场景种子（默认用场景自带的）")
    p.add_argument("--frames", type=int, default=None, help="跑多少帧（默认用 config.json）")
    p.add_argument("--no-frames", action="store_true", help="只出事件与清单，不渲染 PNG")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    config = engine.load_config()
    scenes = engine.load_scenes()
    session = engine.RunSession(args.seed, args.scene, config, scenes)
    if args.frames is not None:
        session.frames = int(args.frames)
    rec = recorder_mod.Recorder(config, session.scene["name"])
    recorder_mod.run_and_record(session, rec)

    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    events_path = os.path.join(out_dir, config["recorder"]["events_file"])
    mpc_path = os.path.join(out_dir, config["recorder"]["mpc_file"])
    frames_rel = os.path.join(config["paths"]["frames_dir"])
    frames_dir = os.path.join(out_dir, "frames")

    rec.write_events(events_path)
    rec.write_mpc(mpc_path, frames_rel)
    if not args.no_frames:
        render_mod.write_frames(session, config, frames_dir, rec)

    summary = session.summary()
    summary["events"] = events_path
    summary["mpc"] = mpc_path
    summary["frames_rendered"] = 0 if args.no_frames else len(rec.records)
    summary["alignment_max_delta_ms"] = max(
        [d["delta_ms"] for d in rec.alignment_deltas()] or [0.0])
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
