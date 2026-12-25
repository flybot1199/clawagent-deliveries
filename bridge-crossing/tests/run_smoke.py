#!/usr/bin/env python3
"""Headless smoke test for the bridge-crossing engine.

Runs two paths with the default config carrier:
  1. idle -> must fail when elapsed > 10.0 s (frame 301, 10033.333 ms)
  2. scripted valid picks -> must win before the limit
Also prints the deterministic gap plan so two runs can be compared by eye.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.config import load_config, load_planks  # noqa: E402
from engine.level import valid_display_index  # noqa: E402
from engine.rules import RunLevel, initial_snapshot, on_frame  # noqa: E402


def main() -> int:
    cfg = load_config()
    print(
        f"[smoke] config: seed={cfg.seed} fps={cfg.fps} limit={cfg.time_limit_ms}ms "
        f"gaps={cfg.gap_count} planks={cfg.plank_options} walk={cfg.walk_ms}ms "
        f"penalties={cfg.wrong_pick_penalty_ms}/{cfg.invalid_pick_penalty_ms}ms "
        f"difficulty={cfg.difficulty}"
    )

    idle = RunLevel(scene="main")
    plan_sig = (idle.plan.gap_types, idle.plan.initial_orders)
    print(f"[smoke] plan: gap_types={list(plan_sig[0])} orders={[list(o) for o in plan_sig[1]]}")
    events = [initial_snapshot(idle)]
    while True:
        event = on_frame(idle, [])
        events.append(event)
        if event["result_state"] == "fail":
            break
        if event["frame"] > 400:
            print("[smoke] FAIL: idle run did not time out")
            return 1
    terminal = events[-1]
    print(
        f"[smoke] idle: result={terminal['result_state']} frame={terminal['frame']} "
        f"elapsed_ms={terminal['elapsed_ms']} limit_ms={cfg.time_limit_ms}"
    )
    if terminal["result_state"] != "fail" or terminal["elapsed_ms"] <= cfg.time_limit_ms:
        print("[smoke] FAIL: timeout boundary is wrong")
        return 1

    fast = RunLevel(scene="main")
    if (fast.plan.gap_types, fast.plan.initial_orders) != plan_sig:
        print("[smoke] FAIL: plan is not deterministic for the same seed")
        return 1
    win_event = None
    while True:
        index = valid_display_index(fast)
        inputs = [f"pick:{index}"] if index is not None else []
        event = on_frame(fast, inputs)
        if event["result_state"] == "win":
            win_event = event
            break
        if event["result_state"] == "fail" or event["frame"] > 400:
            break
    if win_event is None:
        print("[smoke] FAIL: scripted run did not win")
        return 1
    print(
        f"[smoke] scripted: result={win_event['result_state']} frame={win_event['frame']} "
        f"elapsed_ms={win_event['elapsed_ms']} bridge={win_event['bridge']}"
    )
    frozen = on_frame(fast, ["pick:0"])
    if not frozen["frozen"] or frozen["result_state"] != "win":
        print("[smoke] FAIL: input not frozen after win")
        return 1
    print("[smoke] OK: 2 paths passed (idle timeout + scripted win), deterministic plan verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
