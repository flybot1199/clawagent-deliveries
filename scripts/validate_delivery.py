#!/usr/bin/env python3
"""Delivery validator for order 16669 (Deep Space Guard).

Usage:
  python3 scripts/validate_delivery.py --root ./deepspace-guard --strict

Runs 7 independent checks:
  files, fields, trajectory_alignment, review_binding, sources_license,
  supply_capacity, godot_project

Prints one line per check and a final "<n> passed in <t>s" summary.
Exit code 0 only when all checks pass (strict mode: warnings fail too).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time

REQUIRED_FILES = [
    "project.godot",
    "main.tscn",
    "export_presets.cfg",
    "README.md",
    "SOURCES.md",
    "CHANGELOG.md",
    "design-draft.md",
    "supply-capacity.md",
    "review-log.md",
    "config/game_config.json",
    "config/README.md",
    "scenes/menu.tscn",
    "scenes/boss.tscn",
    "scenes/end.tscn",
    "scripts/game_config.gd",
    "scripts/game_engine.gd",
    "scripts/spawner.gd",
    "scripts/session.gd",
    "scripts/prng.gd",
    "scripts/touch_input.gd",
    "scripts/trajectory_logger.gd",
    "scripts/main.gd",
    "scripts/menu.gd",
    "scripts/boss.gd",
    "scripts/end.gd",
    "web-export/index.html",
    "web-export/game.js",
    "web-export/prng.js",
    "web-export/app.js",
]
JSONL_FIELDS = ["frame", "ts_ms", "input", "visible_action", "result_state", "expected"]
VISIBLE_FIELDS = ["scene", "player", "bullets", "wave", "hp", "score"]
SCENES = ["menu", "main", "boss", "end"]
RESULT_STATES = ["menu", "running", "victory", "defeat"]
REVIEW_COLUMNS = ["review_id", "version_sha", "scene_name", "problem_type", "repro_steps", "note", "trajectory_ref"]


def _read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_md_table(text):
    rows = []
    header = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if header is None:
            header = cells
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if len(cells) != len(header):
            continue
        rows.append(dict(zip(header, cells)))
    return header or [], rows


def _load_config(root):
    return json.loads(_read(os.path.join(root, "config", "game_config.json")))


def check_files(root):
    errors = []
    for rel in REQUIRED_FILES:
        path = os.path.join(root, rel)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            errors.append(f"missing/empty: {rel}")
    assets_dir = os.path.join(root, "assets")
    assets = sorted(os.listdir(assets_dir)) if os.path.isdir(assets_dir) else []
    pngs = [a for a in assets if a.endswith(".png")]
    wavs = [a for a in assets if a.endswith(".wav")]
    svgs = [a for a in assets if a.endswith(".svg")]
    if len(pngs) != 12:
        errors.append(f"expected 12 png assets, got {len(pngs)}")
    if len(wavs) != 4:
        errors.append(f"expected 4 wav assets, got {len(wavs)}")
    if len(svgs) != 2:
        errors.append(f"expected 2 svg assets, got {len(svgs)}")
    for run_id in ("run-001", "run-002", "run-003"):
        for rel in (
            f"trajectory/{run_id}.jsonl",
            f"trajectory/{run_id}.manifest.json",
            f"trajectory/sessions/{run_id}.session.json",
        ):
            if not os.path.isfile(os.path.join(root, rel)):
                errors.append(f"missing trajectory artifact: {rel}")
    readme = _read(os.path.join(root, "README.md"))
    for token in ("目录树", "字段定义", "启动", "回放", "评审定位", "可供量"):
        if token not in readme:
            errors.append(f"README.md missing section token: {token}")
    return {"errors": errors, "assets": {"png": len(pngs), "wav": len(wavs), "svg": len(svgs)}}


def _load_jsonl(path):
    records = []
    errors = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                errors.append(f"{os.path.basename(path)}:{lineno}: invalid JSON ({exc})")
    return records, errors


def check_fields(root):
    errors = []
    stats = {}
    for run_id in ("run-001", "run-002", "run-003"):
        path = os.path.join(root, "trajectory", f"{run_id}.jsonl")
        records, parse_errors = _load_jsonl(path)
        errors.extend(parse_errors)
        stats[run_id] = len(records)
        for idx, rec in enumerate(records):
            tag = f"{run_id}:{idx}"
            for key in JSONL_FIELDS:
                if key not in rec:
                    errors.append(f"{tag}: missing field {key}")
            if rec.get("frame") != idx:
                errors.append(f"{tag}: frame not sequential ({rec.get('frame')})")
            if rec.get("scene_name") not in SCENES:
                errors.append(f"{tag}: bad scene_name {rec.get('scene_name')}")
            if rec.get("result_state") not in RESULT_STATES:
                errors.append(f"{tag}: bad result_state {rec.get('result_state')}")
            inp = rec.get("input", {})
            if inp.get("type") not in ("none", "touch", "tap"):
                errors.append(f"{tag}: bad input.type {inp.get('type')}")
            for key in ("x", "y"):
                if not isinstance(inp.get(key), (int, float)):
                    errors.append(f"{tag}: input.{key} not numeric")
            va = rec.get("visible_action", {})
            for key in VISIBLE_FIELDS:
                if key not in va:
                    errors.append(f"{tag}: visible_action missing {key}")
            player = va.get("player", {})
            if not isinstance(player.get("x"), (int, float)) or not isinstance(player.get("y"), (int, float)):
                errors.append(f"{tag}: player x/y missing")
            if not isinstance(va.get("bullets"), list):
                errors.append(f"{tag}: bullets not list")
            else:
                for b in va["bullets"]:
                    for key in ("id", "x", "y", "kind"):
                        if key not in b:
                            errors.append(f"{tag}: bullet missing {key}")
                            break
            for key in ("wave", "hp", "score"):
                if not isinstance(va.get(key), (int, float)):
                    errors.append(f"{tag}: visible_action.{key} not numeric")
            if errors and len(errors) > 25:
                break
    return {"errors": errors, "frame_counts": stats}


def check_trajectory_alignment(root, cfg):
    errors = []
    stats = {}
    tol = float(cfg["trajectory"]["ts_tolerance_ms"])
    fps = float(cfg["timing"]["fps"])
    frame_ms = 1000.0 / fps
    err_tol = float(cfg.get("expected_error_tolerance", 0.0))
    for run_id in ("run-001", "run-002", "run-003"):
        records, _ = _load_jsonl(os.path.join(root, "trajectory", f"{run_id}.jsonl"))
        manifest = json.loads(_read(os.path.join(root, "trajectory", f"{run_id}.manifest.json")))
        m_frames = manifest.get("frames", [])
        if manifest.get("frame_count") != len(records) or len(m_frames) != len(records):
            errors.append(f"{run_id}: manifest/jsonl frame count mismatch")
            continue
        max_ts_err = 0.0
        max_step_err = 0.0
        prev_ts = None
        mismatch_frames = 0
        scenes_seen = set()
        for i, (rec, mf) in enumerate(zip(records, m_frames)):
            if mf.get("frame") != i or mf.get("ts_ms") != rec["ts_ms"]:
                errors.append(f"{run_id}:{i}: manifest frame/ts mismatch")
            ts_err = abs(rec["ts_ms"] - mf["ts_ms"])
            max_ts_err = max(max_ts_err, ts_err)
            if ts_err > tol:
                errors.append(f"{run_id}:{i}: ts alignment error {ts_err} > {tol}")
            if prev_ts is not None:
                step_err = abs((rec["ts_ms"] - prev_ts) - frame_ms)
                max_step_err = max(max_step_err, step_err)
                if step_err > tol:
                    errors.append(f"{run_id}:{i}: frame interval error {step_err:.2f} > {tol}")
            prev_ts = rec["ts_ms"]
            frame_path = os.path.join(root, "trajectory", mf.get("file", ""))
            if not os.path.isfile(frame_path):
                errors.append(f"{run_id}:{i}: missing frame png {mf.get('file')}")
            else:
                with open(frame_path, "rb") as fh:
                    head = fh.read(24)
                if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
                    errors.append(f"{run_id}:{i}: not a PNG")
                else:
                    w, h = struct.unpack(">II", head[16:24])
                    if (w, h) != (manifest.get("width"), manifest.get("height")):
                        errors.append(f"{run_id}:{i}: PNG size {w}x{h} mismatch")
            if rec["result_state"] != rec["expected"]:
                mismatch_frames += 1
            if rec["visible_action"]["scene"] != rec["scene_name"]:
                errors.append(f"{run_id}:{i}: scene_name != visible_action.scene")
            scenes_seen.add(rec["scene_name"])
            # Three elements (input -> visible_action -> result_state) must coexist per frame.
            if "input" not in rec or "visible_action" not in rec or "result_state" not in rec:
                errors.append(f"{run_id}:{i}: missing trajectory element")
        error_rate = mismatch_frames / len(records) if records else 1.0
        if error_rate > err_tol:
            errors.append(f"{run_id}: error_rate {error_rate:.4f} > {err_tol}")
        if scenes_seen != set(SCENES):
            errors.append(f"{run_id}: scenes covered {sorted(scenes_seen)} != {SCENES}")
        stats[run_id] = {
            "frames": len(records),
            "max_ts_error_ms": round(max_ts_err, 4),
            "max_frame_interval_error_ms": round(max_step_err, 4),
            "error_rate": round(error_rate, 6),
            "scenes": sorted(scenes_seen),
        }
    return {"errors": errors, "stats": stats}


def _changelog_versions(root):
    text = _read(os.path.join(root, "CHANGELOG.md"))
    header, rows = _parse_md_table(text)
    versions = {}
    for row in rows:
        if "version" in row and "sha" in row:
            versions[row["sha"]] = row
    return versions, header, rows


def check_review_binding(root, repo_root=None):
    errors = []
    text = _read(os.path.join(root, "review-log.md"))
    header, rows = _parse_md_table(text)
    for col in REVIEW_COLUMNS:
        if col not in header:
            errors.append(f"review-log.md missing column {col}")
    if len(rows) < 5:
        errors.append(f"review-log.md needs >= 5 entries, got {len(rows)}")
    versions, _, _ = _changelog_versions(root)
    git_available = False
    if repo_root is None:
        repo_root = os.path.dirname(os.path.abspath(root))
    if os.path.isdir(os.path.join(repo_root, ".git")) and shutil.which("git"):
        git_available = True
    for idx, row in enumerate(rows, 1):
        rid = row.get("review_id", f"row{idx}")
        sha = row.get("version_sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            errors.append(f"{rid}: version_sha is not a 40-char sha")
        elif sha not in versions:
            errors.append(f"{rid}: version_sha {sha[:8]} not listed in CHANGELOG.md")
        elif git_available:
            proc = subprocess.run(
                ["git", "-C", repo_root, "cat-file", "-e", f"{sha}^{{commit}}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if proc.returncode != 0:
                errors.append(f"{rid}: version_sha {sha[:8]} not found in git history")
        if row.get("scene_name") not in SCENES:
            errors.append(f"{rid}: invalid scene_name {row.get('scene_name')}")
        for col in ("problem_type", "repro_steps", "note", "trajectory_ref"):
            if not row.get(col):
                errors.append(f"{rid}: empty {col}")
        if not any(ch.isdigit() for ch in row.get("repro_steps", "")):
            errors.append(f"{rid}: repro_steps has no measurable step number")
        ref = row.get("trajectory_ref", "")
        m = re.fullmatch(r"(run-\d{3})#(\d+)", ref)
        if not m:
            errors.append(f"{rid}: trajectory_ref must be run-XXX#frame, got {ref}")
        else:
            run_id, frame = m.group(1), int(m.group(2))
            path = os.path.join(root, "trajectory", f"{run_id}.jsonl")
            if not os.path.isfile(path):
                errors.append(f"{rid}: unknown run {run_id}")
            else:
                records, _ = _load_jsonl(path)
                if frame >= len(records):
                    errors.append(f"{rid}: frame {frame} out of range for {run_id}")
                else:
                    actual_scene = records[frame]["scene_name"]
                    if actual_scene != row.get("scene_name"):
                        errors.append(
                            f"{rid}: scene mismatch at {ref}: log={row.get('scene_name')} trace={actual_scene}"
                        )
    return {"errors": errors, "entries": len(rows), "git_checked": git_available}


def check_sources_license(root):
    errors = []
    text = _read(os.path.join(root, "SOURCES.md"))
    header, rows = _parse_md_table(text)
    for col in ("file", "type", "spec", "source", "copyright", "license", "permitted_uses", "sha256"):
        if col not in header:
            errors.append(f"SOURCES.md missing column {col}")
    listed = {}
    for row in rows:
        rel = row.get("file", "")
        if not rel.startswith("assets/"):
            continue
        listed[rel] = row
    assets_dir = os.path.join(root, "assets")
    actual = sorted("assets/" + name for name in os.listdir(assets_dir) if os.path.isfile(os.path.join(assets_dir, name)))
    if sorted(listed.keys()) != actual:
        missing = sorted(set(actual) - set(listed.keys()))
        extra = sorted(set(listed.keys()) - set(actual))
        errors.append(f"SOURCES asset list mismatch missing={missing} extra={extra}")
    if len(actual) != 18:
        errors.append(f"expected 18 assets, got {len(actual)}")
    for rel, row in listed.items():
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            continue
        if row.get("sha256") != _sha256(path):
            errors.append(f"{rel}: sha256 mismatch")
        if row.get("license") != "proprietary":
            errors.append(f"{rel}: license is {row.get('license')}, expected proprietary")
        uses = row.get("permitted_uses", "").lower()
        for token in ("ai training", "evaluation", "modification"):
            if token not in uses:
                errors.append(f"{rel}: permitted_uses missing {token}")
        if "self-made" not in row.get("source", "").lower():
            errors.append(f"{rel}: source not marked self-made")
    lower = text.lower()
    for phrase in ("ai training", "evaluation", "modification", "no third-party", "no real production data"):
        if phrase not in lower:
            errors.append(f"SOURCES.md missing compliance phrase: {phrase}")
    blob = "\n".join(_read(os.path.join(root, rel)) for rel in actual if rel.endswith((".svg",)))
    if re.search(r"(?:href|src)\s*=\s*[\"']https?://|url\(\s*[\"']?https?://", blob):
        errors.append("asset SVG contains external URL")
    return {"errors": errors, "assets_listed": len(listed), "assets_on_disk": len(actual)}


def check_supply_capacity(root):
    errors = []
    text = _read(os.path.join(root, "supply-capacity.md"))
    header, rows = _parse_md_table(text)
    kv = {row.get("item"): row.get("value") for row in rows if "item" in row and "value" in row}
    expected = {
        "monthly_capacity_sets": "6",
        "delivery_cycle_days": "2",
        "current_order_delivery_sets": "1",
        "covered_acceptance_criteria": "4",
    }
    for key, want in expected.items():
        got = kv.get(key)
        if got is None:
            errors.append(f"supply-capacity.md missing key {key}")
        elif str(got).strip() != want:
            errors.append(f"supply-capacity.md {key}={got}, expected {want}")
    for phrase in ("月供", "2 天", "1 套", "4 类"):
        if phrase not in text:
            errors.append(f"supply-capacity.md missing phrase: {phrase}")
    return {"errors": errors, "values": kv}


def check_godot_project(root):
    errors = []
    mode = "static"
    project = _read(os.path.join(root, "project.godot"))
    m = re.search(r'run/main_scene="res://([^"]+)"', project)
    if not m:
        errors.append("project.godot missing run/main_scene")
    elif not os.path.isfile(os.path.join(root, m.group(1))):
        errors.append(f"main scene {m.group(1)} not found")
    mw = re.search(r"window/size/viewport_width=(\d+)", project)
    mh = re.search(r"window/size/viewport_height=(\d+)", project)
    if not mw or not mh or int(mw.group(1)) >= int(mh.group(1)):
        errors.append("project.godot viewport is not portrait")
    if "window/handheld/orientation=1" not in project:
        errors.append("project.godot handheld orientation is not portrait")
    presets = _read(os.path.join(root, "export_presets.cfg"))
    for token in ('platform="Android"', 'platform="iOS"', "orientation/portrait=true"):
        if token not in presets:
            errors.append(f"export_presets.cfg missing {token}")
    # Scene ext_resource paths and script preloads must resolve.
    for rel in ["main.tscn", "scenes/menu.tscn", "scenes/boss.tscn", "scenes/end.tscn"]:
        text = _read(os.path.join(root, rel))
        for path in re.findall(r'path="res://([^"]+)"', text):
            if not os.path.isfile(os.path.join(root, path)):
                errors.append(f"{rel}: missing res://{path}")
    for rel in ["scripts/main.gd", "scripts/game_engine.gd", "scripts/game_config.gd"]:
        text = _read(os.path.join(root, rel))
        for path in re.findall(r'preload\("res://([^"]+)"\)', text):
            if not os.path.isfile(os.path.join(root, path)):
                errors.append(f"{rel}: missing preload res://{path}")
    engine_text = _read(os.path.join(root, "scripts", "game_engine.gd"))
    for symbol in ("func OnTouch", "func SpawnWave", "func OnFrame", "func EndSession"):
        if symbol not in engine_text:
            errors.append(f"game_engine.gd missing {symbol}")
    index_html = _read(os.path.join(root, "web-export", "index.html"))
    for token in ("game.js", "prng.js", "app.js", "viewport"):
        if token not in index_html:
            errors.append(f"index.html missing {token}")
    godot = shutil.which("godot") or shutil.which("godot4")
    if godot:
        mode = "godot_headless"
        proc = subprocess.run(
            [godot, "--headless", "--path", root, "--quit-after", "3"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            errors.append(f"godot --headless failed rc={proc.returncode}: {proc.stdout[-400:]}")
    return {"errors": errors, "mode": mode}


def run_validation(root, strict=False):
    started = time.time()
    cfg = _load_config(root)
    root = os.path.abspath(root)
    checks = [
        ("files", lambda: check_files(root)),
        ("fields", lambda: check_fields(root)),
        ("trajectory_alignment", lambda: check_trajectory_alignment(root, cfg)),
        ("review_binding", lambda: check_review_binding(root)),
        ("sources_license", lambda: check_sources_license(root)),
        ("supply_capacity", lambda: check_supply_capacity(root)),
        ("godot_project", lambda: check_godot_project(root)),
    ]
    results = []
    for name, fn in checks:
        info = fn()
        errors = info.get("errors", [])
        results.append({"name": name, "ok": not errors, "errors": errors, "info": info})
    passed = sum(1 for r in results if r["ok"])
    elapsed = time.time() - started
    return {"root": root, "checks": results, "passed": passed, "total": len(results), "elapsed": elapsed, "strict": strict}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="./deepspace-guard")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    res = run_validation(args.root, strict=args.strict)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for check in res["checks"]:
            if check["ok"]:
                extra = ""
                if check["name"] == "godot_project":
                    extra = f" ({check['info'].get('mode')})"
                elif check["name"] == "trajectory_alignment":
                    stats = check["info"].get("stats", {})
                    extra = " " + json.dumps(
                        {k: {"frames": v["frames"], "max_ts_err_ms": v["max_ts_error_ms"], "error_rate": v["error_rate"]} for k, v in stats.items()},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                elif check["name"] == "sources_license":
                    extra = f" (assets={check['info'].get('assets_listed')})"
                elif check["name"] == "review_binding":
                    extra = f" (entries={check['info'].get('entries')}, git={check['info'].get('git_checked')})"
                elif check["name"] == "supply_capacity":
                    extra = " " + json.dumps(check["info"].get("values", {}), ensure_ascii=False, separators=(",", ":"))
                elif check["name"] == "fields":
                    extra = " " + json.dumps(check["info"].get("frame_counts", {}), ensure_ascii=False, separators=(",", ":"))
                elif check["name"] == "files":
                    extra = " " + json.dumps(check["info"].get("assets", {}), ensure_ascii=False, separators=(",", ":"))
                print(f"{check['name']}: passed{extra}")
            else:
                print(f"{check['name']}: FAILED")
                for err in check["errors"][:10]:
                    print(f"  - {err}")
        print(f"{res['passed']} passed in {res['elapsed']:.2f}s")
    sys.exit(0 if res["passed"] == res["total"] else 1)


if __name__ == "__main__":
    main()
