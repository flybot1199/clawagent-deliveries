"""Minimal deterministic bug reproductions tied to release + scene."""

from __future__ import annotations

from .config import load_config
from .engine import apply_operation, new_state
from .scenes import get_release, get_scene, initial_grid


def _harvest_order(scene, cfg):
    tiles = initial_grid(scene, cfg)
    order = sorted(range(len(tiles)), key=lambda i: (tiles[i], i), reverse=True)
    return order, tiles


def repro_bug_01(cfg=None, version="v1.0.0"):
    """BUG-07741-01: full-energy harvest doubles score (v1.0.0 only)."""
    cfg = load_config() if cfg is None else cfg
    scene = get_scene("s02_market")
    release = get_release(version)
    state = new_state(scene, cfg)
    order, tiles = _harvest_order(scene, cfg)
    energy_cap = cfg.get("energy_cap")
    score_unit = cfg.get("score_unit")
    steps = []
    for cell in order[:cfg.get("tile_levels")]:
        energy_before = state["energy"]
        tile = state["grid"][cell]
        score_before = state["score"]
        state, result = apply_operation(
            state, {"op": "harvest", "cell": cell}, scene, release, cfg
        )
        steps.append(
            {
                "turn": state["turn"],
                "cell": cell,
                "tile": tile,
                "energy_before": energy_before,
                "at_energy_cap": energy_before >= energy_cap,
                "score_before": score_before,
                "score_after": state["score"],
                "gain": result["gain"],
                "base_gain": tile * score_unit,
            }
        )
    full = [s for s in steps if s["at_energy_cap"]]
    full_step = full[0] if full else steps[-1]
    return {
        "bug_id": "BUG-07741-01",
        "version": version,
        "scene_id": "s02_market",
        "feature_legacy_full_energy_double": release["features"].get("legacy_full_energy_double"),
        "steps": steps,
        "full_energy_step": full_step,
        "observed_gain_on_full_energy": full_step["gain"],
        "expected_gain_on_full_energy": full_step["base_gain"],
        "reproduced": full_step["gain"] == full_step["base_gain"] + full_step["base_gain"]
        and full_step["base_gain"] > 0,
    }


def repro_bug_02(cfg=None, version="v1.0.2"):
    """BUG-07741-02: rejected operation still consumes a turn and drains energy."""
    cfg = load_config() if cfg is None else cfg
    scene = get_scene("s01_tutorial")
    release = get_release(version)
    state = new_state(scene, cfg)
    before = {"turn": state["turn"], "energy": state["energy"], "score": state["score"]}
    bad_action = {"op": "harvest", "cell": -1}
    next_state, result = apply_operation(state, bad_action, scene, release, cfg)
    after = {"turn": next_state["turn"], "energy": next_state["energy"], "score": next_state["score"]}
    return {
        "bug_id": "BUG-07741-02",
        "version": version,
        "scene_id": "s01_tutorial",
        "action": bad_action,
        "before": before,
        "after": after,
        "accepted": result["accepted"],
        "reason": result["reason"],
        "expected": {"turn": before["turn"], "energy": before["energy"], "accepted": False},
        "observed": {"turn": after["turn"], "energy": after["energy"], "accepted": result["accepted"]},
        "reproduced": (
            not result["accepted"]
            and after["turn"] > before["turn"]
            and after["energy"] < before["energy"]
        ),
    }


REPRO_FUNCS = {
    "repro_bug_01": repro_bug_01,
    "repro_bug_02": repro_bug_02,
}


def run_repro(func_name, cfg=None, version=None):
    func = REPRO_FUNCS[func_name]
    if version is None:
        return func(cfg=cfg)
    return func(cfg=cfg, version=version)
