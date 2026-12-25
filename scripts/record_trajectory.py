#!/usr/bin/env python3
"""Record the playable trajectories (events.jsonl + PNG frames + MP4 video).

Two runs are recorded deterministically from the same rules engine:

* ``run-001``        : scripted hard-mode playthrough that WINS (includes one
                       deliberate wrong pick, one out-of-range pick and one
                       tide swap before winning; then 6 frozen post-win frames).
* ``run-002-timeout``: idle run that FAILS when elapsed exceeds 10.0s
                       (frame 301, 10033.333 ms), then 6 frozen post-fail frames.

Video: frames are rendered by ``engine.renderer`` (pure Python) and muxed to
H.264 MP4 with ffmpeg (``FFMPEG_BIN`` env, ``ffmpeg`` on PATH, or the
``imageio-ffmpeg`` wheel).  ffmpeg is only needed to *record*; verification
of the committed MP4 is pure Python (``engine.mp4_meta``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT / "bridge-crossing"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(REPO_ROOT))

from engine.config import load_config, load_planks  # noqa: E402
from engine.level import valid_display_index  # noqa: E402
from engine.mp4_meta import read_mp4_meta  # noqa: E402
from engine.renderer import render_frame  # noqa: E402
from engine.replay_trace import check_alignment, check_schema, write_jsonl  # noqa: E402
from engine.rules import RunLevel, initial_snapshot, on_frame  # noqa: E402

POST_TERMINAL_FRAMES = 6


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_ffmpeg(explicit: str | None = None) -> str:
    candidates = [explicit, os.environ.get("FFMPEG_BIN"), shutil.which("ffmpeg")]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - environment dependent
        raise SystemExit(
            "ffmpeg not found: set FFMPEG_BIN to a ffmpeg binary (e.g. from the "
            "imageio-ffmpeg wheel) or put ffmpeg on PATH"
        ) from exc


class WinningPolicy:
    """Scripted player: reacts after a few frames, makes two deliberate mistakes."""

    def __init__(self, reaction_frames: int = 3) -> None:
        self.reaction_frames = reaction_frames
        self.wait = reaction_frames
        self.wrong_done = False
        self.invalid_done = False
        self.events: list[str] = []

    def __call__(self, state, frame: int) -> list[str]:
        if state.phase == "win":
            self.events.append(f"frame {frame}: post-win input attempt pick:0")
            return ["pick:0"]
        if state.phase != "select":
            return []
        if frame % state.plan.tide_period_frames == 0:
            self.events.append(f"frame {frame}: tide frame, re-read board")
            return []
        if self.wait > 0:
            self.wait -= 1
            return []
        gap = state.slot
        valid = valid_display_index(state)
        if gap == 1 and not self.wrong_done:
            self.wrong_done = True
            wrong = next(
                i
                for i in range(state.cfg.plank_options)
                if i != valid and state.available[gap][i]
            )
            self.wait = 2
            self.events.append(f"frame {frame}: gap 1 wrong pick index={wrong}")
            return [f"pick:{wrong}"]
        if gap == 2 and not self.invalid_done:
            self.invalid_done = True
            self.wait = 1
            self.events.append(f"frame {frame}: gap 2 out-of-range pick index=9")
            return ["pick:9"]
        self.wait = self.reaction_frames
        self.events.append(f"frame {frame}: gap {gap} valid pick index={valid}")
        return [f"pick:{valid}"]


class IdlePolicy:
    """Never picks; used for the timeout run.  Presses keys after failure to prove freeze."""

    def __init__(self) -> None:
        self.events: list[str] = []

    def __call__(self, state, frame: int) -> list[str]:
        if state.phase == "fail":
            self.events.append(f"frame {frame}: post-fail input attempt pick:0")
            return ["pick:0"]
        return []


def record_run(policy, scene: str, run_id: str, engine_version: str, config, max_frames: int = 400):
    state = RunLevel(scene=scene)
    events = [initial_snapshot(state)]
    inputs_log: list[dict[str, Any]] = [{"frame": 0, "input": []}]
    post_terminal = 0
    while len(events) < max_frames:
        frame = state.frame + 1
        inputs = policy(state, frame)
        event = on_frame(state, inputs)
        events.append(event)
        inputs_log.append({"frame": event["frame"], "input": list(inputs)})
        if event["result_state"] != "playing":
            if event["frozen"]:
                post_terminal += 1
            else:
                post_terminal = 0
            if post_terminal >= POST_TERMINAL_FRAMES:
                break
    else:
        raise SystemExit(f"{run_id}: run did not terminate within {max_frames} frames")
    if post_terminal != POST_TERMINAL_FRAMES:
        raise SystemExit(f"{run_id}: expected {POST_TERMINAL_FRAMES} frozen frames after terminal")

    enriched = []
    for event in events:
        item = {"run": run_id, **event}
        item["version"] = engine_version
        item["config_sha256"] = config.fingerprint()
        enriched.append(item)
    return enriched, inputs_log


def encode_video(ffmpeg: str, frames_dir: Path, frame_count: int, fps: int, out_mp4: Path) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-framerate",
        str(fps),
        "-start_number",
        "0",
        "-i",
        str(frames_dir / "frame_%04d.png"),
        "-frames:v",
        str(frame_count),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-movflags",
        "+faststart",
        "-an",
        str(out_mp4),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"ffmpeg failed ({result.returncode}): {result.stderr[-800:]}")


def render_frames(events: list[dict[str, Any]], config, planks_data, frames_dir: Path) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    for event in events:
        canvas = render_frame(event, config, planks_data)
        canvas.write_png(frames_dir / f"frame_{event['frame']:04d}.png")


def build_run_manifest(
    run_id: str,
    scene: str,
    events: list[dict[str, Any]],
    inputs_log: list[dict[str, Any]],
    config,
    events_dir: Path,
    events_path: Path,
    inputs_path: Path,
    video_path: Path,
    frames_dir: Path,
    fps: int,
) -> dict[str, Any]:
    video_meta = read_mp4_meta(video_path)
    terminal_frame = next(
        event["frame"] for event in events if event["result_state"] in ("win", "fail")
    )
    terminal_event = next(event for event in events if event["frame"] == terminal_frame)
    alignment = check_alignment(events, fps)
    schema = check_schema(events)
    rel = lambda p: str(p.relative_to(events_dir)) if p.is_relative_to(events_dir) else str(p)
    return {
        "scene": scene,
        "seed": int(events[0]["seed"]),
        "fps": fps,
        "result_state": terminal_event["result_state"],
        "terminal_frame": terminal_frame,
        "terminal_elapsed_ms": terminal_event["elapsed_ms"],
        "frame_count": len(events),
        "events": {
            "path": rel(events_path),
            "bytes": events_path.stat().st_size,
            "sha256": sha256_file(events_path),
            "schema_ok": schema["ok"],
            "schema_errors": schema["errors"],
        },
        "inputs": {
            "path": rel(inputs_path),
            "bytes": inputs_path.stat().st_size,
            "sha256": sha256_file(inputs_path),
        },
        "video": {
            "path": rel(video_path),
            "bytes": video_path.stat().st_size,
            "sha256": sha256_file(video_path),
            "codec": video_meta["video"]["codec"],
            "width": video_meta["video"]["width"],
            "height": video_meta["video"]["height"],
            "fps": video_meta["video"]["fps"],
            "sample_count": video_meta["video"]["sample_count"],
            "duration_ms": video_meta["video"]["duration_ms"],
            "movie_duration_ms": video_meta["movie_duration_ms"],
            "major_brand": video_meta["major_brand"],
            "has_mdat": video_meta["has_mdat"],
        },
        "frames": {
            "dir": rel(frames_dir) if frames_dir.exists() else None,
            "count": len(list(frames_dir.glob("frame_*.png"))) if frames_dir.exists() else 0,
        },
        "alignment": {
            "frames_checked": alignment["frames"],
            "first_n": alignment["first_n"],
            "first_n_max_error_ms": alignment["first_n_max_error_ms"],
            "max_error_ms": alignment["max_error_ms"],
            "threshold_ms": alignment["threshold_ms"],
            "ok": alignment["ok"],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(REPO_ROOT / "trajectory"))
    parser.add_argument("--ffmpeg", default=None)
    args = parser.parse_args(argv)

    ffmpeg = find_ffmpeg(args.ffmpeg)
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    config = load_config()
    planks_data = load_planks()
    engine_version = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()

    # --- run-001: winning scripted playthrough (with frames + mp4) ---
    win_policy = WinningPolicy()
    win_events, win_inputs = record_run(win_policy, "main", "run-001", engine_version, config)
    win_events_path = out_dir / "events.jsonl"
    win_inputs_path = out_dir / "inputs.jsonl"
    write_jsonl(win_events_path, win_events)
    write_jsonl(win_inputs_path, win_inputs)
    frames_dir = out_dir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    render_frames(win_events, config, planks_data, frames_dir)
    win_video_path = out_dir / "run-001.mp4"
    encode_video(ffmpeg, frames_dir, len(win_events), config.fps, win_video_path)

    win_manifest = build_run_manifest(
        "run-001", "main", win_events, win_inputs, config, out_dir,
        win_events_path, win_inputs_path, win_video_path, frames_dir, config.fps,
    )

    # --- run-002: idle timeout run ---
    idle_policy = IdlePolicy()
    fail_events, fail_inputs = record_run(idle_policy, "main", "run-002-timeout", engine_version, config)
    fail_events_path = out_dir / "events-timeout.jsonl"
    fail_inputs_path = out_dir / "inputs-timeout.jsonl"
    write_jsonl(fail_events_path, fail_events)
    write_jsonl(fail_inputs_path, fail_inputs)
    with tempfile.TemporaryDirectory(prefix="bridge-fail-frames-") as tmp:
        tmp_frames = Path(tmp) / "frames"
        render_frames(fail_events, config, planks_data, tmp_frames)
        fail_video_path = out_dir / "run-002-timeout.mp4"
        encode_video(ffmpeg, tmp_frames, len(fail_events), config.fps, fail_video_path)
    fail_manifest = build_run_manifest(
        "run-002-timeout", "main", fail_events, fail_inputs, config, out_dir,
        fail_events_path, fail_inputs_path, fail_video_path, out_dir / "frames-timeout-not-exported",
        config.fps,
    )

    manifest = {
        "schema_version": 1,
        "engine_version": engine_version,
        "recorder": "scripts/record_trajectory.py",
        "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ffmpeg": Path(ffmpeg).name,
        "config": config.to_dict(),
        "config_sha256": config.fingerprint(),
        "primary_run": "run-001",
        "runs": {"run-001": win_manifest, "run-002-timeout": fail_manifest},
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for run_id, item in manifest["runs"].items():
        print(
            f"[recorded] {run_id}: {item['frame_count']} frames, result={item['result_state']} "
            f"at frame {item['terminal_frame']} ({item['terminal_elapsed_ms']} ms), "
            f"video={item['video']['path']} {item['video']['bytes']} bytes "
            f"{item['video']['codec']} {item['video']['width']}x{item['video']['height']} "
            f"@{item['video']['fps']}fps x{item['video']['sample_count']} "
            f"alignment max={item['alignment']['max_error_ms']}ms"
        )
    print(f"[written] {manifest_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
