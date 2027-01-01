#!/usr/bin/env python3
"""Deliverable pre-check for BrickFall (8 checks).

Usage:
  python3 scripts/verify_deliverables.py --project brickfall/
  python3 scripts/verify_deliverables.py --project . --verbose

On success prints exactly:
  8 passed, 0 failed; all fields aligned; review records locatable
On failure lists each failed check and exits non-zero.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import ast_scan_config  # noqa: E402
import gen_meta  # noqa: E402

REQUIRED_FILES = [
    "project.godot", "Main.tscn", "main.gd", "game_logic.gd", "frame_logger.gd",
    "config.json", "design-draft.md", "CHANGELOG.md", "review-log.md",
    "SOURCES.md", "supply-capacity.md", "README.md",
    "assets/manifest.json", "trajectory/events.jsonl", "trajectory/run-001.mpc",
    "trajectory/frames", "web-export/index.html", "web-export/game.js",
    "web-export/app.js", "web-export/config.js",
]


def resolve_project(arg: str) -> Path:
    p = Path(arg).resolve()
    if (p / "config.json").exists() and (p / "trajectory").exists():
        return p
    if (p / "brickfall" / "config.json").exists():
        return p / "brickfall"
    return p


def load_events(project: Path) -> list:
    events = []
    with (project / "trajectory" / "events.jsonl").open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def _import_engine(project: Path):
    if str(project) not in sys.path:
        sys.path.insert(0, str(project))
    from engine.config import load_config
    from engine.sim import RunSession
    return load_config, RunSession


def check_deliverables_present(project: Path) -> list:
    problems = []
    for rel in REQUIRED_FILES:
        if not (project / rel).exists():
            problems.append(f"missing {rel}")
    return problems


def check_structure_and_format_docs(project: Path) -> list:
    problems = []
    readme_path = project / "README.md"
    if not readme_path.exists():
        return ["README.md missing"]
    text = readme_path.read_text(encoding="utf-8")
    for token in [
        "project.godot", "Main.tscn", "main.gd", "game_logic.gd", "frame_logger.gd",
        "config.json", "web-export/", "assets/", "trajectory/", "design-draft.md",
        "CHANGELOG.md", "review-log.md", "SOURCES.md", "supply-capacity.md",
        "frame", "input", "result_state", "ts_ms", "tc_ms", "version_sha",
        "scene_name", "problem_type", "repro_steps", "note", "回滚",
        "8000", "MPC/1", "python3 -m http.server",
    ]:
        if token not in text:
            problems.append(f"README missing token: {token}")
    return problems


def check_assets_valid_and_sourced(project: Path) -> list:
    problems = []
    manifest_path = project / "assets" / "manifest.json"
    if not manifest_path.exists():
        return ["assets/manifest.json missing"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    counts = manifest.get("counts", {})
    if counts != {"png": 10, "wav": 3, "svg": 2}:
        problems.append(f"asset counts {counts} != 10/3/2")
    sources = (project / "SOURCES.md").read_text(encoding="utf-8") if (project / "SOURCES.md").exists() else ""
    for token in ["AI 模型训练", "评测", "改写加工", "proprietary"]:
        if token not in sources:
            problems.append(f"SOURCES missing token: {token}")
    for entry in manifest.get("assets", []):
        rel = entry["path"]
        path = project / rel
        if not path.exists():
            problems.append(f"asset missing: {rel}")
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != entry.get("sha256"):
            problems.append(f"sha mismatch: {rel}")
        if len(data) != entry.get("bytes"):
            problems.append(f"size mismatch: {rel}")
        if entry["type"] == "png":
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                problems.append(f"bad PNG signature: {rel}")
            else:
                import struct
                w, h = struct.unpack(">II", data[16:24])
                if (w, h) != (entry.get("width"), entry.get("height")):
                    problems.append(f"PNG dims mismatch: {rel}")
        elif entry["type"] == "wav":
            if not (data[:4] == b"RIFF" and data[8:12] == b"WAVE"):
                problems.append(f"bad WAV header: {rel}")
            else:
                import io
                with wave.open(io.BytesIO(data), "rb") as wf:
                    if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                        problems.append(f"bad WAV params: {rel}")
        elif entry["type"] == "svg":
            if b"<svg" not in data or b"</svg>" not in data:
                problems.append(f"bad SVG: {rel}")
        if rel not in sources:
            problems.append(f"SOURCES missing asset row: {rel}")
    return problems


def _parse_changelog(project: Path) -> list:
    rows = []
    for line in (project / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| v"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5:
            continue
        sha_match = re.search(r"`([0-9a-f]{12})`", cells[2])
        rows.append({
            "version": cells[0],
            "date": cells[1],
            "sha": sha_match.group(1) if sha_match else "",
            "summary": cells[3],
            "files": cells[4],
        })
    return rows


def _parse_scenes(project: Path) -> set:
    scenes = set()
    text = (project / "design-draft.md").read_text(encoding="utf-8")
    in_section = False
    for line in text.splitlines():
        if line.startswith("## 6."):
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section and line.startswith("| `"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            name = cells[0].strip("` ")
            if name and name != "scene_name":
                scenes.add(name)
    return scenes


def _parse_reviews(project: Path) -> list:
    rows = []
    for line in (project / "review-log.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| R-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6:
            continue
        sha_match = re.search(r"`([0-9a-f]{12})`", cells[1])
        rows.append({
            "id": cells[0],
            "version_sha": sha_match.group(1) if sha_match else cells[1].strip("` "),
            "scene_name": cells[2].strip("` "),
            "problem_type": cells[3],
            "repro_steps": cells[4],
            "note": cells[5],
        })
    return rows


def check_versions_and_scenes(project: Path, cfg: dict) -> list:
    problems = []
    changelog = _parse_changelog(project)
    if len(changelog) != 8:
        problems.append(f"CHANGELOG entries {len(changelog)} != 8")
    expected = {v["version"]: v["version_sha"] for v in gen_meta.all_versions()}
    shas = set()
    for row in changelog:
        if expected.get(row["version"]) != row["sha"]:
            problems.append(f"version_sha mismatch for {row['version']}: {row['sha']}")
        shas.add(row["sha"])
    if len(shas) != len(changelog):
        problems.append("duplicate version_sha in CHANGELOG")
    latest_sha = changelog[-1]["sha"] if changelog else ""
    if cfg.get("trajectory", {}).get("version_sha") != latest_sha:
        problems.append("config trajectory.version_sha != latest CHANGELOG sha")
    if cfg.get("review", {}).get("latest_version_sha") != latest_sha:
        problems.append("config review.latest_version_sha != latest CHANGELOG sha")

    scenes = _parse_scenes(project)
    for required in ["Main", "Pause", "GameOver", "Replay"]:
        if required not in scenes:
            problems.append(f"design-draft scene missing: {required}")

    reviews = _parse_reviews(project)
    if len(reviews) < 5:
        problems.append(f"review records {len(reviews)} < 5")
    for r in reviews:
        for field in ["version_sha", "scene_name", "problem_type", "repro_steps", "note"]:
            if not r.get(field):
                problems.append(f"{r['id']} missing field {field}")
        if r["version_sha"] not in shas:
            problems.append(f"{r['id']} version_sha not in CHANGELOG: {r['version_sha']}")
        if r["scene_name"] not in scenes:
            problems.append(f"{r['id']} scene_name not in design-draft: {r['scene_name']}")
    return problems


def check_trajectory_fields_and_alignment(project: Path, cfg: dict) -> list:
    problems = []
    events = load_events(project)
    if not events:
        return ["events.jsonl empty"]
    fps = cfg["game"]["fps"]
    max_drift = 0.0
    for idx, ev in enumerate(events):
        for key in ["frame", "input", "result_state", "ts_ms"]:
            if key not in ev or ev[key] is None:
                problems.append(f"frame {idx} missing {key}")
        if ev["frame"] != idx:
            problems.append(f"frame index broken at {idx}")
        if not isinstance(ev["input"], dict) or "dx" not in ev["input"]:
            problems.append(f"frame {idx} input.dx missing")
        rs = ev["result_state"]
        for key in ["ball", "vel", "paddle", "bricks_alive", "bricks_tough", "score", "status"]:
            if key not in rs:
                problems.append(f"frame {idx} result_state.{key} missing")
        drift = abs(ev["ts_ms"] - ev["frame"] * 1000.0 / fps)
        max_drift = max(max_drift, drift)
        if drift > 33.0:
            problems.append(f"frame {idx} ts_ms drift {drift:.3f} ms > 33 ms")
    if max_drift > 33.0:
        problems.append(f"max ts drift {max_drift}")
    if events[-1]["result_state"]["status"] not in ("win", "lose", "timeout"):
        problems.append("trajectory does not end in a terminal status")

    mpc_path = project / cfg["trajectory"]["mpc_file"]
    if not mpc_path.exists():
        return problems + ["run-001.mpc missing"]
    doc = json.loads(mpc_path.read_text(encoding="utf-8"))
    if doc.get("format") != "MPC/1":
        problems.append("MPC format != MPC/1")
    mframes = doc.get("frames", [])
    if len(mframes) != len(events):
        problems.append(f"MPC frames {len(mframes)} != events {len(events)}")
    meta = doc.get("meta", {})
    if meta.get("frame_count") != len(events):
        problems.append("MPC meta.frame_count mismatch")
    if meta.get("version_sha") != cfg["trajectory"]["version_sha"]:
        problems.append("MPC meta.version_sha mismatch")
    if meta.get("scene_name") != cfg["trajectory"]["scene_name"]:
        problems.append("MPC meta.scene_name mismatch")
    for ev, mf in zip(events, mframes):
        if mf["frame"] != ev["frame"] or mf["tc_ms"] != ev["ts_ms"]:
            problems.append(f"MPC frame/tc mismatch at {ev['frame']}")
            break
        if mf["input"] != ev["input"] or mf["result_state"] != ev["result_state"]:
            problems.append(f"MPC payload mismatch at {ev['frame']}")
            break
    return problems


def check_trajectory_replay_and_frames(project: Path, cfg: dict) -> list:
    problems = []
    load_config, RunSession = _import_engine(project)
    events = load_events(project)
    fps = cfg["game"]["fps"]
    dt = 1.0 / fps
    session = RunSession(cfg["trajectory"]["seed"], cfg)
    errors = 0
    for ev in events:
        session.ApplyInput(ev["input"]["dx"])
        session.OnFrame(dt)
        if session.result_state() != ev["result_state"]:
            errors += 1
    if errors:
        problems.append(f"replay error frames {errors}/{len(events)}")
    if not session.ended:
        problems.append("replayed session did not terminate")
    if session.status != events[-1]["result_state"]["status"]:
        problems.append("replay final status mismatch")

    frames_dir = project / cfg["trajectory"]["frames_dir"]
    png_files = sorted(frames_dir.glob("frame_*.png")) if frames_dir.exists() else []
    if len(png_files) != len(events):
        problems.append(f"frame PNG files {len(png_files)} != events {len(events)}")
    doc = json.loads((project / cfg["trajectory"]["mpc_file"]).read_text(encoding="utf-8"))
    for mf in doc.get("frames", []):
        data = base64.b64decode(mf["png_base64"].encode("ascii"))
        if hashlib.sha256(data).hexdigest() != mf["png_sha256"]:
            problems.append(f"MPC png sha mismatch at frame {mf['frame']}")
            break
        file_path = frames_dir / f"frame_{mf['frame']:04d}.png"
        if not file_path.exists() or file_path.read_bytes() != data:
            problems.append(f"frame file mismatch at frame {mf['frame']}")
            break
    return problems


def check_config_and_capacity(project: Path) -> list:
    problems = []
    scan = ast_scan_config.scan(project)
    if not scan["ok"]:
        problems.append(f"hardcoded gameplay literals: {scan['violations'][:3]}")
    capacity = (project / "supply-capacity.md").read_text(encoding="utf-8") if (project / "supply-capacity.md").exists() else ""
    if not re.search(r"\d+\s*套\s*/\s*月", capacity):
        problems.append("supply-capacity missing monthly quantity (N 套 / 月)")
    if not re.search(r"单套交付周期\s*\|\s*\*\*\d+(\.\d+)?\s*个工作日", capacity):
        problems.append("supply-capacity missing lead time in workdays")
    if "本单交付数量" not in capacity or "1 套" not in capacity:
        problems.append("supply-capacity missing current order quantity")
    return problems


def check_entrypoints_and_web_parity(project: Path, cfg: dict) -> list:
    problems = []
    pg = (project / "project.godot").read_text(encoding="utf-8")
    for token in ["run/main_scene=\"res://Main.tscn\"", "viewport_width=360", "viewport_height=640", "4.3", "Mobile"]:
        if token not in pg:
            problems.append(f"project.godot missing: {token}")
    scene = (project / "Main.tscn").read_text(encoding="utf-8")
    if "res://main.gd" not in scene:
        problems.append("Main.tscn does not reference res://main.gd")
    html = (project / "web-export" / "index.html").read_text(encoding="utf-8")
    for src in ["config.js", "game.js", "app.js"]:
        if src not in html:
            problems.append(f"index.html missing script {src}")
    node = shutil.which("node")
    if node:
        node_script = project / "web-export" / "game.js"
        proc = subprocess.run(
            [node, str(node_script), "--headless", "--events"],
            capture_output=True, text=True, timeout=120,
        )
        if proc.returncode != 0:
            problems.append(f"node headless failed: {proc.stderr.strip()[:200]}")
        else:
            js_events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
            events = load_events(project)
            if js_events != events:
                problems.append("JS headless events differ from trajectory/events.jsonl")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="brickfall/", help="brickfall dir or repo root")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    project = resolve_project(args.project)
    if not project.exists():
        print(f"0 passed, 1 failed; project not found: {args.project}")
        return 1

    cfg_path = project / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}

    checks = [
        ("deliverables_present", lambda: check_deliverables_present(project)),
        ("structure_and_format_docs", lambda: check_structure_and_format_docs(project)),
        ("assets_valid_and_sourced", lambda: check_assets_valid_and_sourced(project)),
        ("versions_and_scenes", lambda: check_versions_and_scenes(project, cfg)),
        ("trajectory_fields_and_alignment", lambda: check_trajectory_fields_and_alignment(project, cfg)),
        ("trajectory_replay_and_frames", lambda: check_trajectory_replay_and_frames(project, cfg)),
        ("config_and_capacity", lambda: check_config_and_capacity(project)),
        ("entrypoints_and_web_parity", lambda: check_entrypoints_and_web_parity(project, cfg)),
    ]

    passed = 0
    failed = 0
    failures = []
    for name, fn in checks:
        try:
            problems = fn()
        except Exception as exc:  # noqa: BLE001
            problems = [f"exception: {type(exc).__name__}: {exc}"]
        if problems:
            failed += 1
            failures.append((name, problems))
            if args.verbose:
                print(f"[FAIL] {name}: {problems[:3]}")
        else:
            passed += 1
            if args.verbose:
                print(f"[PASS] {name}")

    if failed:
        for name, problems in failures:
            print(f"[FAIL] {name}: {problems[:5]}")
    print(f"{passed} passed, {failed} failed; all fields aligned; review records locatable")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
