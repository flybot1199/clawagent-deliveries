"""Deterministic replay of a trajectory through the current rules engine.

Replaying the recorded inputs must reproduce every frame exactly.  The
recorded effective config (stored in ``trajectory/manifest.json``) is applied
so the check is self-contained, independent of environment overrides.
"""

from __future__ import annotations

import time
from typing import Any

from engine.config import GameConfig, load_planks
from engine.level import LevelState, create_level
from engine.rules import initial_snapshot, on_frame

COMPARE_FIELDS = (
    "result_state",
    "visible_action",
    "slot",
    "bridge",
    "penalty_ms",
    "character_x",
)


def config_from_dict(raw: dict[str, Any]) -> GameConfig:
    """Rebuild GameConfig from the JSON-shaped ``config`` block of a manifest."""
    data = dict(raw)
    canvas = data.pop("canvas", None)
    if canvas is not None:
        data["canvas_width"] = canvas["width"]
        data["canvas_height"] = canvas["height"]
    return GameConfig(**data)


def replay_events(events: list[dict[str, Any]], config: GameConfig) -> dict[str, Any]:
    """Re-run the engine with ``events[*].input`` and compare frame snapshots."""
    if not events:
        return {"ok": False, "errors": ["empty trajectory"], "compared": 0}
    first = events[0]
    planks_data = load_planks()
    state: LevelState = create_level(config, planks_data, int(first["seed"]))
    produced = [initial_snapshot(state)]
    for event in events[1:]:
        produced.append(on_frame(state, event.get("input", [])))

    errors: list[str] = []
    per_frame_ms: list[float] = []
    for index, (recorded, actual) in enumerate(zip(events, produced)):
        started = time.perf_counter_ns()
        for field in COMPARE_FIELDS:
            if recorded.get(field) != actual.get(field):
                errors.append(
                    f"frame {index}: field {field} recorded={recorded.get(field)!r} "
                    f"actual={actual.get(field)!r}"
                )
        recorded_elapsed = recorded.get("elapsed_ms")
        if recorded_elapsed is None or abs(float(recorded_elapsed) - float(actual["elapsed_ms"])) > 1e-6:
            errors.append(
                f"frame {index}: elapsed_ms recorded={recorded_elapsed!r} "
                f"actual={actual['elapsed_ms']!r}"
            )
        per_frame_ms.append((time.perf_counter_ns() - started) / 1_000_000)
    if len(events) != len(produced):
        errors.append(f"length mismatch: recorded={len(events)} produced={len(produced)}")

    return {
        "ok": not errors,
        "errors": errors,
        "compared": min(len(events), len(produced)),
        "per_frame_ms": per_frame_ms,
    }


def replay_stats(events: list[dict[str, Any]], config: GameConfig) -> dict[str, Any]:
    """Replay + timing: 3 rounds median total, per-frame P95, mismatch rate."""
    rounds: list[dict[str, Any]] = []
    last: dict[str, Any] = {}
    for _ in range(3):
        started = time.perf_counter_ns()
        result = replay_events(events, config)
        total_ms = (time.perf_counter_ns() - started) / 1_000_000
        rounds.append({"total_ms": total_ms, "ok": result["ok"]})
        last = result
    totals = sorted(round["total_ms"] for round in rounds)
    per_frame = sorted(last.get("per_frame_ms", []))
    p95 = per_frame[min(len(per_frame) - 1, int(0.95 * len(per_frame)))] if per_frame else 0.0
    compared = last.get("compared", 0)
    errors = len(last.get("errors", []))
    error_rate = (errors / compared) if compared else 0.0
    return {
        "ok": all(round["ok"] for round in rounds),
        "rounds": len(rounds),
        "median_total_ms": round(totals[len(totals) // 2], 3),
        "p95_per_frame_ms": round(p95, 4),
        "compared_frames": compared,
        "mismatched_frames": errors,
        "error_rate": round(error_rate, 6),
        "errors": last.get("errors", []),
    }
