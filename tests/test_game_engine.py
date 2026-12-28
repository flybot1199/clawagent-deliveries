from game.config import load_config
from game.recorder import record_trace, trace_to_text
from game.repro import run_repro
from game.scenes import get_scene, load_releases


def test_all_release_scene_combos_run_to_terminal():
    cfg = load_config(environ={})
    releases = load_releases()
    combos = 0
    for version, release in releases.items():
        for scene_id in release["scenes"]:
            for player_id in cfg.get("delivery_players"):
                trace = record_trace(version, scene_id, player_id, cfg=cfg)
                meta = trace["meta"]
                combos += 1
                assert meta["ticks"] > 0
                assert meta["final_status"] in {"won", "lost"}
                assert meta["final_turn"] <= cfg.get("max_turns")
    assert combos == 20


def test_deterministic_replay_same_hash():
    cfg = load_config(environ={})
    first = record_trace("v1.0.2", "s02_market", "P01", cfg=cfg)
    second = record_trace("v1.0.2", "s02_market", "P01", cfg=cfg)
    assert trace_to_text(first) == trace_to_text(second)
    assert first["meta"]["trace_id"] == "v1.0.2__s02_market__P01"
    assert first["meta"]["event_count"] == len(first["events"])


def test_objective_reached_wins():
    cfg = load_config(environ={})
    scene = get_scene("s01_tutorial")
    trace = record_trace("v1.0.2", "s01_tutorial", "P01", cfg=cfg)
    assert trace["meta"]["final_status"] == "won"
    assert trace["meta"]["final_score"] >= scene["objective_score"]


def test_legacy_bug_reproduced_v100_and_fixed_v101():
    buggy = run_repro("repro_bug_01", version="v1.0.0")
    fixed = run_repro("repro_bug_01", version="v1.0.1")
    assert buggy["reproduced"] is True
    assert buggy["observed_gain_on_full_energy"] == 60
    assert buggy["expected_gain_on_full_energy"] == 30
    assert fixed["reproduced"] is False
    assert fixed["observed_gain_on_full_energy"] == 30
    assert fixed["expected_gain_on_full_energy"] == 30


def test_invalid_action_reject_bug_v102():
    result = run_repro("repro_bug_02", version="v1.0.2")
    assert result["reproduced"] is True
    assert result["accepted"] is False
    assert result["before"] == {"turn": 0, "energy": 8, "score": 0}
    assert result["after"] == {"turn": 1, "energy": 7, "score": 0}
    assert result["reason"].startswith("invalid_cell")
