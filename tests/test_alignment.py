"""tests/test_alignment.py — 7 acceptance tests for order 16649.

Coverage map:
  1. test_project_structure_and_boot            -> acceptance #1 (+ #2 boot)
  2. test_trajectory_three_elements             -> acceptance #2 (画面·操作·结果)
  3. test_mpc_frame_count_matches_events       -> acceptance #2 (MPC <-> JSONL)
  4. test_timestamp_alignment_within_33ms       -> acceptance #2 (时间码 <= 33ms)
  5. test_review_log_located_to_version_and_scene -> acceptance #2 (评审定位)
  6. test_supply_capacity_fields                -> acceptance #3 (可供量)
  7. test_asset_license_coverage                -> acceptance #4 (来源与授权)

Run from repo root:  pytest -q tests/test_alignment.py
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT / "tower-defense"
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_config  # noqa: E402
import check_supply  # noqa: E402
import mpc_format  # noqa: E402
import verify_sources  # noqa: E402
import versioning  # noqa: E402

REQUIRED_EVENT_FIELDS = ["frame", "ts_ms", "input", "visible_action", "result_state",
                         "scene_name", "version_sha", "seed", "state"]
VALID_RESULT_STATES = {"running", "enemy_reached_core", "wave_cleared",
                       "victory", "defeat", "manual_quit"}


def _node_bin() -> str:
    return os.environ.get("NODE") or shutil.which("node") or "node"


def _run_headless(plan: str, extra: list[str] | None = None, env: dict | None = None):
    """Run web-export/run_headless.js in a temp dir and return (events, summary)."""
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / "events.jsonl"
        summary_path = Path(tmp) / "summary.json"
        cmd = [
            _node_bin(), str(PROJECT / "web-export" / "run_headless.js"),
            "--plan", plan, "--out", str(out_path), "--summary-out", str(summary_path),
        ] + (extra or [])
        full_env = {k: v for k, v in os.environ.items() if not k.startswith("TD_")}
        full_env.update(env or {})
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, env=full_env)
        assert proc.returncode == 0, f"run_headless failed: {proc.stderr}"
        events = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        return events, summary


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _config() -> dict:
    return json.loads((PROJECT / "config" / "game_config.json").read_text(encoding="utf-8"))


def _current_version_sha() -> str:
    return json.loads((PROJECT / "version.json").read_text(encoding="utf-8"))["version_sha"]


def test_project_structure_and_boot():
    """验收 #1：交付结构/格式说明齐全；工程可启动（3 种结束原因 + 配置覆盖/回滚）。"""
    required_files = [
        PROJECT / "project.godot",
        PROJECT / "main.tscn",
        PROJECT / "main.gd",
        PROJECT / "wave_logic.gd",
        PROJECT / "event_recorder.gd",
        PROJECT / "config" / "game_config.json",
        PROJECT / "config" / "input_plan.json",
        PROJECT / "README.md",
        PROJECT / "design-draft.md",
        PROJECT / "CHANGELOG.md",
        PROJECT / "SOURCES.md",
        PROJECT / "review-log.md",
        PROJECT / "supply-capacity.md",
        PROJECT / "version.json",
        PROJECT / "trajectory" / "events.jsonl",
        PROJECT / "trajectory" / "run-001.mpc",
        PROJECT / "trajectory" / "manifest.json",
        PROJECT / "web-export" / "index.html",
        PROJECT / "web-export" / "main.js",
        PROJECT / "web-export" / "engine.js",
        PROJECT / "web-export" / "wave_logic.js",
        PROJECT / "web-export" / "event_recorder.js",
        PROJECT / "web-export" / "run_headless.js",
        PROJECT / "web-export" / "style.css",
        ROOT / "scripts" / "gen_assets.py",
        ROOT / "scripts" / "gen_trajectory.py",
        ROOT / "scripts" / "gen_review.py",
        ROOT / "scripts" / "check_supply.py",
        ROOT / "scripts" / "verify_sources.py",
        ROOT / "scripts" / "check_config.py",
        ROOT / "scripts" / "versioning.py",
        ROOT / "scripts" / "mpc_format.py",
        ROOT / "scripts" / "serve_web.py",
        ROOT / "docs" / "orders" / "16649.md",
        ROOT / "tests" / "test_alignment.py",
        ROOT / "requirements.txt",
    ]
    missing = [str(p.relative_to(ROOT)) for p in required_files if not p.exists()]
    assert not missing, f"missing deliverable files: {missing}"

    # Asset inventory: 8 PNG + 4 WAV + 2 SVG.
    assets = list((PROJECT / "assets").iterdir())
    assert len([p for p in assets if p.suffix == ".png"]) == 8
    assert len([p for p in assets if p.suffix == ".wav"]) == 4
    assert len([p for p in assets if p.suffix == ".svg"]) == 2

    # Root README is an index only and points at docs/orders/16649.md.
    root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/orders/16649.md" in root_readme
    assert len(root_readme) < 2000

    # Order README has the acceptance mapping table header.
    order_doc = (ROOT / "docs" / "orders" / "16649.md").read_text(encoding="utf-8")
    assert "| 验收标准 | 测试文件/函数全名 |" in order_doc
    assert "test_project_structure_and_boot" in order_doc

    # Godot project wiring + required entry points.
    project_godot = (PROJECT / "project.godot").read_text(encoding="utf-8")
    assert 'run/main_scene="res://main.tscn"' in project_godot
    assert "main.gd" in (PROJECT / "main.tscn").read_text(encoding="utf-8")
    main_gd = (PROJECT / "main.gd").read_text(encoding="utf-8")
    for token in ["func RunSession(", "func OnFrame(", "func EndSession(", "func beginWave("]:
        assert token in main_gd, f"main.gd missing {token}"
    assert "func SpawnWave(" in (PROJECT / "wave_logic.gd").read_text(encoding="utf-8")
    assert "func Record(" in (PROJECT / "event_recorder.gd").read_text(encoding="utf-8")
    engine_js = (PROJECT / "web-export" / "engine.js").read_text(encoding="utf-8")
    for token in ["RunSession(", "OnFrame(", "EndSession("]:
        assert token in engine_js
    assert "SpawnWave(" in (PROJECT / "web-export" / "wave_logic.js").read_text(encoding="utf-8")

    # Structure/format README defines every event field, MPC1 and the fixed port.
    structure_readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    for token in ["frame", "ts_ms", "input", "visible_action", "result_state", "MPC1",
                  "version_sha", "scene_name", "8137", "web-export/index.html",
                  "RunSession(seed)", "OnFrame(dt)", "EndSession(reason)", "SpawnWave(n)"]:
        assert token in structure_readme, f"tower-defense/README.md missing {token}"
    import serve_web  # noqa: PLC0415
    assert serve_web.DEFAULT_PORT == 8137

    # Changelog: 10 sealed entries, version.json matches latest.
    ok, v_errors, rows = versioning.verify(PROJECT / "CHANGELOG.md")
    assert ok, v_errors
    assert len(rows) == 10
    assert rows[-1]["version_sha"] == _current_version_sha()

    # No hard-coded gameplay constants (literal scan + config key coverage).
    cfg_ok, cfg_errors, cfg_summary = check_config.check()
    assert cfg_ok, cfg_errors
    assert cfg_summary["unexpected_literals"] == 0

    # Boot: main trajectory is a 707-frame victory on gate-01.
    events, summary = _run_headless("run-001")
    assert summary["scene_name"] == "gate-01"
    assert summary["seed"] == 20260701
    assert summary["end_reason"] == "victory"
    assert summary["frame_count"] == 707
    assert summary["final_base_hp"] == 100
    assert summary["version_sha"] == _current_version_sha()
    assert events[-1]["result_state"] == "victory"

    # Defeat + manual end reasons are reachable.
    cross_events, cross_summary = _run_headless("crossroad-probe")
    assert cross_summary["end_reason"] == "defeat"
    assert cross_events[-1]["result_state"] == "defeat"
    quit_events, quit_summary = _run_headless("run-001", ["--quit-frame", "5"])
    assert quit_summary["end_reason"] == "manual"
    assert quit_summary["frame_count"] == 6
    assert quit_events[-1]["result_state"] == "manual_quit"

    # Config carrier: env override changes behavior; unsetting rolls back to default.
    clamped_events, clamped_summary = _run_headless("run-001", env={"TD_MAX_WAVES": "2"})
    assert clamped_summary["max_waves"] == 2
    assert clamped_summary["end_reason"] == "victory"
    assert clamped_summary["frame_count"] == 61
    assert clamped_summary["frame_count"] < summary["frame_count"]
    rollback_events, rollback_summary = _run_headless("run-001", env={})
    assert rollback_summary["max_waves"] == 10
    assert rollback_summary["frame_count"] == 707
    assert rollback_events == events


