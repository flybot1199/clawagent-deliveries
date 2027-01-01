"""Acceptance tests for order 16666 (BrickFall mobile runnable game project).

Plain test functions: runnable with `python3 -m pytest tests/ -v` and with the
stdlib fallback `python3 -m tests.run_tests -v`.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT = REPO_ROOT / "brickfall"
SCRIPTS = REPO_ROOT / "scripts"
for _p in (str(PROJECT), str(SCRIPTS), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from engine.config import load_config  # noqa: E402
from engine.sim import RunSession, autopilot_input  # noqa: E402
import ast_scan_config  # noqa: E402
import gen_meta  # noqa: E402
import verify_deliverables as verify  # noqa: E402


def _events() -> list:
    return verify.load_events(PROJECT)


def _cfg() -> dict:
    return json.loads((PROJECT / "config.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# 验收标准 1：移动端·可运行游戏工程材料 + 结构/格式说明
# --------------------------------------------------------------------------
def test_mobile_project_structure_and_format_doc():
    assert verify.check_deliverables_present(PROJECT) == []
    assert verify.check_structure_and_format_docs(PROJECT) == []

    pg = (PROJECT / "project.godot").read_text(encoding="utf-8")
    assert 'run/main_scene="res://Main.tscn"' in pg
    assert "viewport_width=360" in pg and "viewport_height=640" in pg
    assert "4.3" in pg and "Mobile" in pg
    assert "res://main.gd" in (PROJECT / "Main.tscn").read_text(encoding="utf-8")

    # 8 deliverables listed in brickfall/README.md with format definitions
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    for item in [
        "project.godot", "assets/", "CHANGELOG.md", "design-draft.md",
        "trajectory/", "review-log.md", "web-export/", "supply-capacity.md",
    ]:
        assert item in readme, f"README missing deliverable: {item}"
    for field in ["frame", "input", "result_state", "ts_ms", "tc_ms", "version_sha",
                  "scene_name", "problem_type", "repro_steps", "note"]:
        assert field in readme, f"README missing field definition: {field}"

    cfg = _cfg()
    assert cfg["game"]["width"] == 360 and cfg["game"]["height"] == 640
    assert cfg["game"]["fps"] == 60
    assert cfg["trajectory"]["scene_name"] == "Main"


# --------------------------------------------------------------------------
# 验收标准 2a：工程能运行（Python 参考引擎 + Web 内核 headless）
# --------------------------------------------------------------------------
def test_project_runs_headless_python_and_web():
    import simulate as sim_script

    cfg = load_config()
    result = sim_script.simulate(cfg, render=False)
    events = _events()
    assert result["records"] == events, "fresh Python simulation differs from events.jsonl"
    assert result["session"].status == "win"
    assert result["session"].score > 0

    node = shutil.which("node")
    if node is None:
        raise unittest.SkipTest("node not installed; JS headless parity skipped")
    proc = subprocess.run(
        [node, str(PROJECT / "web-export" / "game.js"), "--headless", "--events"],
        capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    js_events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert js_events == events, "JS headless events differ from Python events.jsonl"


# --------------------------------------------------------------------------
# 验收标准 2b：轨迹三要素（画面/操作/结果）按时间对齐
# --------------------------------------------------------------------------
def test_trajectory_three_elements_aligned():
    cfg = _cfg()
    events = _events()
    assert len(events) > 0
    fps = cfg["game"]["fps"]
    max_drift = 0.0
    for idx, ev in enumerate(events):
        assert ev["frame"] == idx
        assert set(["frame", "input", "result_state", "ts_ms"]).issubset(ev.keys())
        assert "dx" in ev["input"]
        rs = ev["result_state"]
        for key in ["ball", "vel", "paddle", "bricks_alive", "bricks_tough", "score", "status"]:
            assert key in rs
        drift = abs(ev["ts_ms"] - ev["frame"] * 1000.0 / fps)
        max_drift = max(max_drift, drift)
    assert max_drift <= 33.0, f"max ts drift {max_drift} ms > 33 ms"
    assert events[0]["ts_ms"] == 0.0
    assert events[-1]["result_state"]["status"] == "win"

    # frame-by-frame replay: error rate = 0
    session = RunSession(cfg["trajectory"]["seed"], cfg)
    dt = 1.0 / fps
    errors = 0
    for ev in events:
        session.ApplyInput(ev["input"]["dx"])
        session.OnFrame(dt)
        if session.result_state() != ev["result_state"]:
            errors += 1
    error_rate = errors / len(events)
    assert errors == 0
    assert error_rate == 0.0
    assert session.ended and session.status == "win"

    # MPC timecode alignment + embedded PNG integrity
    doc = json.loads((PROJECT / cfg["trajectory"]["mpc_file"]).read_text(encoding="utf-8"))
    assert doc["format"] == "MPC/1"
    assert len(doc["frames"]) == len(events)
    max_tc_drift = 0.0
    for ev, mf in zip(events, doc["frames"]):
        assert mf["frame"] == ev["frame"]
        assert mf["input"] == ev["input"]
        assert mf["result_state"] == ev["result_state"]
        max_tc_drift = max(max_tc_drift, abs(mf["tc_ms"] - ev["ts_ms"]))
        png = base64.b64decode(mf["png_base64"].encode("ascii"))
        assert hashlib.sha256(png).hexdigest() == mf["png_sha256"]
        frame_file = PROJECT / cfg["trajectory"]["frames_dir"] / f"frame_{mf['frame']:04d}.png"
        assert frame_file.exists()
    assert max_tc_drift <= 33.0
    assert max_tc_drift == 0.0
    frame_files = list((PROJECT / cfg["trajectory"]["frames_dir"]).glob("frame_*.png"))
    assert len(frame_files) == len(events)


# --------------------------------------------------------------------------
# 验收标准 2c：评审可定位到版本与场景
# --------------------------------------------------------------------------
def test_review_records_locatable_to_version_and_scene():
    cfg = _cfg()
    changelog = verify._parse_changelog(PROJECT)
    scenes = verify._parse_scenes(PROJECT)
    reviews = verify._parse_reviews(PROJECT)

    assert len(changelog) == 8
    expected = {v["version"]: v["version_sha"] for v in gen_meta.all_versions()}
    for row in changelog:
        assert row["sha"] == expected[row["version"]]
        assert re.fullmatch(r"[0-9a-f]{12}", row["sha"])
    changelog_shas = {row["sha"] for row in changelog}
    assert cfg["trajectory"]["version_sha"] in changelog_shas
    assert cfg["review"]["latest_version_sha"] == changelog[-1]["sha"]
    assert changelog[-1]["version"] == cfg["review"]["latest_version"]

    for scene in ["Main", "Pause", "GameOver", "Replay"]:
        assert scene in scenes

    assert len(reviews) == 5
    for r in reviews:
        for field in ["version_sha", "scene_name", "problem_type", "repro_steps", "note"]:
            assert r[field], f"{r['id']} missing {field}"
        assert r["version_sha"] in changelog_shas, f"{r['id']} unknown version_sha"
        assert r["scene_name"] in scenes, f"{r['id']} unknown scene_name"
        assert "frame" in r["repro_steps"].lower(), f"{r['id']} repro_steps lacks frame anchor"


# --------------------------------------------------------------------------
# 验收标准 3：写明可供量
# --------------------------------------------------------------------------
def test_supply_capacity_quantified_for_this_order():
    text = (PROJECT / "supply-capacity.md").read_text(encoding="utf-8")
    m_month = re.search(r"(\d+)\s*套\s*/\s*月", text)
    assert m_month, "monthly capacity (N 套 / 月) missing"
    assert int(m_month.group(1)) == 12
    m_lead = re.search(r"单套交付周期\s*\|\s*\*\*(\d+(?:\.\d+)?)\s*个工作日", text)
    assert m_lead and float(m_lead.group(1)) == 1.1
    assert "本单交付数量" in text and "1 套" in text
    assert "2 轮" in text
    m_quarter = re.search(r"(\d+)\s*套\s*\|", text)
    assert m_quarter and int(m_quarter.group(1)) == 36


# --------------------------------------------------------------------------
# 验收标准 4：来源与授权说明
# --------------------------------------------------------------------------
def test_sources_license_covers_ai_training_eval_rewrite():
    manifest = json.loads((PROJECT / "assets" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"] == {"png": 10, "wav": 3, "svg": 2}
    assert manifest["total"] == 15
    sources = (PROJECT / "SOURCES.md").read_text(encoding="utf-8")
    for token in ["AI 模型训练", "评测", "改写加工", "proprietary", "不含第三方", "不含真实生产数据"]:
        assert token in sources, f"SOURCES missing: {token}"
    for entry in manifest["assets"]:
        rel = entry["path"]
        path = PROJECT / rel
        assert path.exists(), rel
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        assert entry["license"] == "proprietary"
        assert entry["source"] == "procedural-original"
        assert rel in sources, f"SOURCES missing row for {rel}"
    # generator script + seed recorded for traceability
    assert "scripts/gen_assets.py" in sources and str(manifest["asset_seed"]) in sources


# --------------------------------------------------------------------------
# 附加：参数载体 / 无硬编码 / 环境变量覆盖与回滚
# --------------------------------------------------------------------------
def test_config_no_hardcoded_gameplay_values_and_env_override():
    scan = ast_scan_config.scan(PROJECT)
    assert scan["ok"], scan["violations"]
    assert len(scan["files_scanned"]) >= 8

    # web-export/config.js is generated from config.json and matches it
    cfg = _cfg()
    js = (PROJECT / "web-export" / "config.js").read_text(encoding="utf-8")
    m = re.search(r"root\.BRICKFALL_CONFIG = (\{.*?\});\n", js, flags=re.S)
    assert m, "cannot parse generated config.js"
    assert json.loads(m.group(1)) == cfg

    # env overrides take effect on load; unset restores defaults (rollback)
    old = {k: os.environ.get(k) for k in ["BRICKFALL_SEED", "BRICKFALL_MAX_FRAMES", "BRICKFALL_FPS"]}
    try:
        os.environ["BRICKFALL_SEED"] = "7"
        os.environ["BRICKFALL_MAX_FRAMES"] = "120"
        os.environ["BRICKFALL_FPS"] = "30"
        overridden = load_config()
        assert overridden["trajectory"]["seed"] == 7
        assert overridden["game"]["max_frames"] == 120
        assert overridden["game"]["fps"] == 30
        # a session started with seed 7 differs from the default seed 20261001
        s7 = RunSession(7, overridden)
        s_default = RunSession(cfg["trajectory"]["seed"], cfg)
        assert s7.bricks_tough != s_default.bricks_tough
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    restored = load_config()
    assert restored["trajectory"]["seed"] == 20261001
    assert restored["game"]["max_frames"] == 1500
    assert restored["game"]["fps"] == 60


# --------------------------------------------------------------------------
# 附加：交付预检脚本
# --------------------------------------------------------------------------
def test_verify_deliverables_script_passes():
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / "verify_deliverables.py"), "--project", "brickfall/"],
        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout.strip() == "8 passed, 0 failed; all fields aligned; review records locatable"
