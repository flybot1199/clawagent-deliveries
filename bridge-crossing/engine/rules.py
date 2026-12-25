"""Frame loop for the timed bridge crossing (RunLevel / on_frame).

Frame timing: frame ``k`` has timestamp ``k * 1000 / fps`` milliseconds.
``elapsed_ms = base_frame_time + penalty_ms``.  The level fails when
``elapsed_ms > time_limit_ms`` (strictly greater, matching the delivery bid:
``elapsed > 10.0``) unless the player already reached the bank.
"""

from __future__ import annotations

import os
from typing import Any, Iterable

from engine.config import (
    ConfigError,
    GameConfig,
    PROJECT_ROOT,
    load_config,
    load_planks,
    load_scenes,
)
from engine.layout import CHARACTER_LEFT_X, CHARACTER_SPAN_X
from engine.level import LevelState, create_level, gap_requirement, pick_plank, round3
from engine.rng import SplitMix64


def base_ms(frame: int, fps: int) -> float:
    return frame * 1000.0 / fps


def RunLevel(
    seed: int | None = None,
    config_path: str | None = None,
    scene: str = "main",
) -> LevelState:
    """Create a level: scene registry + config carrier + deterministic plan."""
    scenes = load_scenes()
    if scene not in scenes:
        raise ConfigError(f"unknown scene {scene!r}; known: {', '.join(sorted(scenes))}")
    meta = scenes[scene]
    if config_path is not None:
        cfg = load_config(config_path)
    elif os.environ.get("BRIDGE_CONFIG"):
        cfg = load_config(None)
    else:
        cfg = load_config(PROJECT_ROOT / meta["config"])
    planks_data = load_planks()
    effective_seed = meta["seed"] if seed is None else int(seed)
    return create_level(cfg, planks_data, effective_seed)


def _apply_input(state: LevelState, action: str) -> bool:
    kind, _, arg = str(action).partition(":")
    if kind == "pick":
        try:
            index = int(arg)
        except ValueError:
            state.last_action = {"type": "input_invalid", "raw": str(action), "frame": state.frame}
            return False
        return pick_plank(state, index)
    state.last_action = {"type": "input_unknown", "raw": str(action), "frame": state.frame}
    return False


def _apply_tide(state: LevelState) -> bool:
    gap = state.slot
    available_indices = [
        i for i in range(state.cfg.plank_options) if state.available[gap][i]
    ]
    if len(available_indices) < 2:
        return False
    rng: SplitMix64 = state.tide_rng
    first = rng.randbelow(len(available_indices))
    second = rng.randbelow(len(available_indices) - 1)
    if second >= first:
        second += 1
    a = available_indices[first]
    b = available_indices[second]
    row = state.orders[gap]
    row[a], row[b] = row[b], row[a]
    state.last_action = {"type": "tide_swapped", "gap": gap, "a": a, "b": b, "frame": state.frame}
    return True


def on_frame(state: LevelState, inputs: Iterable[str] | None = None) -> dict[str, Any]:
    """Advance exactly one frame, apply inputs and return the frame snapshot."""
    cfg = state.cfg
    input_list = list(inputs or [])
    if state.phase in ("win", "fail"):
        # Terminal state: timecode keeps advancing so frames still align with
        # the video, but state is frozen and any attempted input is ignored.
        state.frame += 1
        return snapshot(state, input_list, frozen=True)
    state.frame += 1
    state.elapsed_ms = base_ms(state.frame, cfg.fps) + state.penalty_ms
    state.last_action = {}

    if state.phase == "walking" and state.elapsed_ms >= state.walk_end_ms:
        state.slot += 1
        if state.slot >= cfg.gap_count:
            state.phase = "win"
            state.last_action = {
                "type": "bank_reached",
                "slot": state.slot,
                "elapsed_ms": round3(state.elapsed_ms),
                "frame": state.frame,
            }
        else:
            state.phase = "select"
            state.last_action = {"type": "arrived_next_gap", "gap": state.slot, "frame": state.frame}

    if state.phase == "select" and state.frame % state.plan.tide_period_frames == 0:
        _apply_tide(state)

    for action in input_list:
        _apply_input(state, action)

    state.elapsed_ms = base_ms(state.frame, cfg.fps) + state.penalty_ms
    if state.phase not in ("win", "fail") and state.elapsed_ms > cfg.time_limit_ms:
        state.phase = "fail"
        state.last_action = {
            "type": "timeout",
            "elapsed_ms": round3(state.elapsed_ms),
            "limit_ms": cfg.time_limit_ms,
            "frame": state.frame,
        }

    return snapshot(state, input_list)


