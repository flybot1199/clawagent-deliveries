#!/usr/bin/env python3
"""Generate deterministic trajectory sessions + JSONL traces for Deep Space Guard.

The generator drives the Python reference engine (scripts/ref_engine.py) with a
scripted touch input plan:

  run-001  class=clear   menu -> main -> boss -> end(victory)
  run-002  class=defeat  menu -> main -> end(defeat), player stays still
  run-003  class=retry   menu -> main -> end(defeat) -> retry -> main -> boss -> end(victory)

The clear/retry sessions use a deterministic dodge planner for touch targets;
every emitted touch coordinate is stored in trajectory/sessions/*.session.json
so the Node/HTML5 runtime can replay the exact same input without the planner.
"""

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from ref_engine import Engine, load_config  # noqa: E402

OUT_DIR = os.path.join(ROOT, "deepspace-guard", "trajectory")

# Input-script constants for the demo driver (not gameplay tunables).
START_TAP_FRAME = 4
RETRY_DELAY_FRAMES = 4
PLAN_REACH_FACTOR = 6
PLAN_GRID = 4
PLAN_LOOKAHEAD_FRAMES = 60


def _button_center(cfg, key):
    btn = cfg["touch"][key]
    return btn["x"] + btn["w"] / 2, btn["y"] + btn["h"] / 2


def choose_target(engine):
    """Pick a touch target x that maximises clearance from approaching bullets."""
    cfg = engine.cfg
    width = cfg["playfield"]["width"]
    player = cfg["player"]
    bullet_r = cfg["bullet"]["radius"]
    hit_r = player["hit_radius"] + bullet_r
    fps = cfg["timing"]["fps"]
    dt = 1.0 / fps
    py = engine.player_y
    reach = player["speed"] * dt * PLAN_REACH_FACTOR
    lo = max(player["radius"], engine.player_x - reach)
    hi = min(width - player["radius"], engine.player_x + reach)

    candidates = []
    x = lo
    while x <= hi + 1e-9:
        candidates.append(round(x, 3))
        x += PLAN_GRID
    if engine.player_x not in candidates:
        candidates.append(round(engine.player_x, 3))

    relevant = []
    for b in engine.bullets:
        if b.vy <= 0:
            continue
        dy = py - b.y
        if dy < 0:
            continue
        t_frames = dy / (b.vy * dt)
        if t_frames > PLAN_LOOKAHEAD_FRAMES:
            continue
        bx = b.x + b.vx * t_frames * dt
        relevant.append((bx, t_frames))

    if not relevant:
        if abs(engine.touch_x - engine.player_x) <= reach:
            return engine.touch_x
        return engine.player_x

    best_x = engine.player_x
    best_key = None
    for cand in candidates:
        min_clear = 1e9
        weighted = 0.0
        for bx, t_frames in relevant:
            clear = abs(bx - cand) - hit_r
            urgency = 1.0 + (PLAN_LOOKAHEAD_FRAMES - t_frames) / PLAN_LOOKAHEAD_FRAMES
            if clear < min_clear:
                min_clear = clear
            weighted += max(clear, -hit_r * 4) * urgency
        key = (round(min_clear, 3), round(weighted, 3), -abs(cand - engine.touch_x))
        if best_key is None or key > best_key:
            best_key = key
            best_x = cand
    return best_x


def build_run(cfg, run_id, run_class, seed, expected_results, mode, bot_after_retry=True):
    engine = Engine(cfg, seed=seed, expected_results=expected_results)
    events = []
    records = []
    max_frames = cfg["timing"]["max_frames"]
    hold = cfg["timing"]["end_hold_frames"]
    start_x, start_y = _button_center(cfg, "start_button")
    retry_x, retry_y = _button_center(cfg, "retry_button")

    started = False
    retry_done = mode != "retry"
    pending_retry_frame = None
    end_start = None

    for f in range(max_frames):
        ev = None
        scene = engine.scene
        if f == START_TAP_FRAME and scene == "menu" and not started:
            ev = {"frame": f, "type": "tap", "x": start_x, "y": start_y}
            started = True
        elif scene in ("main", "boss") and (mode == "clear" or (mode == "retry" and retry_done)):
            target = choose_target(engine)
            if abs(target - engine.touch_x) > 1e-6:
                ev = {"frame": f, "type": "touch", "x": target, "y": engine.player_y}
        elif scene == "end" and mode == "retry" and not retry_done:
            if pending_retry_frame is None:
                pending_retry_frame = f + RETRY_DELAY_FRAMES
            if f == pending_retry_frame:
                ev = {"frame": f, "type": "tap", "x": retry_x, "y": retry_y}
                pending_retry_frame = None
                retry_done = True

        rec = engine.step(f, ev)
        if ev is not None:
            events.append(ev)
        records.append(rec)

        if rec["scene_name"] == "end":
            if end_start is None:
                end_start = f
            if retry_done and f - end_start >= hold:
                break
        else:
            end_start = None

    session = {
        "run_id": run_id,
        "class": run_class,
        "seed": seed,
        "expected_results": expected_results,
        "events": events,
    }
    summary = {
        "run_id": run_id,
        "class": run_class,
        "frames": len(records),
        "final_scene": records[-1]["scene_name"],
        "final_result_state": records[-1]["result_state"],
        "final_expected": records[-1]["expected"],
        "events": len(events),
    }
    return session, records, summary


def main():
    cfg = load_config(os.path.join(ROOT, "deepspace-guard", "config", "game_config.json"), env={})
    sessions_dir = os.path.join(OUT_DIR, "sessions")
    os.makedirs(sessions_dir, exist_ok=True)
    specs = [
        ("run-001", "clear", cfg["rng"]["seed_default"], ["victory"], "clear"),
        ("run-002", "defeat", cfg["rng"]["seed_default"], ["defeat"], "defeat"),
        ("run-003", "retry", cfg["rng"]["seed_default"], ["defeat", "victory"], "retry"),
    ]
    summaries = []
    for run_id, run_class, seed, expected, mode in specs:
        session, records, summary = build_run(cfg, run_id, run_class, seed, expected, mode)
        with open(os.path.join(sessions_dir, run_id + ".session.json"), "w", encoding="utf-8") as fh:
            json.dump(session, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        with open(os.path.join(OUT_DIR, run_id + ".jsonl"), "w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
        summaries.append(summary)
        print(json.dumps(summary, ensure_ascii=False))
    with open(os.path.join(OUT_DIR, "sessions", "index.json"), "w", encoding="utf-8") as fh:
        json.dump({"runs": summaries}, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


if __name__ == "__main__":
    main()
