#!/usr/bin/env python3
"""Run the deterministic BrickFall reference simulation and emit artifacts.

Outputs (relative to --project, default brickfall/):
  trajectory/events.jsonl          frame, input, result_state, ts_ms
  trajectory/frames/frame_NNNN.png per-frame palette PNG fallback
  trajectory/run-001.mpc           self-contained MPC/1 timeline bundle

Usage:
  python3 scripts/simulate.py                      # regenerate default run
  python3 scripts/simulate.py --no-frames          # skip PNG rendering
  python3 scripts/simulate.py --seed 7             # override seed
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = REPO_ROOT / "brickfall"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from engine.config import load_config  # noqa: E402
from engine.mpc import write_mpc  # noqa: E402
from engine.render import render_frame  # noqa: E402
from engine.sim import RunSession, autopilot_input  # noqa: E402


def simulate(cfg: dict, render: bool = True) -> dict:
    """Return {"records": [...], "frames_png": [...], "meta": {...}, "session": ...}."""
    game = cfg["game"]
    traj = cfg["trajectory"]
    fps = game["fps"]
    dt = 1.0 / fps
    session = RunSession(traj["seed"], cfg)
    records = []
    frames_png = []
    index = 0
    while not session.ended:
        dx = autopilot_input(session, traj["autopilot_offsets"], game["paddle_deadzone"])
        session.ApplyInput(dx)
        session.OnFrame(dt)
        state = session.result_state()
        ts_ms = round(index * 1000.0 / fps, 3)
        records.append({
            "frame": index,
            "input": {"dx": int(dx)},
            "result_state": state,
            "ts_ms": ts_ms,
        })
        if render:
            frames_png.append(render_frame(state, cfg))
        index += 1
        if index > game["max_frames"] + 1:
            raise RuntimeError("simulation did not terminate")
    scale = game["render_scale"]
    meta = {
        "format": "MPC/1",
        "run_id": traj["run_id"],
        "scene_name": traj["scene_name"],
        "version_sha": traj["version_sha"],
        "seed": traj["seed"],
        "fps": fps,
        "dt_ms": round(1000.0 / fps, 3),
        "logical_width": game["width"],
        "logical_height": game["height"],
        "width_px": int(round(game["width"] * scale)),
        "height_px": int(round(game["height"] * scale)),
        "frame_count": len(records),
        "final_status": session.status,
        "end_reason": session.end_reason,
        "final_score": session.score,
        "generator": "scripts/simulate.py",
    }
    return {
        "records": records,
        "frames_png": frames_png,
        "meta": meta,
        "session": session,
    }


def write_artifacts(project_dir: Path, cfg: dict, render: bool = True) -> dict:
    result = simulate(cfg, render=render)
    records = result["records"]
    frames_png = result["frames_png"]
    meta = result["meta"]
    traj = cfg["trajectory"]

    project_dir = Path(project_dir)
    events_path = project_dir / traj["events_file"]
    mpc_path = project_dir / traj["mpc_file"]
    frames_dir = project_dir / traj["frames_dir"]
    events_path.parent.mkdir(parents=True, exist_ok=True)
    mpc_path.parent.mkdir(parents=True, exist_ok=True)

    with events_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")

    if render:
        if frames_dir.exists():
            shutil.rmtree(frames_dir)
        frames_dir.mkdir(parents=True, exist_ok=True)
        mpc_frames = []
        for rec, png in zip(records, frames_png):
            name = f"frame_{rec['frame']:04d}.png"
            (frames_dir / name).write_bytes(png)
            mpc_frames.append({
                "frame": rec["frame"],
                "tc_ms": rec["ts_ms"],
                "input": rec["input"],
                "result_state": rec["result_state"],
                "png": png,
            })
        write_mpc(str(mpc_path), meta, mpc_frames)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=str(PROJECT_DIR), help="brickfall project directory")
    parser.add_argument("--config", default=None, help="path to config.json")
    parser.add_argument("--seed", type=int, default=None, help="override trajectory seed")
    parser.add_argument("--no-frames", action="store_true", help="skip frame PNG / MPC output")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.seed is not None:
        cfg["trajectory"]["seed"] = args.seed
    project_dir = Path(args.project)
    write_artifacts(project_dir, cfg, render=not args.no_frames)
    if not args.quiet:
        print(json.dumps({
            "project": str(project_dir.relative_to(REPO_ROOT)) if project_dir.is_relative_to(REPO_ROOT) else str(project_dir),
            "seed": cfg["trajectory"]["seed"],
            "frames": len(load_events(project_dir / cfg["trajectory"]["events_file"])),
        }, ensure_ascii=False))
    return 0


def load_events(path: Path) -> list:
    events = []
    with Path(path).open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


if __name__ == "__main__":
    raise SystemExit(main())
