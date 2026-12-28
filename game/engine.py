"""Deterministic turn-based game rules for Orbit Forge."""

from __future__ import annotations

from .render import canonical_json, sha256_text
from .scenes import initial_grid


def new_state(scene, cfg):
    return {
        "scene_id": scene["id"],
        "grid": initial_grid(scene, cfg),
        "score": 0,
        "energy": scene["initial_energy"],
        "turn": 0,
        "status": "running",
    }


def normalize_action(action):
    op = action.get("op")
    if op == "harvest":
        return {"op": "harvest", "cell": action.get("cell")}
    if op == "noop":
        return {"op": "noop"}
    return {"op": op}


def grid_hash(grid):
    return sha256_text(canonical_json(grid))


def apply_operation(state, action, scene, release, cfg):
    """Apply one operation and return (next_state, result_payload)."""
    grid = list(state["grid"])
    score = state["score"]
    energy = state["energy"]
    turn = state["turn"]
    status = state["status"]
    accepted = False
    reason = None
    gain = 0

    if status != "running":
        reason = "game_over"
    else:
        op = action.get("op")
        if op == "noop":
            energy = max(0, energy - cfg.get("noop_drain"))
            turn = turn + 1
            accepted = True
        elif op == "harvest":
            size = cfg.get("grid_size")
            cell = action.get("cell")
            valid_cell = isinstance(cell, int) and not isinstance(cell, bool)
            if not valid_cell or cell < 0 or cell >= size * size:
                reason = "invalid_cell"
            elif grid[cell] == cfg.get("empty_tile"):
                reason = "empty_cell"
            else:
                tile = grid[cell]
                gain = tile * cfg.get("score_unit")
                features = release["features"]
                if features.get("legacy_full_energy_double") and energy >= cfg.get("energy_cap"):
                    gain = gain + gain
                score = score + gain
                grid[cell] = cfg.get("empty_tile")
                energy = min(cfg.get("energy_cap"), energy + 1)
                turn = turn + 1
                accepted = True
            if not accepted and release["features"].get("reject_consumes_turn"):
                turn = turn + 1
                energy = max(0, energy - cfg.get("reject_drain"))
                reason = str(reason) + ":turn_consumed"
        else:
            reason = "unknown_op"

    if status == "running" and turn > state["turn"]:
        if score >= scene["objective_score"]:
            status = "won"
        elif turn >= cfg.get("max_turns") or energy <= cfg.get("empty_tile"):
            status = "lost"

    next_state = {
        "scene_id": state["scene_id"],
        "grid": grid,
        "score": score,
        "energy": energy,
        "turn": turn,
        "status": status,
    }
    result = {
        "accepted": accepted,
        "reason": reason,
        "gain": gain,
        "score": score,
        "energy": energy,
        "turn": turn,
        "status": status,
        "grid_sha256": grid_hash(grid),
    }
    return next_state, result
