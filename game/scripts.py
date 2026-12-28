"""Deterministic simulated-player action scripts."""

from __future__ import annotations

from .scenes import get_scene, initial_grid


def _player_profile(player_id, cfg):
    players = cfg.get("players")
    if player_id not in players:
        raise KeyError(f"unknown player: {player_id}")
    return players[player_id]


def build_action_script(version, scene_id, player_id, cfg):
    """Build a deterministic, valid action script for (version, scene, player)."""
    scene = get_scene(scene_id)
    profile = _player_profile(player_id, cfg)
    tiles = initial_grid(scene, cfg)
    indices = list(range(len(tiles)))
    if profile["strategy"] == "greedy":
        order = sorted(indices, key=lambda i: (tiles[i], i), reverse=True)
    elif profile["strategy"] == "reverse":
        order = sorted(indices, key=lambda i: (i,), reverse=True)
    else:
        raise KeyError(f"unknown strategy: {profile['strategy']}")

    noop_every = profile.get("noop_every", cfg.get("script_noop_every"))
    actions = []
    cursor = 0
    for turn_index in range(cfg.get("max_turns")):
        if noop_every and turn_index % noop_every == 0:
            actions.append({"op": "noop"})
        else:
            if cursor >= len(order):
                break
            actions.append({"op": "harvest", "cell": order[cursor]})
            cursor = cursor + 1
    return actions
