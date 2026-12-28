"""Deterministic builder for the order 16753 playtest-review dataset."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from game.config import load_config
from game.recorder import record_trace, trace_to_text
from game.repro import run_repro
from game.scenes import load_releases, load_scenes

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_DIR = REPO_ROOT / "delivery" / "catalog"
ORDER_ID = "16753"


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def pretty(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    return _sha256_bytes(Path(path).read_bytes())


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def default_out_dir(order_id=ORDER_ID):
    return REPO_ROOT / "delivery" / order_id


def _source_hashes():
    paths = sorted(
        [p for p in (REPO_ROOT / "game").glob("*.py")]
        + [p for p in (REPO_ROOT / "game").glob("*.json")]
        + [REPO_ROOT / "config" / "default.json"]
    )
    return {
        p.relative_to(REPO_ROOT).as_posix(): _sha256_file(p)
        for p in paths
    }


def build_dataset(out_dir=None, cfg=None, order_id=ORDER_ID, players=None):
    """Build the full delivery bundle deterministically.

    When cfg is None the repository default config is used with no environment
    overrides, so rebuilding from a clean checkout is byte-identical.
    """
    out_dir = Path(out_dir) if out_dir else default_out_dir(order_id)
    cfg = load_config(environ={}) if cfg is None else cfg
    scenes = load_scenes()
    releases = load_releases()
    players = list(cfg.get("delivery_players")) if players is None else list(players)

    if out_dir.exists():
        for name in ("traces", "reviews"):
            target = out_dir / name
            if target.exists():
                shutil.rmtree(target)
        for fname in ("manifest.json", "inventory.json"):
            target = out_dir / fname
            if target.exists():
                target.unlink()
    out_dir.mkdir(parents=True, exist_ok=True)

    traces = {}
    trace_summaries = {}
    for version in sorted(releases):
        release = releases[version]
        for scene_id in release["scenes"]:
            for player_id in players:
                trace = record_trace(version, scene_id, player_id, cfg=cfg)
                meta = trace["meta"]
                trace_id = meta["trace_id"]
                traces[trace_id] = trace
                rel = f"traces/{trace_id}.jsonl"
                _write(out_dir / rel, trace_to_text(trace))
                kinds = [e["kind"] for e in trace["events"]]
                trace_summaries[trace_id] = {
                    "trace_id": trace_id,
                    "trace_file": rel,
                    "version": version,
                    "scene_id": scene_id,
                    "player_id": player_id,
                    "final_status": meta["final_status"],
                    "final_score": meta["final_score"],
                    "turns": meta["final_turn"],
                    "ticks": meta["ticks"],
                    "operation_events": kinds.count("operation"),
                    "screen_events": kinds.count("screen"),
                    "result_events": kinds.count("result"),
                }

    review_templates = json.loads((CATALOG_DIR / "reviews.json").read_text(encoding="utf-8"))
    reviews = []
    for template in review_templates:
        trace_id = f"{template['version']}__{template['scene_id']}__{template['player_id']}"
        if trace_id not in traces:
            raise KeyError(f"review {template['review_id']} has no trace {trace_id}")
        summary = trace_summaries[trace_id]
        reviews.append(
            {
                "review_id": template["review_id"],
                "player_id": template["player_id"],
                "version": template["version"],
                "scene_id": template["scene_id"],
                "trace_id": trace_id,
                "trace_file": summary["trace_file"],
                "version_ref": f"game/releases.json#{template['version']}",
                "scene_ref": f"game/scenes.json#{template['scene_id']}",
                "trace_outcome": {
                    "final_status": summary["final_status"],
                    "final_score": summary["final_score"],
                    "turns": summary["turns"],
                    "operation_events": summary["operation_events"],
                },
                "rating": template["rating"],
                "verdict": template["verdict"],
                "tags": template["tags"],
                "comment": template["comment"],
                "findings": template["findings"],
            }
        )
    reviews.sort(key=lambda r: r["review_id"])
    reviews_text = "".join(canonical(r) + "\n" for r in reviews)
    _write(out_dir / "reviews" / "reviews.jsonl", reviews_text)

    review_ids = {r["review_id"] for r in reviews}
    bug_templates = json.loads((CATALOG_DIR / "bug_repros.json").read_text(encoding="utf-8"))
    bug_records = []
    for template in bug_templates:
        for linked in template["linked_review_ids"]:
            if linked not in review_ids:
                raise KeyError(f"bug {template['bug_id']} links unknown review {linked}")
        declared = run_repro(template["repro_func"], cfg=cfg, version=template["version"])
        compare_version = template["compare_version"]
        compare = run_repro(template["repro_func"], cfg=cfg, version=compare_version)
        record = {
            "bug_id": template["bug_id"],
            "title": template["title"],
            "version": template["version"],
            "scene_id": template["scene_id"],
            "status": template["status"],
            "fixed_in": template["fixed_in"],
            "planned_fix": template["planned_fix"],
            "severity": template["severity"],
            "category": template["category"],
            "expected": template["expected"],
            "observed": template["observed"],
            "repro_func": template["repro_func"],
            "repro_command": (
                f"python -m game.cli repro --func {template['repro_func']} "
                f"--version {template['version']}"
            ),
            "verify_command": (
                f"python -m game.cli repro --func {template['repro_func']} "
                f"--version {compare_version}"
            ),
            "linked_review_ids": template["linked_review_ids"],
            "reproduced_on_declared_version": declared["reproduced"],
            "reproduced_on_compare_version": compare["reproduced"],
            "evidence": {
                "declared_version_result": declared,
                "compare_version": compare_version,
                "compare_version_result": compare,
            },
        }
        bug_records.append(record)
        _write(
            out_dir / "reviews" / "bug_repros" / f"{template['bug_id']}.json",
            pretty(record),
        )
    bug_records.sort(key=lambda b: b["bug_id"])

    trace_list = [trace_summaries[k] for k in sorted(trace_summaries)]
    counts = {
        "projects": 1,
        "versions": len({t["version"] for t in trace_list}),
        "scenes": len({t["scene_id"] for t in trace_list}),
        "players": len({t["player_id"] for t in trace_list}),
        "traces": len(trace_list),
        "trace_ticks": sum(t["ticks"] for t in trace_list),
        "screen_events": sum(t["screen_events"] for t in trace_list),
        "operation_events": sum(t["operation_events"] for t in trace_list),
        "result_events": sum(t["result_events"] for t in trace_list),
        "reviews": len(reviews),
        "issues": sum(len(r["findings"]) for r in reviews),
        "bug_repros": len(bug_records),
    }

    valid_combos = sum(len(releases[v]["scenes"]) for v in releases)
    inventory = {
        "order_id": order_id,
        "this_order": counts,
        "expandable_same_template": {
            "release_scene_combos": valid_combos,
            "simulated_player_profiles": sorted(cfg.get("players").keys()),
            "players_used_in_this_order": players,
            "traces_at_order_players": valid_combos * len(players),
            "traces_at_4_players": valid_combos * len(cfg.get("players")),
            "reviews_in_catalog": len(reviews),
            "bug_repros_in_catalog": len(bug_records),
            "note": "同模板可按场景×版本×模拟玩家扩展轨迹；当前订单按 2 名模拟玩家交付，配置内置 4 名模拟玩家配置，最多可生成 40 条轨迹。",
        },
    }
    _write(out_dir / "inventory.json", pretty(inventory))

    files = []
    for path in sorted(p for p in out_dir.rglob("*") if p.is_file() and p.name != "manifest.json"):
        data = path.read_bytes()
        files.append(
            {
                "path": path.relative_to(out_dir).as_posix(),
                "bytes": len(data),
                "sha256": _sha256_bytes(data),
            }
        )

    manifest = {
        "order_id": order_id,
        "dataset": "game_playtest_review",
        "dataset_title": "商业化上线项目·试玩评审",
        "format_version": cfg.get("format_version"),
        "project": {
            "name": "星轨工坊 (Orbit Forge)",
            "current_version": max(releases),
            "design_draft": "docs/design_draft.md",
            "version_history": "docs/version_history.md",
        },
        "versions": sorted(releases),
        "scenes": list(scenes.keys()),
        "players": list(players),
        "counts": counts,
        "traces": trace_list,
        "reviews": [
            {
                "review_id": r["review_id"],
                "version": r["version"],
                "scene_id": r["scene_id"],
                "player_id": r["player_id"],
                "trace_id": r["trace_id"],
                "rating": r["rating"],
                "verdict": r["verdict"],
            }
            for r in reviews
        ],
        "bug_repros": [
            {
                "bug_id": b["bug_id"],
                "version": b["version"],
                "scene_id": b["scene_id"],
                "status": b["status"],
                "reproduced_on_declared_version": b["reproduced_on_declared_version"],
            }
            for b in bug_records
        ],
        "docs": {
            "order_readme": f"docs/orders/{order_id}.md",
            "delivery_format": "docs/delivery_format.md",
            "inventory": "docs/inventory.md",
            "provenance_and_license": "docs/provenance_and_license.md",
            "design_draft": "docs/design_draft.md",
            "version_history": "docs/version_history.md",
        },
        "schemas": {
            "playtrace": "schemas/playtrace.schema.json",
            "review": "schemas/review.schema.json",
            "bug_repro": "schemas/bug_repro.schema.json",
            "manifest": "schemas/manifest.schema.json",
        },
        "config_snapshot": cfg.to_dict(),
        "inventory": "inventory.json",
        "source_hashes": _source_hashes(),
        "code_license": "MIT",
        "content_license": "CC-BY-4.0",
        "synthetic": True,
        "files": files,
    }
    _write(out_dir / "manifest.json", pretty(manifest))
    return manifest


def main():
    manifest = build_dataset()
    print(
        json.dumps(
            {
                "out_dir": f"delivery/{manifest['order_id']}",
                "counts": manifest["counts"],
                "files": len(manifest["files"]),
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
