#!/usr/bin/env python3
"""gen_trajectory.py — generate trajectory events, per-frame PNGs and run-001.mpc.

Pipeline:
  1. Run the deterministic game engine headlessly (Node web-export runner or the
     Godot harness) -> trajectory/events.jsonl (one JSON object per frame).
  2. Render each frame's draw state (from event.state) to a 192x144 RGB PNG
     using only the Python standard library -> trajectory/frames/frame-XXXX.png.
  3. Pack the PNG sequence + ts_ms timecode index into trajectory/run-001.mpc
     (MPC1 container, see scripts/mpc_format.py).
  4. Write trajectory/manifest.json with counts and alignment metrics.

Run: python3 scripts/gen_trajectory.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import mpc_format  # noqa: E402

WIDTH = 192
HEIGHT = 144
MARGIN_X = 32
MARGIN_Y = 24
CELL_PX = 16
REQUIRED_FIELDS = ["frame", "input", "visible_action", "result_state", "ts_ms",
                   "scene_name", "version_sha", "seed", "state"]

TOWER_COLORS = {
    "arrow": ((202, 166, 58), (240, 214, 96)),
    "cannon": ((96, 106, 120), (148, 160, 174)),
    "frost": ((58, 166, 201), (126, 214, 236)),
}
ENEMY_COLORS = [(184, 58, 58), (217, 122, 43), (122, 58, 184)]


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def encode_png(width: int, height: int, rgb: bytearray) -> bytes:
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


def fill_rect(buf: bytearray, x0: int, y0: int, w: int, h: int, color: tuple[int, int, int]) -> None:
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(WIDTH, x0 + w)
    y1 = min(HEIGHT, y0 + h)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        start = (y * WIDTH + x0) * 3
        buf[start:start + len(row)] = row


def build_path(waypoints: list[list[int]], cell_steps: int) -> dict:
    segments = []
    cells = set()
    offset = 0
    for i in range(len(waypoints) - 1):
        cx1, cy1 = int(waypoints[i][0]), int(waypoints[i][1])
        cx2, cy2 = int(waypoints[i + 1][0]), int(waypoints[i + 1][1])
        x1, y1, x2, y2 = cx1 * cell_steps, cy1 * cell_steps, cx2 * cell_steps, cy2 * cell_steps
        length = abs(x2 - x1) + abs(y2 - y1)
        segments.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "start": offset, "len": length})
        csx = 0 if cx1 == cx2 else (1 if cx2 > cx1 else -1)
        csy = 0 if cy1 == cy2 else (1 if cy2 > cy1 else -1)
        cx, cy = cx1, cy1
        cells.add((cx, cy))
        while (cx, cy) != (cx2, cy2):
            cx += csx
            cy += csy
            cells.add((cx, cy))
        offset += length
    return {"segments": segments, "total_steps": offset, "cells": cells}


def path_position(path: dict, pos_steps: int) -> tuple[int, int]:
    clamped = max(0, min(path["total_steps"], pos_steps))
    for seg in path["segments"]:
        if clamped <= seg["start"] + seg["len"]:
            d = clamped - seg["start"]
            dx = 0 if seg["x2"] == seg["x1"] else (1 if seg["x2"] > seg["x1"] else -1)
            dy = 0 if seg["y2"] == seg["y1"] else (1 if seg["y2"] > seg["y1"] else -1)
            return seg["x1"] + dx * d, seg["y1"] + dy * d
    last = path["segments"][-1]
    return last["x2"], last["y2"]


def render_frame(event: dict, config: dict, path: dict) -> bytes:
    state = event["state"]
    buf = bytearray(bytes((20, 23, 30)) * (WIDTH * HEIGHT))
    cols = int(config["grid_cols"])
    rows = int(config["grid_rows"])
    for cy in range(rows):
        for cx in range(cols):
            x = MARGIN_X + cx * CELL_PX
            y = MARGIN_Y + cy * CELL_PX
            if (cx, cy) in path["cells"]:
                color = (82, 71, 55) if (cx + cy) % 2 == 0 else (74, 64, 50)
            else:
                color = (41, 51, 40) if (cx // 2 + cy // 2) % 2 == 0 else (36, 45, 35)
            fill_rect(buf, x, y, CELL_PX, CELL_PX, color)
            fill_rect(buf, x, y, CELL_PX, 1, (28, 32, 36))
            fill_rect(buf, x, y, 1, CELL_PX, (28, 32, 36))
    # Base core at last waypoint
    waypoints = config["scenes"][event["scene_name"]]["path"]
    bx, by = int(waypoints[-1][0]), int(waypoints[-1][1])
    fill_rect(buf, MARGIN_X + bx * CELL_PX + 1, MARGIN_Y + by * CELL_PX + 1, CELL_PX - 2, CELL_PX - 2, (47, 134, 217))
    fill_rect(buf, MARGIN_X + bx * CELL_PX + 5, MARGIN_Y + by * CELL_PX + 5, CELL_PX - 10, CELL_PX - 10, (226, 244, 255))
    # Towers: [id, type, x, y, cooldown]
    for t in state["towers"]:
        outer, inner = TOWER_COLORS.get(str(t[1]), ((220, 220, 220), (255, 255, 255)))
        tx = MARGIN_X + int(t[2]) * CELL_PX
        ty = MARGIN_Y + int(t[3]) * CELL_PX
        fill_rect(buf, tx + 2, ty + 2, CELL_PX - 4, CELL_PX - 4, outer)
        fill_rect(buf, tx + 5, ty + 5, CELL_PX - 10, CELL_PX - 10, inner)
    # Enemies: [id, hp, pos, slow_frames, slow_percent]
    cell_steps = int(config["cell_steps"])
    for e in state["enemies"]:
        ex, ey = path_position(path, int(e[2]))
        px = MARGIN_X + int(ex * CELL_PX / cell_steps)
        py = MARGIN_Y + int(ey * CELL_PX / cell_steps)
        color = ENEMY_COLORS[int(e[0]) % 3]
        fill_rect(buf, px - 5, py - 5, 10, 10, color)
        if int(e[3]) > 0:
            fill_rect(buf, px - 6, py - 6, 12, 1, (126, 214, 236))
            fill_rect(buf, px - 6, py + 5, 12, 1, (126, 214, 236))
    # HUD: base HP bar (top) + wave pips
    max_hp = max(1, int(config["base_hp"]))
    fill_rect(buf, 4, 2, WIDTH - 8, 5, (60, 28, 28))
    fill_rect(buf, 4, 2, int((WIDTH - 8) * max(0, int(state["base_hp"])) / max_hp), 5, (92, 200, 120))
    for i in range(int(state["wave"])):
        fill_rect(buf, 4 + i * 5, 9, 3, 3, (240, 214, 96))
    # End marker: colored corner
    if event["result_state"] == "victory":
        fill_rect(buf, WIDTH - 10, HEIGHT - 10, 6, 6, (92, 200, 120))
    elif event["result_state"] == "defeat":
        fill_rect(buf, WIDTH - 10, HEIGHT - 10, 6, 6, (232, 90, 74))
    elif event["result_state"] == "manual_quit":
        fill_rect(buf, WIDTH - 10, HEIGHT - 10, 6, 6, (150, 160, 174))
    return encode_png(WIDTH, HEIGHT, buf)


def run_engine(project_dir: Path, plan: str, events_path: Path, scene: str | None,
               seed: int | None, node_bin: str) -> dict:
    runner = project_dir / "web-export" / "run_headless.js"
    with tempfile.TemporaryDirectory() as tmp:
        summary_path = Path(tmp) / "summary.json"
        cmd = [node_bin, str(runner), "--plan", plan, "--out", str(events_path),
               "--summary-out", str(summary_path)]
        if scene:
            cmd += ["--scene", scene]
        if seed is not None:
            cmd += ["--seed", str(seed)]
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"engine runner failed ({proc.returncode}): {proc.stderr}")
        return json.loads(summary_path.read_text(encoding="utf-8"))


def generate(project_dir: Path, plan: str, out_dir: Path, mpc_name: str,
             scene: str | None = None, seed: int | None = None) -> dict:
    config = json.loads((project_dir / "config" / "game_config.json").read_text(encoding="utf-8"))
    version_path = project_dir / "version.json"
    version_sha = json.loads(version_path.read_text(encoding="utf-8"))["version_sha"] if version_path.exists() else "000000000000"
    node_bin = os.environ.get("NODE", shutil.which("node") or "node")
    events_path = out_dir / "events.jsonl"
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        summary = run_engine(project_dir, plan, events_path, scene, seed, node_bin)
    except FileNotFoundError:
        raise RuntimeError("Node.js runtime not found; install Node 18+ or set NODE=/path/to/node")
    summary["version_sha"] = version_sha

    # Re-stamp version_sha in events if version.json was sealed after a raw run.
    lines = []
    events = []
    for raw in events_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        event = json.loads(raw)
        missing = [f for f in REQUIRED_FIELDS if f not in event]
        if missing:
            raise ValueError(f"event frame {event.get('frame')} missing fields {missing}")
        if event.get("version_sha") != version_sha:
            event["version_sha"] = version_sha
        events.append(event)
        lines.append(json.dumps(event, ensure_ascii=False, separators=(",", ":")))
    events_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    scene_name = events[0]["scene_name"] if events else config["default_scene"]
    path = build_path(config["scenes"][scene_name]["path"], int(config["cell_steps"]))
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for old in frames_dir.glob("frame-*.png"):
        old.unlink()

    frames_payload = []
    for event in events:
        png = render_frame(event, config, path)
        (frames_dir / f"frame-{int(event['frame']):04d}.png").write_bytes(png)
        frames_payload.append((int(event["frame"]), int(event["ts_ms"]), png))

    mpc_meta = {
        "fps": int(config["tick_rate_hz"]),
        "width": WIDTH,
        "height": HEIGHT,
        "scene_name": scene_name,
        "version_sha": events[0]["version_sha"] if events else version_sha,
        "seed": int(events[0]["seed"]) if events else int(config["seed_default"]),
    }
    mpc_path = out_dir / mpc_name
    mpc_format.write_mpc(mpc_path, mpc_meta, frames_payload)

    # Verify alignment by reading the MPC back.
    read_header, read_frames = mpc_format.read_mpc(mpc_path)
    ts_diffs = [abs(int(e["ts_ms"]) - int(m["ts_ms"]))
                for e, m in zip(events, read_header["frames"])]
    max_ts_diff = max(ts_diffs) if ts_diffs else 0
    manifest = {
        "format": "MPC1",
        "plan": plan,
        "scene_name": scene_name,
        "seed": int(events[0]["seed"]) if events else 0,
        "version_sha": events[0]["version_sha"] if events else version_sha,
        "fps": int(config["tick_rate_hz"]),
        "width": WIDTH,
        "height": HEIGHT,
        "event_count": len(events),
        "frame_count": len(frames_payload),
        "mpc_header_frame_count": read_header["frame_count"],
        "mpc_frames_readable": len(read_frames),
        "max_ts_diff_ms": max_ts_diff,
        "result_states": sorted({e["result_state"] for e in events}),
        "events_sha256": hashlib.sha256(events_path.read_bytes()).hexdigest(),
        "mpc_sha256": hashlib.sha256(mpc_path.read_bytes()).hexdigest(),
        "mpc_bytes": mpc_path.stat().st_size,
        "events_bytes": events_path.stat().st_size,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate trajectory events, frames and MPC1 container")
    parser.add_argument("--project-dir", default=str(ROOT / "tower-defense"))
    parser.add_argument("--plan", default="run-001")
    parser.add_argument("--out-dir", default=None, help="default: <project-dir>/trajectory")
    parser.add_argument("--mpc-name", default="run-001.mpc")
    parser.add_argument("--scene", default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    project_dir = Path(args.project_dir)
    out_dir = Path(args.out_dir) if args.out_dir else project_dir / "trajectory"
    manifest = generate(project_dir, args.plan, out_dir, args.mpc_name, args.scene, args.seed)

    def rel(p: Path) -> str:
        try:
            return str(p.resolve().relative_to(ROOT))
        except ValueError:
            return str(p)

    print(json.dumps({
        "events": rel(out_dir / "events.jsonl"),
        "frames_dir": rel(out_dir / "frames"),
        "mpc": rel(out_dir / args.mpc_name),
        "manifest": rel(out_dir / "manifest.json"),
        "event_count": manifest["event_count"],
        "frame_count": manifest["frame_count"],
        "mpc_header_frame_count": manifest["mpc_header_frame_count"],
        "max_ts_diff_ms": manifest["max_ts_diff_ms"],
        "scene_name": manifest["scene_name"],
        "seed": manifest["seed"],
        "version_sha": manifest["version_sha"],
        "result_states": manifest["result_states"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
