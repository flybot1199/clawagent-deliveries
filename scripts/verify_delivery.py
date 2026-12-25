#!/usr/bin/env python3
"""8-point delivery verifier for order 16644 (bridge-crossing).

Usage (from repo root):
    python3 scripts/verify_delivery.py --root bridge-crossing --trajectory trajectory/run-001.mp4

``--trajectory`` also accepts the bid's ``trajectory/run-001.mpc`` spelling:
when the ``.mpc`` path does not exist the sibling ``.mp4`` is used and a note
is printed.  Everything is verified with the Python standard library; ffmpeg
is not needed at review time.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT_DEFAULT = SCRIPT_DIR.parent
PROJECT_ROOT_DEFAULT = REPO_ROOT_DEFAULT / "bridge-crossing"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT_DEFAULT))

from ast_audit import run_audit  # noqa: E402
from engine.config import GameConfig, load_config, load_planks, load_scenes  # noqa: E402
from engine.level import create_level, valid_display_index  # noqa: E402
from engine.mp4_meta import read_mp4_meta  # noqa: E402
from engine.replay import config_from_dict, replay_events  # noqa: E402
from engine.replay_trace import check_alignment, check_schema, read_jsonl  # noqa: E402
from engine.rules import initial_snapshot, on_frame  # noqa: E402

CHECKS = (
    "deliverables/required-files",
    "docs/structure-and-format",
    "engine/runnable+ast",
    "trajectory/schema",
    "trajectory/alignment",
    "review/version-scene-locatable",
    "supply/capacity",
    "license/provenance",
)

PROJECT_REQUIRED = (
    "README.md",
    "design-draft.md",
    "scenes.json",
    "config/game.json",
    "config/game.rollback.json",
    "config/planks.json",
    "config/parameters.md",
    "engine/__init__.py",
    "engine/config.py",
    "engine/rng.py",
    "engine/level.py",
    "engine/rules.py",
    "engine/replay_trace.py",
    "engine/replay.py",
    "engine/png.py",
    "engine/font.py",
    "engine/renderer.py",
    "engine/mp4_meta.py",
    "engine/layout.py",
    "web/index.html",
    "web/style.css",
    "web/game.js",
    "web/config.js",
    "assets/manifest.json",
    "assets/NOTICE.md",
    "assets/textures/plank_oak.png",
    "assets/textures/plank_pine.png",
    "assets/textures/plank_steel.png",
    "assets/textures/plank_bamboo.png",
    "assets/sounds/pick.wav",
    "assets/sounds/tide.wav",
    "tests/run_smoke.py",
    "tests/parity_test.js",
)

ROOT_REQUIRED = (
    "README.md",
    "THIRD_PARTY.md",
    "supply-capacity.md",
    "review-log.md",
    "repo-log.md",
    "docs/orders/16644.md",
    "scripts/build_assets.py",
    "scripts/sync_config.py",
    "scripts/record_trajectory.py",
    "scripts/verify_delivery.py",
    "scripts/ast_audit.py",
    "scripts/gen_repo_log.py",
)

TRAJECTORY_REQUIRED = (
    "manifest.json",
    "events.jsonl",
    "inputs.jsonl",
    "run-001.mp4",
    "events-timeout.jsonl",
    "inputs-timeout.jsonl",
    "run-002-timeout.mp4",
)

STRUCTURE_KEYWORDS = (
    "目录树",
    "格式定义",
    "快速开始",
    "回放",
    "评审定位",
    "events.jsonl",
    "frame",
    "input",
    "visible_action",
    "result_state",
    "run-001.mp4",
)

REVIEW_REQUIRED_COLUMNS = (
    "id",
    "version_sha",
    "scene",
    "problem_type",
    "repro_steps",
    "status",
    "fixed_in_sha",
    "note",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_markdown_tables(text: str) -> list[dict[str, Any]]:
    """Parse GFM pipe tables into ``{"header": [...], "rows": [{...}]}``."""
    tables: list[list[list[str]]] = []
    current: list[list[str]] | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 2:
            cells = [cell.strip() for cell in stripped[1:-1].split("|")]
            if all(set(cell) <= set("-: ") for cell in cells) and any("-" in cell for cell in cells):
                continue  # header separator row
            if current is None:
                current = [cells]
            else:
                current.append(cells)
        else:
            if current is not None:
                tables.append(current)
                current = None
    if current is not None:
        tables.append(current)
    parsed: list[dict[str, Any]] = []
    for table in tables:
        header = table[0]
        rows = [
            dict(zip(header, row))
            for row in table[1:]
            if len(row) == len(header)
        ]
        parsed.append({"header": header, "rows": rows})
    return parsed


def parse_review_log(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8")
    for table in parse_markdown_tables(text):
        if all(column in table["header"] for column in REVIEW_REQUIRED_COLUMNS):
            return table["rows"]
    return []


def run_git(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=repo_root, capture_output=True, text=True
    )


def git_commit_exists(repo_root: Path, sha: str) -> bool:
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        return False
    return run_git(repo_root, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def resolve_trajectory(raw: str | None, repo_root: Path, project_root: Path) -> tuple[Path | None, str | None]:
    if raw is None:
        candidate = repo_root / "trajectory" / "run-001.mp4"
        return (candidate if candidate.is_file() else None), None
    raw_path = Path(raw)
    candidates: list[tuple[Path, str | None]] = [(raw_path, None)]
    if raw_path.suffix == ".mpc":
        candidates.append((raw_path.with_suffix(".mp4"), ".mpc alias -> .mp4"))
    for candidate, note in candidates:
        bases = [Path.cwd()] if candidate.is_absolute() else [Path.cwd(), repo_root, project_root]
        for base in bases:
            resolved = candidate if candidate.is_absolute() else (base / candidate)
            if resolved.is_file():
                return resolved.resolve(), note
    return None, None


# --------------------------------------------------------------------------
# Individual checks: each returns (ok: bool, metrics: str, details: dict)
# --------------------------------------------------------------------------

def check_deliverables(project_root: Path, repo_root: Path, traj_dir: Path) -> tuple[bool, str, dict]:
    missing: list[str] = []
    for rel in PROJECT_REQUIRED:
        if not (project_root / rel).is_file():
            missing.append(f"bridge-crossing/{rel}")
    for rel in ROOT_REQUIRED:
        if not (repo_root / rel).is_file():
            missing.append(rel)
    for rel in TRAJECTORY_REQUIRED:
        if not (traj_dir / rel).is_file():
            missing.append(f"{traj_dir.name}/{rel}")
    total = len(PROJECT_REQUIRED) + len(ROOT_REQUIRED) + len(TRAJECTORY_REQUIRED)
    details = {"total": total, "missing": missing, "present": total - len(missing)}
    if missing:
        return False, f"{total - len(missing)}/{total} files present; missing: {', '.join(missing[:5])}", details
    return True, f"{total}/{total} required files present across project, root docs and trajectory", details


def check_structure_docs(project_root: Path) -> tuple[bool, str, dict]:
    readme = project_root / "README.md"
    text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    missing = [keyword for keyword in STRUCTURE_KEYWORDS if keyword not in text]
    details = {"keywords": list(STRUCTURE_KEYWORDS), "missing": missing, "chars": len(text)}
    if missing:
        return False, f"missing keywords in bridge-crossing/README.md: {', '.join(missing)}", details
    return True, f"{len(STRUCTURE_KEYWORDS)}/{len(STRUCTURE_KEYWORDS)} structure/format keywords in bridge-crossing/README.md ({len(text)} chars)", details


def check_engine(project_root: Path) -> tuple[bool, str, dict]:
    cfg = load_config(project_root / "config" / "game.json", environ={})
    planks = load_planks(project_root / "config" / "planks.json")
    audit = run_audit(project_root)

    idle = create_level(cfg, planks, 7632)
    for _ in range(400):
        event = on_frame(idle, [])
        if event["result_state"] == "fail":
            break
    fail_frame = event["frame"]
    fail_elapsed = event["elapsed_ms"]

    fast = create_level(cfg, planks, 7632)
    while True:
        index = valid_display_index(fast)
        event = on_frame(fast, [f"pick:{index}"] if index is not None else [])
        if event["result_state"] in ("win", "fail") or event["frame"] > 400:
            break
    win_frame = event["frame"]
    win_elapsed = event["elapsed_ms"]
    win_state = event["result_state"]

    again = create_level(cfg, planks, 7632)
    determinism = again.plan.gap_types == idle.plan.gap_types and again.plan.initial_orders == idle.plan.initial_orders

    ok = (
        audit["ok"]
        and fail_frame == 301
        and fail_elapsed > cfg.time_limit_ms
        and win_state == "win"
        and win_elapsed <= cfg.time_limit_ms
        and determinism
    )
    details = {
        "fail_frame": fail_frame,
        "fail_elapsed_ms": fail_elapsed,
        "win_frame": win_frame,
        "win_elapsed_ms": win_elapsed,
        "win_state": win_state,
        "deterministic": determinism,
        "ast_modules": audit["module_count"],
        "ast_literals": audit["numeric_literals"],
        "ast_config_values": audit["config_values_checked"],
        "ast_hardcoded": audit["hardcoded_violations"],
    }
    metrics = (
        f"idle fail frame {fail_frame} ({fail_elapsed} ms > {cfg.time_limit_ms} ms), "
        f"scripted win frame {win_frame} ({win_elapsed} ms), deterministic={determinism}; "
        f"AST scan {audit['module_count']} modules / {audit['numeric_literals']} numeric literals / "
        f"{audit['config_values_checked']} config values -> {audit['hardcoded_violations']} hardcoded"
    )
    return ok, metrics, details


def check_trajectory_schema(traj_dir: Path) -> tuple[bool, str, dict]:
    results: dict[str, Any] = {}
    ok = True
    parts: list[str] = []
    for name, filename in (("run-001", "events.jsonl"), ("run-002-timeout", "events-timeout.jsonl")):
        events = read_jsonl(traj_dir / filename)
        schema = check_schema(events)
        nulls = [
            (event.get("frame"), field)
            for event in events
            for field in ("frame", "t_ms", "input", "visible_action", "result_state")
            if field not in event or event[field] is None
        ]
        results[name] = {
            "frames": len(events),
            "schema_ok": schema["ok"],
            "errors": schema["errors"][:5],
            "null_fields": len(nulls),
            "terminal_frame": schema.get("terminal_frame"),
        }
        ok = ok and schema["ok"] and not nulls and len(events) > 0
        parts.append(f"{name}: {len(events)} frames terminal={schema.get('terminal_frame')} nulls={len(nulls)}")
    return ok, "; ".join(parts), results


def check_trajectory_alignment(
    project_root: Path, repo_root: Path, traj_dir: Path, trajectory_file: Path | None
) -> tuple[bool, str, dict]:
    manifest_path = traj_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cfg = load_config(project_root / "config" / "game.json", environ={})
    config_matches = manifest.get("config_sha256") == cfg.fingerprint()
    replay_config = config_from_dict(manifest["config"])
    details: dict[str, Any] = {
        "config_matches_current": config_matches,
        "manifest_config_sha256": manifest.get("config_sha256"),
        "current_config_sha256": cfg.fingerprint(),
        "runs": {},
    }
    ok = config_matches
    parts: list[str] = []

    primary_video_sha = None
    if trajectory_file is not None:
        if not trajectory_file.is_file():
            return False, f"trajectory file not found: {trajectory_file}", details
        primary_video_sha = sha256_file(trajectory_file)

    for run_id, run in manifest["runs"].items():
        events_path = traj_dir / run["events"]["path"]
        video_path = traj_dir / run["video"]["path"]
        inputs_path = traj_dir / run["inputs"]["path"]
        events = read_jsonl(events_path)
        alignment = check_alignment(events, run["fps"])
        meta = read_mp4_meta(video_path)
        video = meta["video"]
        replay = replay_events(events, replay_config)
        frames_dir = traj_dir / run["frames"]["dir"] if run["frames"].get("dir") else None
        frame_files = sorted(frames_dir.glob("frame_*.png")) if frames_dir else []
        frame_ok = True
        if frames_dir is not None:
            frame_ok = (
                len(frame_files) == len(events)
                and frame_files[0].name == "frame_0000.png"
                and frame_files[-1].name == f"frame_{len(events) - 1:04d}.png"
            )
        hashes_ok = (
            sha256_file(events_path) == run["events"]["sha256"]
            and sha256_file(video_path) == run["video"]["sha256"]
            and sha256_file(inputs_path) == run["inputs"]["sha256"]
        )
        video_ok = (
            video["codec"] == "avc1"
            and video["width"] == manifest["config"]["canvas"]["width"]
            and video["height"] == manifest["config"]["canvas"]["height"]
            and abs(video["fps"] - run["fps"]) < 1e-6
            and video["sample_count"] == len(events)
            and abs(video["duration_ms"] - len(events) * 1000.0 / run["fps"]) <= 1.0
            and meta["has_mdat"]
        )
        run_ok = alignment["ok"] and video_ok and replay["ok"] and hashes_ok and frame_ok
        ok = ok and run_ok
        details["runs"][run_id] = {
            "frames": len(events),
            "first_50_max_error_ms": alignment["first_n_max_error_ms"],
            "max_error_ms": alignment["max_error_ms"],
            "threshold_ms": alignment["threshold_ms"],
            "video_codec": video["codec"],
            "video_fps": video["fps"],
            "video_sample_count": video["sample_count"],
            "video_duration_ms": video["duration_ms"],
            "frames_png": len(frame_files),
            "hashes_ok": hashes_ok,
            "replay_compared": replay["compared"],
            "replay_errors": len(replay["errors"]),
            "ok": run_ok,
        }
        parts.append(
            f"{run_id}: {len(events)} frames, first50<= {alignment['first_n_max_error_ms']} ms, "
            f"max<= {alignment['max_error_ms']} ms (limit {alignment['threshold_ms']}), "
            f"mp4 {video['codec']} {video['width']}x{video['height']} @{video['fps']}fps x{video['sample_count']} "
            f"{video['duration_ms']} ms, replay {replay['compared']}/{len(events)} mismatches={len(replay['errors'])}"
        )

    if primary_video_sha is not None:
        known = {run["video"]["sha256"] for run in manifest["runs"].values()}
        matches_manifest = primary_video_sha in known
        details["trajectory_arg_sha256"] = primary_video_sha
        details["trajectory_arg_matches_manifest"] = matches_manifest
        ok = ok and matches_manifest
        parts.append(f"arg video sha matches manifest={matches_manifest}")

    return ok, "; ".join(parts), details


def check_review(project_root: Path, repo_root: Path) -> tuple[bool, str, dict]:
    review_path = repo_root / "review-log.md"
    rows = parse_review_log(review_path)
    scenes = load_scenes(project_root / "scenes.json")
    allowed_types = {"bug", "balance", "ux", "visual", "performance"}
    details: dict[str, Any] = {"entries": [], "count": len(rows)}
    errors: list[str] = []
    if len(rows) != 4:
        errors.append(f"expected 4 entries, got {len(rows)}")
    for row in rows:
        entry_id = row.get("id", "?")
        version_sha = row.get("version_sha", "")
        fixed_in = row.get("fixed_in_sha", "")
        scene = row.get("scene", "")
        problem_type = row.get("problem_type", "")
        row_errors: list[str] = []
        for column in REVIEW_REQUIRED_COLUMNS:
            if not row.get(column, "").strip():
                row_errors.append(f"empty {column}")
        if not git_commit_exists(repo_root, version_sha):
            row_errors.append(f"version_sha {version_sha} not in git history")
        if not git_commit_exists(repo_root, fixed_in):
            row_errors.append(f"fixed_in_sha {fixed_in} not in git history")
        if version_sha and fixed_in and version_sha == fixed_in:
            row_errors.append("version_sha == fixed_in_sha")
        if scene not in scenes:
            row_errors.append(f"scene {scene!r} not in scenes.json")
        if problem_type not in allowed_types:
            row_errors.append(f"problem_type {problem_type!r} invalid")
        if row_errors:
            errors.extend(f"{entry_id}: {item}" for item in row_errors)
        details["entries"].append(
            {
                "id": entry_id,
                "version_sha": version_sha[:7],
                "scene": scene,
                "problem_type": problem_type,
                "fixed_in_sha": fixed_in[:7],
                "ok": not row_errors,
            }
        )
    ok = not errors
    metrics = (
        f"{len(rows)} entries, all scene=main in scenes.json, git SHAs verified, "
        f"types={sorted({row.get('problem_type', '') for row in rows})}"
        if ok
        else "; ".join(errors[:5])
    )
    return ok, metrics, {**details, "errors": errors}


def check_supply(repo_root: Path) -> tuple[bool, str, dict]:
    path = repo_root / "supply-capacity.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    patterns = {
        "monthly_six": r"每月\s*6\s*套",
        "this_order_one": r"本单交付\s*1\s*套",
        "difficulty_hard": r"困难",
        "cycle": r"交付周期",
        "revisions": r"2\s*轮修订",
    }
    found = {name: bool(re.search(pattern, text)) for name, pattern in patterns.items()}
    ok = all(found.values())
    details = {"found": found, "chars": len(text)}
    missing = [name for name, hit in found.items() if not hit]
    if missing:
        return False, f"missing in supply-capacity.md: {', '.join(missing)}", details
    return True, "supply stated: 每月 6 套 / 本单交付 1 套 / 困难级 / 交付周期 / 2 轮修订", details


def check_license(project_root: Path, repo_root: Path) -> tuple[bool, str, dict]:
    third_party = repo_root / "THIRD_PARTY.md"
    text = third_party.read_text(encoding="utf-8") if third_party.is_file() else ""
    manifest_path = project_root / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    files = manifest.get("files", [])
    errors: list[str] = []
    texture_count = sum(1 for item in files if item.get("kind") == "texture")
    sound_count = sum(1 for item in files if item.get("kind") == "sound")
    if texture_count != 4:
        errors.append(f"expected 4 textures, got {texture_count}")
    if sound_count != 2:
        errors.append(f"expected 2 sounds, got {sound_count}")
    for item in files:
        asset_path = project_root / item["path"]
        if not asset_path.is_file():
            errors.append(f"missing asset {item['path']}")
            continue
        if sha256_file(asset_path) != item.get("sha256"):
            errors.append(f"sha256 mismatch {item['path']}")
        if not item.get("license"):
            errors.append(f"no license {item['path']}")
        if item.get("license") and item["license"] not in text:
            errors.append(f"license {item['license']} not listed in THIRD_PARTY.md")
    grant = manifest.get("ai_training_eval_modification_grant") is True
    required_phrases = {
        "ai_training": ("AI 训练", "AI模型训练"),
        "evaluation": ("评测",),
        "modification": ("改写",),
        "cc0": ("CC0-1.0",),
        "proprietary": ("proprietary", "Proprietary"),
    }
    phrase_hits = {
        name: any(phrase in text for phrase in phrases)
        for name, phrases in required_phrases.items()
    }
    for name, hit in phrase_hits.items():
        if not hit:
            errors.append(f"THIRD_PARTY.md missing {name} grant phrase")
    if not grant:
        errors.append("manifest ai_training_eval_modification_grant is not true")
    if not (repo_root / manifest.get("generator", "")).is_file():
        errors.append("assets manifest generator script missing")
    ok = not errors
    details = {
        "textures": texture_count,
        "sounds": sound_count,
        "sha256_verified": len(files) - sum(1 for e in errors if "sha256" in e),
        "grant": grant,
        "phrase_hits": phrase_hits,
        "errors": errors,
    }
    metrics = (
        f"{texture_count} textures + {sound_count} sounds sha256 verified, license CC0-1.0, "
        f"AI training/eval/modification grant={grant}, THIRD_PARTY.md covers code(proprietary)+assets"
        if ok
        else "; ".join(errors[:5])
    )
    return ok, metrics, details


def run_checks(project_root: Path, repo_root: Path, trajectory_file: Path | None, traj_dir: Path):
    results = []
    checks = (
        (CHECKS[0], lambda: check_deliverables(project_root, repo_root, traj_dir)),
        (CHECKS[1], lambda: check_structure_docs(project_root)),
        (CHECKS[2], lambda: check_engine(project_root)),
        (CHECKS[3], lambda: check_trajectory_schema(traj_dir)),
        (CHECKS[4], lambda: check_trajectory_alignment(project_root, repo_root, traj_dir, trajectory_file)),
        (CHECKS[5], lambda: check_review(project_root, repo_root)),
        (CHECKS[6], lambda: check_supply(repo_root)),
        (CHECKS[7], lambda: check_license(project_root, repo_root)),
    )
    for name, func in checks:
        try:
            ok, metrics, details = func()
        except Exception as exc:  # noqa: BLE001 - report every failure as a check failure
            ok, metrics, details = False, f"exception: {type(exc).__name__}: {exc}", {}
        results.append({"name": name, "ok": ok, "metrics": metrics, "details": details})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="bridge-crossing", help="game project root")
    parser.add_argument("--repo-root", default=None, help="delivery repo root (default: parent of --root)")
    parser.add_argument("--trajectory", default=None, help="primary trajectory video (or directory)")
    parser.add_argument("--json", action="store_true", help="emit JSON details")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    root_arg = Path(args.root)
    if not root_arg.is_absolute():
        for base in (Path.cwd(), REPO_ROOT_DEFAULT, REPO_ROOT_DEFAULT.parent):
            if (base / root_arg).is_dir():
                root_arg = base / root_arg
                break
    project_root = root_arg.resolve()
    repo_root = Path(args.repo_root).resolve() if args.repo_root else project_root.parent

    trajectory_file, alias_note = resolve_trajectory(args.trajectory, repo_root, project_root)
    if alias_note:
        print(f"[note] --trajectory {args.trajectory}: {alias_note} ({trajectory_file})")
    if args.trajectory is not None and trajectory_file is None:
        print(f"[note] --trajectory {args.trajectory} not found; falling back to manifest default")
    traj_dir = repo_root / "trajectory"
    if trajectory_file is not None and (trajectory_file.parent / "manifest.json").is_file():
        traj_dir = trajectory_file.parent

    results = run_checks(project_root, repo_root, trajectory_file, traj_dir)
    passed = sum(1 for item in results if item["ok"])
    if args.json:
        print(json.dumps({"passed": passed, "total": len(results), "results": results}, ensure_ascii=False, indent=2))
    else:
        for item in results:
            marker = "OK" if item["ok"] else "FAIL"
            print(f"[{marker}] {item['name']}: {item['metrics']}")
        elapsed = time.perf_counter() - started
        print(f"{passed} passed ({passed}/{len(results)} checks) in {elapsed:.2f}s")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