def test_trajectory_three_elements():
    """验收 #2：events.jsonl 每帧画面(visible_action)·操作(input)·结果(result_state)齐备且自洽。"""
    events = _load_jsonl(PROJECT / "trajectory" / "events.jsonl")
    assert len(events) == 707, f"expected 707 frames, got {len(events)}"
    scenes = set(_config()["scenes"].keys())
    current_sha = _current_version_sha()
    missing_count = 0
    complete_frames = 0
    for i, event in enumerate(events):
        missing = [f for f in REQUIRED_EVENT_FIELDS if f not in event]
        if missing:
            missing_count += 1
            continue
        assert event["frame"] == i
        assert isinstance(event["frame"], int) and isinstance(event["ts_ms"], int)
        assert isinstance(event["input"], str) and event["input"] != ""
        assert isinstance(event["visible_action"], str) and event["visible_action"].startswith("draw|scene=")
        assert event["result_state"] in VALID_RESULT_STATES
        assert event["scene_name"] in scenes
        assert event["version_sha"] == current_sha
        state = event["state"]
        for key in ["wave", "wave_state", "base_hp", "gold", "score", "enemies", "towers", "fx"]:
            assert key in state, f"frame {i} state missing {key}"
        # visible_action must mirror the state that produced the frame image.
        assert f"scene={event['scene_name']}" in event["visible_action"]
        assert f"|wave={state['wave']}|" in event["visible_action"]
        assert f"|base_hp={state['base_hp']}|" in event["visible_action"]
        assert f"|gold={state['gold']}|" in event["visible_action"]
        assert f"|score={state['score']}|" in event["visible_action"]
        assert f"|towers={len(state['towers'])}|" in event["visible_action"]
        assert f"|enemies={len(state['enemies'])}|" in event["visible_action"]
        complete_frames += 1
    assert missing_count == 0, f"{missing_count} frames missing fields"
    assert missing_count <= 50
    assert complete_frames == 707
    assert events[0]["frame"] == 0 and events[-1]["frame"] == 706
    assert events[-1]["result_state"] == "victory"
    assert "wave_cleared" in {e["result_state"] for e in events}
    # Committed trajectory is reproducible byte-for-byte in content from the engine.
    rerun_events, _ = _run_headless("run-001")
    assert rerun_events == events


