"""Validation of playtraces, reviews, bug reproductions and the dataset manifest."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from game.config import config_from_dict
from game.recorder import parse_trace_text, record_trace, trace_to_lines
from game.render import canonical_json, frame_hash, sha256_text
from game.repro import run_repro
from game.scenes import get_release, get_scene

REPO_ROOT = Path(__file__).resolve().parent.parent
REQUIRED_EVENT_KINDS = ["operation", "screen", "result"]


def _file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_alignment(meta, events):
    """Check screen/operation/result time alignment and hash chain integrity."""
    errors = []
    cfg = config_from_dict(meta["config"])
    tick_rate = cfg.get("tick_rate_ms")
    if not events:
        return ["trace has no events"]

    by_tick = {}
    prev_hash = "GENESIS"
    prev_seq = None
    prev_ts = None
    for index, event in enumerate(events):
        if event.get("record_type") != "event":
            errors.append(f"event index {index}: record_type must be 'event'")
        if event.get("version") != meta["version"] or event.get("scene_id") != meta["scene_id"]:
            errors.append(f"event {index}: version/scene does not match meta")
        seq = event.get("seq")
        if seq != index:
            errors.append(f"event {index}: seq={seq} expected {index}")
        tick = event.get("tick")
        ts_ms = event.get("ts_ms")
        if tick is None or ts_ms is None:
            errors.append(f"event {index}: missing tick/ts_ms")
            continue
        if ts_ms != tick * tick_rate:
            errors.append(
                f"event {index}: ts_ms={ts_ms} != tick {tick} * tick_rate_ms {tick_rate}"
            )
        if prev_ts is not None and ts_ms < prev_ts:
            errors.append(f"event {index}: ts_ms goes backwards")
        if prev_seq is not None and seq != prev_seq + 1:
            errors.append(f"event {index}: seq not contiguous")
        core = {
            key: value
            for key, value in event.items()
            if key not in {"record_type", "prev_hash", "hash"}
        }
        expected_hash = sha256_text(prev_hash + "|" + canonical_json(core))
        if event.get("prev_hash") != prev_hash:
            errors.append(f"event {index}: prev_hash mismatch")
        if event.get("hash") != expected_hash:
            errors.append(f"event {index}: hash mismatch")
        prev_hash = event.get("hash")
        prev_seq = seq
        prev_ts = ts_ms
        by_tick.setdefault(tick, []).append(event)

    ticks = sorted(by_tick)
    if ticks != list(range(ticks[-1] + 1)):
        errors.append(f"ticks are not contiguous from 0: {ticks}")

    boot = by_tick.get(0, [])
    if [e.get("kind") for e in boot] != ["screen"] or (boot and boot[0].get("ts_ms") != 0):
        errors.append("tick 0 must be exactly one boot screen event at ts_ms=0")

    for tick in ticks:
        if tick == 0:
            continue
        group = by_tick[tick]
        kinds = [e.get("kind") for e in group]
        if kinds != REQUIRED_EVENT_KINDS:
            errors.append(f"tick {tick}: kinds={kinds} expected {REQUIRED_EVENT_KINDS}")
            continue
        timestamps = {e.get("ts_ms") for e in group}
        if len(timestamps) != 1:
            errors.append(f"tick {tick}: operation/screen/result ts_ms differ: {sorted(timestamps)}")

    for event in events:
        payload = event.get("payload", {})
        if event.get("kind") == "screen":
            frame = payload.get("frame")
            if frame is None:
                errors.append(f"seq {event.get('seq')}: screen event missing frame")
            elif payload.get("frame_sha256") != frame_hash(frame):
                errors.append(f"seq {event.get('seq')}: frame_sha256 mismatch")
    return errors


def verify_trace_text(text, check_replay=True):
    meta, events = parse_trace_text(text)
    errors = check_alignment(meta, events)
    if meta.get("event_count") != len(events):
        errors.append(f"meta event_count={meta.get('event_count')} actual={len(events)}")
    release = get_release(meta["version"])
    scene = get_scene(meta["scene_id"])
    if meta["scene_id"] not in release["scenes"]:
        errors.append(f"scene {meta['scene_id']} not in release {meta['version']}")
    if release["features"] != meta.get("release_features"):
        errors.append("meta release_features differs from game/releases.json")

    if check_replay and not errors:
        cfg = config_from_dict(meta["config"])
        regen = record_trace(
            meta["version"],
            meta["scene_id"],
            meta["player_id"],
            actions=meta["action_script"],
            cfg=cfg,
        )
        regen_lines = trace_to_lines(regen)
        actual_lines = [canonical_json(meta)] + [canonical_json(e) for e in events]
        if regen_lines != actual_lines:
            for line_no, (exp, got) in enumerate(zip(regen_lines, actual_lines)):
                if exp != got:
                    errors.append(f"replay mismatch at line {line_no}")
                    break
            else:
                errors.append(
                    f"replay length mismatch: regenerated {len(regen_lines)} vs actual {len(actual_lines)}"
                )

    kinds = [e.get("kind") for e in events]
    return {
        "ok": not errors,
        "trace_id": meta.get("trace_id"),
        "version": meta.get("version"),
        "scene_id": meta.get("scene_id"),
        "scene_title": scene["title"],
        "player_id": meta.get("player_id"),
        "ticks": meta.get("ticks"),
        "events": len(events),
        "screen_events": kinds.count("screen"),
        "operation_events": kinds.count("operation"),
        "result_events": kinds.count("result"),
        "final_status": meta.get("final_status"),
        "final_score": meta.get("final_score"),
        "final_turn": meta.get("final_turn"),
        "errors": errors,
    }


def verify_trace_file(path, check_replay=True):
    text = Path(path).read_text(encoding="utf-8")
    return verify_trace_text(text, check_replay=check_replay)


def _load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def verify_bug_repro(path, check_repro=True):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = []
    required = [
        "bug_id",
        "title",
        "version",
        "scene_id",
        "status",
        "expected",
        "observed",
        "repro_func",
        "repro_command",
        "evidence",
        "linked_review_ids",
    ]
    for key in required:
        if key not in data:
            errors.append(f"missing field: {key}")
    if errors:
        return {"ok": False, "bug_id": data.get("bug_id"), "errors": errors}

    get_release(data["version"])
    get_scene(data["scene_id"])
    if check_repro:
        evidence = data["evidence"]
        declared = run_repro(data["repro_func"], version=data["version"])
        if declared.get("reproduced") != data.get("reproduced_on_declared_version"):
            errors.append("reproduced_on_declared_version does not match rerun")
        if declared.get("reproduced") != evidence.get("declared_version_result", {}).get("reproduced"):
            errors.append("declared version evidence mismatch")
        compare_version = evidence.get("compare_version")
        if compare_version:
            compare = run_repro(data["repro_func"], version=compare_version)
            if compare != evidence.get("compare_version_result"):
                errors.append("compare version evidence mismatch")
            if compare.get("reproduced") != data.get("reproduced_on_compare_version"):
                errors.append("reproduced_on_compare_version does not match rerun")
    return {
        "ok": not errors,
        "bug_id": data["bug_id"],
        "version": data["version"],
        "scene_id": data["scene_id"],
        "status": data["status"],
        "reproduced_on_declared_version": data.get("reproduced_on_declared_version"),
        "reproduced_on_compare_version": data.get("reproduced_on_compare_version"),
        "errors": errors,
    }


def verify_dataset(delivery_dir):
    delivery_dir = Path(delivery_dir)
    manifest_path = delivery_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = []

    listed = {entry["path"]: entry for entry in manifest["files"]}
    actual = set()
    for path in delivery_dir.rglob("*"):
        if path.is_file() and path.name != "manifest.json":
            actual.add(path.relative_to(delivery_dir).as_posix())
    missing = sorted(set(listed) - actual)
    extra = sorted(actual - set(listed))
    if missing:
        errors.append(f"files missing: {missing}")
    if extra:
        errors.append(f"unlisted files: {extra}")
    for rel, entry in sorted(listed.items()):
        path = delivery_dir / rel
        if not path.is_file():
            continue
        if path.stat().st_size != entry["bytes"]:
            errors.append(f"size mismatch: {rel}")
        if _file_sha256(path) != entry["sha256"]:
            errors.append(f"sha256 mismatch: {rel}")

    trace_results = []
    for rel in sorted(listed):
        if rel.startswith("traces/") and rel.endswith(".jsonl"):
            result = verify_trace_file(delivery_dir / rel)
            trace_results.append(result)
            if not result["ok"]:
                errors.append(f"trace invalid: {rel}: {result['errors']}")

    reviews_path = delivery_dir / "reviews" / "reviews.jsonl"
    reviews = _load_jsonl(reviews_path) if reviews_path.is_file() else []
    bug_ids = {p.stem for p in (delivery_dir / "reviews" / "bug_repros").glob("*.json")}
    bug_results = []
    for bug_file in sorted((delivery_dir / "reviews" / "bug_repros").glob("*.json")):
        result = verify_bug_repro(bug_file)
        bug_results.append(result)
        if not result["ok"]:
            errors.append(f"bug repro invalid: {bug_file.name}: {result['errors']}")

    trace_by_id = {r["trace_id"]: r for r in trace_results}
    for review in reviews:
        rid = review.get("review_id")
        for key in [
            "review_id",
            "player_id",
            "version",
            "scene_id",
            "trace_id",
            "trace_file",
            "version_ref",
            "scene_ref",
            "trace_outcome",
            "rating",
            "verdict",
            "findings",
        ]:
            if key not in review:
                errors.append(f"review {rid}: missing field {key}")
        trace = trace_by_id.get(review.get("trace_id"))
        if trace is None:
            errors.append(f"review {rid}: trace {review.get('trace_id')} not found")
            continue
        if trace["version"] != review["version"] or trace["scene_id"] != review["scene_id"]:
            errors.append(f"review {rid}: trace version/scene mismatch")
        if trace["player_id"] != review["player_id"]:
            errors.append(f"review {rid}: trace player mismatch")
        expected_outcome = {
            "final_status": trace["final_status"],
            "final_score": trace["final_score"],
            "turns": trace["final_turn"],
            "operation_events": trace["operation_events"],
        }
        if review["trace_outcome"] != expected_outcome:
            errors.append(f"review {rid}: trace_outcome mismatch")
        if review["version_ref"] != f"game/releases.json#{review['version']}":
            errors.append(f"review {rid}: bad version_ref")
        if review["scene_ref"] != f"game/scenes.json#{review['scene_id']}":
            errors.append(f"review {rid}: bad scene_ref")
        for finding in review["findings"]:
            bug_id = finding.get("bug_repro_id")
            if bug_id and bug_id not in bug_ids:
                errors.append(f"review {rid}: finding references unknown bug {bug_id}")

    bugs = {}
    for bug_file in sorted((delivery_dir / "reviews" / "bug_repros").glob("*.json")):
        data = json.loads(bug_file.read_text(encoding="utf-8"))
        bugs[data["bug_id"]] = data
    for bug_id, data in bugs.items():
        for linked in data.get("linked_review_ids", []):
            if linked not in {r["review_id"] for r in reviews}:
                errors.append(f"bug {bug_id}: linked review {linked} not found")

    kinds = [r for r in trace_results if r["ok"]]
    computed_counts = {
        "projects": 1,
        "versions": len({r["version"] for r in trace_results}),
        "scenes": len({r["scene_id"] for r in trace_results}),
        "players": len({r["player_id"] for r in trace_results}),
        "traces": len(trace_results),
        "trace_ticks": sum(r["ticks"] for r in trace_results),
        "screen_events": sum(r["screen_events"] for r in trace_results),
        "operation_events": sum(r["operation_events"] for r in trace_results),
        "result_events": sum(r["result_events"] for r in trace_results),
        "reviews": len(reviews),
        "issues": sum(len(r["findings"]) for r in reviews),
        "bug_repros": len(bug_results),
    }
    if manifest.get("counts") != computed_counts:
        errors.append(
            f"manifest counts mismatch: manifest={manifest.get('counts')} computed={computed_counts}"
        )
    return {
        "ok": not errors,
        "order_id": manifest.get("order_id"),
        "counts": computed_counts,
        "traces": len(trace_results),
        "reviews": len(reviews),
        "bug_repros": len(bug_results),
        "errors": errors,
    }


def main():
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else str(REPO_ROOT / "delivery" / "16753")
    result = verify_dataset(target)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
