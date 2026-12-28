"""Playtrace recorder: screen / operation / result aligned by tick and ts_ms."""

from __future__ import annotations

from .config import load_config
from .engine import apply_operation, new_state, normalize_action
from .render import canonical_json, frame_hash, render_frame, sha256_text
from .scenes import get_release, get_scene
from .scripts import build_action_script

GENESIS_HASH = "GENESIS"


def make_trace_id(version, scene_id, player_id):
    return f"{version}__{scene_id}__{player_id}"


def _seal(prev_hash, core):
    return sha256_text(prev_hash + "|" + canonical_json(core))


def _append(events, prev_hash, core):
    event_hash = _seal(prev_hash, core)
    event = {"record_type": "event", **core, "prev_hash": prev_hash, "hash": event_hash}
    events.append(event)
    return event_hash


def record_trace(version, scene_id, player_id, actions=None, cfg=None):
    """Record a deterministic playtrace.

    Each turn tick emits three aligned events with the same tick and ts_ms:
    operation -> screen (post-operation frame) -> result (state delta/outcome).
    Tick 0 is the boot screen frame at ts_ms=0.
    """
    cfg = load_config() if cfg is None else cfg
    release = get_release(version)
    scene = get_scene(scene_id)
    if scene_id not in release["scenes"]:
        raise ValueError(f"scene {scene_id} is not part of release {version}")
    script = build_action_script(version, scene_id, player_id, cfg) if actions is None else list(actions)
    tick_rate = cfg.get("tick_rate_ms")

    state = new_state(scene, cfg)
    events = []
    prev_hash = GENESIS_HASH
    seq = 0

    boot_frame = render_frame(state, scene, cfg)
    boot_core = {
        "seq": seq,
        "tick": 0,
        "ts_ms": 0,
        "kind": "screen",
        "version": version,
        "scene_id": scene_id,
        "payload": {"frame": boot_frame, "frame_sha256": frame_hash(boot_frame), "phase": "boot"},
    }
    prev_hash = _append(events, prev_hash, boot_core)

    tick = 0
    for raw_action in script:
        if state["status"] != "running":
            break
        tick = tick + 1
        seq = seq + 1
        ts_ms = tick * tick_rate
        version_scene = {"version": version, "scene_id": scene_id}

        op_core = {
            "seq": seq,
            "tick": tick,
            "ts_ms": ts_ms,
            "kind": "operation",
            **version_scene,
            "payload": normalize_action(raw_action),
        }
        prev_hash = _append(events, prev_hash, op_core)

        state, result = apply_operation(state, raw_action, scene, release, cfg)
        seq = seq + 1
        frame = render_frame(state, scene, cfg)
        screen_core = {
            "seq": seq,
            "tick": tick,
            "ts_ms": ts_ms,
            "kind": "screen",
            **version_scene,
            "payload": {"frame": frame, "frame_sha256": frame_hash(frame), "phase": "after_operation"},
        }
        prev_hash = _append(events, prev_hash, screen_core)

        seq = seq + 1
        result_core = {
            "seq": seq,
            "tick": tick,
            "ts_ms": ts_ms,
            "kind": "result",
            **version_scene,
            "payload": result,
        }
        prev_hash = _append(events, prev_hash, result_core)

    meta = {
        "record_type": "meta",
        "format_version": cfg.get("format_version"),
        "trace_id": make_trace_id(version, scene_id, player_id),
        "version": version,
        "scene_id": scene_id,
        "player_id": player_id,
        "release_features": release["features"],
        "config": cfg.to_dict(),
        "action_script": script,
        "ticks": tick,
        "event_count": len(events),
        "final_status": state["status"],
        "final_score": state["score"],
        "final_turn": state["turn"],
        "hash_algorithm": "sha256-chain",
    }
    return {"meta": meta, "events": events}


def trace_to_lines(trace):
    lines = [canonical_json(trace["meta"])]
    lines.extend(canonical_json(event) for event in trace["events"])
    return lines


def trace_to_text(trace):
    return "\n".join(trace_to_lines(trace)) + "\n"


def parse_trace_text(text):
    import json

    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    if not rows or rows[0].get("record_type") != "meta":
        raise ValueError("trace must start with a meta record")
    meta = rows[0]
    events = rows[1:]
    return meta, events