def test_mpc_frame_count_matches_events():
    """验收 #2：MPC 帧数 / 每帧 PNG / 校验和与 events.jsonl 一一对应。"""
    events = _load_jsonl(PROJECT / "trajectory" / "events.jsonl")
    mpc_path = PROJECT / "trajectory" / "run-001.mpc"
    header, frames = mpc_format.read_mpc(mpc_path)
    manifest = json.loads((PROJECT / "trajectory" / "manifest.json").read_text(encoding="utf-8"))
    assert header["format"] == "MPC1"
    assert header["frame_count"] == len(events) == len(frames) == 707
    assert header["fps"] == _config()["tick_rate_hz"]
    assert header["scene_name"] == events[0]["scene_name"]
    assert header["version_sha"] == _current_version_sha()
    assert header["seed"] == events[0]["seed"]
    assert manifest["event_count"] == manifest["frame_count"] == manifest["mpc_header_frame_count"] == 707
    assert manifest["mpc_frames_readable"] == 707

    frame_files = sorted((PROJECT / "trajectory" / "frames").glob("frame-*.png"))
    assert len(frame_files) == 707
    for i, (event, entry, png) in enumerate(zip(events, header["frames"], frames)):
        assert entry["frame"] == i == event["frame"]
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert hashlib.sha256(png).hexdigest() == entry["sha256"]
        disk = frame_files[i].read_bytes()
        assert disk == png, f"frame PNG mismatch at {i}"
        assert event["visible_action"]  # each frame has a draw description

    assert manifest["events_sha256"] == hashlib.sha256(
        (PROJECT / "trajectory" / "events.jsonl").read_bytes()).hexdigest()
    assert manifest["mpc_sha256"] == hashlib.sha256(mpc_path.read_bytes()).hexdigest()