def character_x(state: LevelState) -> float:
    """Deterministic character position used by visible_action frames."""
    cfg = state.cfg
    step = CHARACTER_SPAN_X / cfg.gap_count
    x = CHARACTER_LEFT_X + state.slot * step
    if state.phase == "walking":
        remaining = max(0.0, state.walk_end_ms - state.elapsed_ms)
        progress = 1.0 - min(1.0, remaining / cfg.walk_ms)
        x += progress * step
    return round3(x)


def format_action(action: dict[str, Any]) -> str:
    kind = action.get("type", "unknown")
    if kind == "level_start":
        return "level_start"
    if kind == "plank_placed":
        return f"plank_placed:gap={action['gap']}:index={action['index']}:plank={action['plank']}"
    if kind == "plank_rejected":
        return (
            f"plank_rejected:gap={action['gap']}:index={action['index']}:"
            f"plank={action['plank']}:penalty_ms={action['penalty_ms']}"
        )
    if kind == "pick_invalid":
        suffix = f":penalty_ms={action['penalty_ms']}" if "penalty_ms" in action else ""
        return f"pick_invalid:index={action['index']}:reason={action['reason']}{suffix}"
    if kind == "pick_blocked":
        return f"pick_blocked:index={action['index']}:reason={action['reason']}"
    if kind == "arrived_next_gap":
        return f"arrived_next_gap:gap={action['gap']}"
    if kind == "bank_reached":
        return f"bank_reached:frame={action['frame']}:elapsed_ms={action['elapsed_ms']}"
    if kind == "timeout":
        return (
            f"timeout:frame={action['frame']}:elapsed_ms={action['elapsed_ms']}:"
            f"limit_ms={action['limit_ms']}"
        )
    if kind == "tide_swapped":
        return f"tide_swapped:gap={action['gap']}:a={action['a']}:b={action['b']}"
    if kind == "input_frozen":
        return f"input_frozen:attempted={'|'.join(action['attempted'])}"
    if kind == "input_invalid":
        return f"input_invalid:raw={action['raw']}"
    if kind == "input_unknown":
        return f"input_unknown:raw={action['raw']}"
    return kind


def _visible_action(state: LevelState, input_list: list[str], frozen: bool) -> str:
    if frozen:
        if input_list:
            return format_action({"type": "input_frozen", "attempted": input_list})
        return "frozen_idle"
    action = state.last_action
    if action and action.get("frame") == state.frame:
        return format_action(action)
    if state.phase == "walking":
        return f"walking:gap={state.slot}"
    return "idle"


def snapshot(
    state: LevelState, inputs: Iterable[str] | None = None, frozen: bool = False
) -> dict[str, Any]:
    cfg = state.cfg
    input_list = list(inputs or [])
    safe_slot = min(state.slot, cfg.gap_count - 1)
    options = []
    for index in range(cfg.plank_options):
        plank_id = state.orders[safe_slot][index]
        options.append(
            {
                "index": index,
                "plank": state.plank_key(plank_id),
                "span_m": state.planks_data["planks"][plank_id]["span_m"],
                "load_kg": state.planks_data["planks"][plank_id]["load_kg"],
                "available": state.available[safe_slot][index],
            }
        )
    return {
        "frame": state.frame,
        "t_ms": round3(base_ms(state.frame, cfg.fps)),
        "fps": cfg.fps,
        "scene": cfg.scene,
        "seed": state.plan.seed,
        "elapsed_ms": round3(state.elapsed_ms),
        "remaining_ms": round3(max(0.0, cfg.time_limit_ms - state.elapsed_ms)),
        "input": input_list,
        "visible_action": _visible_action(state, input_list, frozen),
        "result_state": state.result_state,
        "frozen": frozen,
        "slot": state.slot,
        "penalty_ms": state.penalty_ms,
        "bridge": list(state.bridge),
        "gap_need": gap_requirement(state),
        "options": options,
        "character_x": character_x(state),
    }


def initial_snapshot(state: LevelState) -> dict[str, Any]:
    state.last_action = {"type": "level_start", "frame": 0}
    return snapshot(state, [])
