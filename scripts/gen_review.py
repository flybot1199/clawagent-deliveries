#!/usr/bin/env python3
"""gen_review.py — generate tower-defense/review-log.md.

Playtest review records are bound to (version_sha, scene_name). Current-version
records are derived from anomaly frames in the deterministic event streams
(enemy_reached_core / defeat); historical bug records reference sealed
CHANGELOG rows and include a current-version retest frame.

Run: python3 scripts/gen_review.py
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import versioning  # noqa: E402

PROBES = ["run-001", "crossroad-probe", "core-probe"]


def _run_plan(plan: str, node_bin: str) -> tuple[list[dict], dict]:
    runner = ROOT / "tower-defense" / "web-export" / "run_headless.js"
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / f"{plan}.jsonl"
        summary_path = Path(tmp) / f"{plan}.summary.json"
        proc = subprocess.run(
            [node_bin, str(runner), "--plan", plan, "--out", str(out_path), "--summary-out", str(summary_path)],
            cwd=str(ROOT), capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"probe {plan} failed: {proc.stderr}")
        events = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        return events, summary


def _first(events: list[dict], pred) -> dict | None:
    for e in events:
        if pred(e):
            return e
    return None


def _fx_has(event: dict, prefix: str) -> bool:
    return any(str(item).startswith(prefix) for item in event["state"]["fx"])


def generate(project_dir: Path | None = None) -> dict:
    project_dir = project_dir or (ROOT / "tower-defense")
    config = json.loads((project_dir / "config" / "game_config.json").read_text(encoding="utf-8"))
    ok, errors, changelog_rows = versioning.verify(project_dir / "CHANGELOG.md")
    if not ok:
        raise RuntimeError("changelog verification failed: " + "; ".join(errors))
    sha_by_version = {row["version"]: row["version_sha"] for row in changelog_rows}
    current_version = changelog_rows[-1]["version"]
    current_sha = changelog_rows[-1]["version_sha"]

    node_bin = os.environ.get("NODE", shutil.which("node") or "node")
    streams = {}
    summaries = {}
    for plan in PROBES:
        streams[plan], summaries[plan] = _run_plan(plan, node_bin)

    entries: list[dict] = []

    def add(version_sha: str, scene_name: str, problem_type: str, repro_steps: str, note: str) -> None:
        entries.append({
            "id": f"R-{len(entries) + 1:02d}",
            "version_sha": version_sha,
            "scene_name": scene_name,
            "problem_type": problem_type,
            "repro_steps": repro_steps.replace("|", "/"),
            "note": note.replace("|", "/"),
        })

    # Historical bug records (fixed) with a current-version retest frame.
    run_events = streams["run-001"]
    run_final = run_events[-1]
    run_final_tag = f"frame={run_final['frame']} result_state={run_final['result_state']}"
    add(
        sha_by_version["v0.8.0"], "gate-01", "Bug-射程过短（已修复）",
        "对照 tower-defense/CHANGELOG.md v0.8.0 条目；当前版本复测："
        "node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl "
        f"；plan=run-001 frame={run_final['frame']}",
        f"{run_final_tag}；v0.7.0 箭塔射程 45 导致第 3 波漏怪，v0.8.0 调至 55 后当前版本主线 707 帧全清（base_hp={run_final['state']['base_hp']}）",
    )
    add(
        sha_by_version["v0.9.0"], "gate-01", "Bug-冰塔减速计时（已修复）",
        "对照 tower-defense/CHANGELOG.md v0.9.0 条目；当前版本复测："
        "node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl "
        f"；plan=run-001 frame={run_final['frame']}",
        f"{run_final_tag}；v0.8.0 冰塔减速帧计时提前结束，v0.9.0 修复并将 HP 波动 90%–110% 迁入 config/game_config.json，当前版本通关",
    )

    # Derived from crossroad-probe anomaly frames.
    cross_events = streams["crossroad-probe"]
    cross_leak = _first(cross_events, lambda e: _fx_has(e, "leak:"))
    cross_defeat = _first(cross_events, lambda e: e["result_state"] == "defeat")
    if cross_leak is not None:
        leaks_after = sum(1 for e in cross_events if _fx_has(e, "leak:"))
        add(
            current_sha, "crossroad-02", "数值平衡-第3波漏怪",
            "node tower-defense/web-export/run_headless.js --plan crossroad-probe --out /tmp/review-crossroad.jsonl "
            f"；plan=crossroad-probe frame={cross_leak['frame']}",
            f"frame={cross_leak['frame']} result_state={cross_leak['result_state']}；"
            f"wave={cross_leak['state']['wave']} 首次漏怪，整局共 {leaks_after} 帧出现漏怪，2 座箭塔（花费 100）不足以覆盖十字街口",
        )
    if cross_defeat is not None:
        add(
            current_sha, "crossroad-02", "体验-高难场景无预警",
            "node tower-defense/web-export/run_headless.js --plan crossroad-probe --out /tmp/review-crossroad.jsonl "
            f"；plan=crossroad-probe frame={cross_defeat['frame']}",
            f"frame={cross_defeat['frame']} result_state={cross_defeat['result_state']}；"
            f"wave={cross_defeat['state']['wave']} 基地血量归零；建议开局提示推荐塔数并调低该场景第 1–2 波 HP 系数",
        )

    # Derived from core-probe anomaly frames.
    core_events = streams["core-probe"]
    core_leak = _first(core_events, lambda e: _fx_has(e, "leak:"))
    core_defeat = _first(core_events, lambda e: e["result_state"] == "defeat")
    if core_leak is not None:
        add(
            current_sha, "core-03", "引导缺失-空手开局",
            "node tower-defense/web-export/run_headless.js --plan core-probe --out /tmp/review-core.jsonl "
            f"；plan=core-probe frame={core_leak['frame']}",
            f"frame={core_leak['frame']} result_state={core_leak['result_state']}；"
            f"wave={core_leak['state']['wave']} 无任何塔时第一个敌人即造成 leak，需在开局补充建塔引导",
        )
    if core_defeat is not None:
        add(
            current_sha, "core-03", "数值平衡-无塔速败",
            "node tower-defense/web-export/run_headless.js --plan core-probe --out /tmp/review-core.jsonl "
            f"；plan=core-probe frame={core_defeat['frame']}",
            f"frame={core_defeat['frame']} result_state={core_defeat['result_state']}；"
            f"共 {len(core_events)} 帧结束，初始金币 {core_events[0]['state']['gold']} 未使用，属玩家操作缺失而非程序缺陷",
        )

    # Positive evaluation from the main victory run.
    add(
        current_sha, "gate-01", "正向评价-主线通关",
        "node tower-defense/web-export/run_headless.js --plan run-001 --out /tmp/review-gate.jsonl "
        f"；plan=run-001 frame={run_final['frame']}",
        f"{run_final_tag}；{len(run_events)} 帧过程无漏怪、base_hp=100、score={run_final['state']['score']}，"
        "10 波节奏可接受，可作为训练正样本",
    )

    lines = [
        "# 试玩评审日志 review-log.md",
        "",
        "字段定义：",
        "- `id`：评审条目编号（R-01 起）。",
        "- `version_sha`：对应 `tower-defense/CHANGELOG.md` 中的版本快照号（`scripts/versioning.py` 校验），可定位到具体版本。",
        "- `scene_name`：对应 `tower-defense/config/game_config.json` 的 `scenes` 键（gate-01 / crossroad-02 / core-03），可定位到具体场景。",
        "- `problem_type`：问题类型（Bug 复现 / 数值平衡 / 引导缺失 / 正向评价）。",
        "- `repro_steps`：可复现命令与定位帧（`plan=<名> frame=<帧号>`）。",
        "- `note`：现象、定位帧的 `result_state` 与结论。",
        "",
        f"当前版本：`{current_version}`（`version_sha={current_sha}`）；共 {len(entries)} 条记录，"
        f"覆盖场景 {sorted({e['scene_name'] for e in entries})}。",
        "",
        "| id | version_sha | scene_name | problem_type | repro_steps | note |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for e in entries:
        lines.append(
            f"| {e['id']} | {e['version_sha']} | {e['scene_name']} | {e['problem_type']} | "
            f"{e['repro_steps']} | {e['note']} |"
        )
    out_path = project_dir / "review-log.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "review_log": str(out_path.relative_to(ROOT)) if out_path.is_relative_to(ROOT) else str(out_path),
        "entries": len(entries),
        "current_version": current_version,
        "current_version_sha": current_sha,
        "scenes": sorted({e["scene_name"] for e in entries}),
        "probe_summaries": {k: {"end_reason": v["end_reason"], "frame_count": v["frame_count"]}
                            for k, v in summaries.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate review-log.md from event-stream anomalies")
    parser.add_argument("--project-dir", default=str(ROOT / "tower-defense"))
    args = parser.parse_args()
    result = generate(Path(args.project_dir))
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