def test_timestamp_alignment_within_33ms():
    """验收 #2：MPC 时间码与 events.ts_ms 对齐，最大差 <= 33ms；帧间隔与 30Hz 一致。"""
    events = _load_jsonl(PROJECT / "trajectory" / "events.jsonl")
    header, _ = mpc_format.read_mpc(PROJECT / "trajectory" / "run-001.mpc")
    tick_rate = int(_config()["tick_rate_hz"])
    assert tick_rate == 30
    max_diff = 0
    prev_ts = None
    deltas = set()
    for event, entry in zip(events, header["frames"]):
        expected_ts = (event["frame"] * 1000 + tick_rate // 2) // tick_rate
        assert event["ts_ms"] == expected_ts, f"frame {event['frame']} ts_ms {event['ts_ms']} != {expected_ts}"
        diff = abs(int(entry["ts_ms"]) - int(event["ts_ms"]))
        max_diff = max(max_diff, diff)
        assert diff <= 33, f"frame {event['frame']} mpc/event ts diff {diff}ms > 33ms"
        assert entry["frame"] == event["frame"]
        if prev_ts is not None:
            delta = event["ts_ms"] - prev_ts
            deltas.add(delta)
            assert delta in (33, 34), f"unexpected frame delta {delta}ms at frame {event['frame']}"
        prev_ts = event["ts_ms"]
    assert max_diff == 0, f"expected exact MPC/events alignment, got {max_diff}ms"
    assert max_diff <= 33
    assert header["duration_ms"] == events[-1]["ts_ms"] == 23533
    assert deltas <= {33, 34}
    manifest = json.loads((PROJECT / "trajectory" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["max_ts_diff_ms"] == max_diff == 0


def test_review_log_located_to_version_and_scene():
    """验收 #2：评审每条可定位到 version_sha + scene_name，且定位帧可由命令复现。"""
    ok, v_errors, rows = versioning.verify(PROJECT / "CHANGELOG.md")
    assert ok, v_errors
    valid_shas = {row["version_sha"]: row["version"] for row in rows}
    current_sha = _current_version_sha()
    config = _config()
    valid_scenes = set(config["scenes"].keys())

    text = (PROJECT / "review-log.md").read_text(encoding="utf-8")
    entries = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("| R-"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        assert len(cells) == 6, f"review row should have 6 columns: {line}"
        entries.append(dict(zip(["id", "version_sha", "scene_name", "problem_type", "repro_steps", "note"], cells)))
    assert len(entries) >= 5, f"expected >= 5 review entries, got {len(entries)}"
    assert len({e["id"] for e in entries}) == len(entries)

    streams: dict[str, list[dict]] = {}
    for entry in entries:
        assert entry["version_sha"] in valid_shas, f"{entry['id']} version_sha not in CHANGELOG: {entry['version_sha']}"
        assert entry["scene_name"] in valid_scenes, f"{entry['id']} unknown scene: {entry['scene_name']}"
        assert entry["problem_type"]
        assert "run_headless.js" in entry["repro_steps"]
        plan_match = re.search(r"plan=([a-z0-9-]+)", entry["repro_steps"])
        assert plan_match, f"{entry['id']} repro_steps missing plan="
        plan = plan_match.group(1)
        note_match = re.search(r"frame=(\d+)\s+result_state=(\w+)", entry["note"])
        assert note_match, f"{entry['id']} note missing frame=.. result_state="
        frame = int(note_match.group(1))
        result_state = note_match.group(2)
        if plan not in streams:
            streams[plan], _ = _run_headless(plan)
        events = streams[plan]
        assert frame < len(events), f"{entry['id']} frame {frame} out of range for plan {plan}"
        assert events[frame]["frame"] == frame
        assert events[frame]["result_state"] == result_state, (
            f"{entry['id']}: expected {result_state} at frame {frame}, got {events[frame]['result_state']}"
        )
        assert events[frame]["scene_name"] == entry["scene_name"], (
            f"{entry['id']}: scene mismatch {events[frame]['scene_name']} vs {entry['scene_name']}"
        )
    # Current-version entries exist for multiple scenes, historical entries bind sealed versions.
    current_entries = [e for e in entries if e["version_sha"] == current_sha]
    assert len(current_entries) >= 4
    assert {e["scene_name"] for e in current_entries} >= {"gate-01", "crossroad-02", "core-03"}
    assert any(e["version_sha"] != current_sha for e in entries)


def test_supply_capacity_fields():
    """验收 #3：supply-capacity.md 写明月可供量/单套周期/当前单交付等数字字段。"""
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "check_supply.py")],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.startswith("OK monthly_units=8 lead_time_days=1.1 current_order_units=1 revision_rounds=2")
    data, errors = check_supply.check_supply(PROJECT / "supply-capacity.md")
    assert not errors, errors
    assert data["monthly_units"] == 8
    assert data["lead_time_days"] == 1.1
    assert data["current_order_units"] == 1
    assert data["revision_rounds"] == 2
    assert data["max_parallel_orders"] == 3
    events = _load_jsonl(PROJECT / "trajectory" / "events.jsonl")
    assert int(data["trajectory_frames"]) == len(events) == 707
    supply_text = (PROJECT / "supply-capacity.md").read_text(encoding="utf-8")
    assert "8 套/月" in supply_text and "1.1 天" in supply_text
    order_doc = (ROOT / "docs" / "orders" / "16649.md").read_text(encoding="utf-8")
    assert "8 套/月" in order_doc and "1.1 天" in order_doc


def test_asset_license_coverage():
    """验收 #4：SOURCES.md 逐条含来源/版权/许可证，覆盖 AI 训练·评测·改写，自研标 proprietary。"""
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "verify_sources.py")],
        cwd=str(ROOT), capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.startswith("OK ")
    assert "coverage_ai_train_eval_rewrite=yes" in proc.stdout
    summary, errors = verify_sources.verify_sources(PROJECT / "SOURCES.md")
    assert not errors, errors
    assert summary["assets_on_disk"] == summary["assets_registered"] == 14
    assert summary["proprietary_assets"] == 14
    assert summary["distributed_rows"] >= 20
    assert summary["tools"] >= 3

    rows, parse_errors = verify_sources.parse_table(PROJECT / "SOURCES.md")
    assert not parse_errors, parse_errors
    asset_rows = [r for r in rows if r["type"] in {"png", "wav", "svg"}]
    assert len(asset_rows) == 14
    for row in asset_rows:
        assert row["distributed"] == "yes"
        assert row["license"] == "proprietary"
        assert "自研" in row["source"]
        assert row["copyright"]
        assert row["ai_training"] == row["ai_eval"] == row["rewrite"] == "yes"
        assert (ROOT / row["path"]).exists()
    disk_files = sorted(p.name for p in (PROJECT / "assets").iterdir() if p.is_file())
    registered = sorted(Path(r["path"]).name for r in asset_rows)
    assert disk_files == registered
    sources_text = (PROJECT / "SOURCES.md").read_text(encoding="utf-8")
    assert "AI 模型训练" in sources_text and "评测" in sources_text and "改写加工" in sources_text
    assert "不含真实生产数据" in sources_text
    order_doc = (ROOT / "docs" / "orders" / "16649.md").read_text(encoding="utf-8")
    assert "proprietary" in order_doc and "SOURCES.md" in order_doc
