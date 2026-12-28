import json
from pathlib import Path

from delivery.validate import check_alignment, verify_trace_file, verify_trace_text
from game.recorder import parse_trace_text
from game.render import canonical_json
from game.scenes import load_releases

ROOT = Path(__file__).resolve().parent.parent
DELIVERY = ROOT / "delivery" / "16753"


def _trace_files():
    return sorted((DELIVERY / "traces").glob("*.jsonl"))


def test_trace_three_elements_time_aligned():
    files = _trace_files()
    assert len(files) == 20
    for path in files:
        meta, events = parse_trace_text(path.read_text(encoding="utf-8"))
        assert check_alignment(meta, events) == [], path.name
        tick_rate = meta["config"]["tick_rate_ms"]
        by_tick = {}
        for event in events:
            by_tick.setdefault(event["tick"], []).append(event)
        assert [e["kind"] for e in by_tick[0]] == ["screen"]
        assert by_tick[0][0]["ts_ms"] == 0
        max_tick = max(by_tick)
        for tick in range(1, max_tick + 1):
            group = by_tick[tick]
            assert [e["kind"] for e in group] == ["operation", "screen", "result"]
            assert {e["ts_ms"] for e in group} == {tick * tick_rate}
            assert {e["version"] for e in group} == {meta["version"]}
            assert {e["scene_id"] for e in group} == {meta["scene_id"]}


def test_trace_replay_matches_screen_and_result():
    for path in _trace_files():
        result = verify_trace_file(path)
        assert result["ok"] is True, result["errors"]
        assert result["operation_events"] == result["result_events"] == result["ticks"]
        assert result["screen_events"] == result["ticks"] + 1


def test_trace_hash_chain_intact_and_tamper_detected():
    path = DELIVERY / "traces" / "v1.0.2__s04_endgame__P01.jsonl"
    meta, events = parse_trace_text(path.read_text(encoding="utf-8"))
    assert check_alignment(meta, events) == []

    tampered = [dict(event) for event in events]
    target_index = next(
        i for i, event in enumerate(tampered)
        if event["kind"] == "result" and event["tick"] == 1
    )
    payload = dict(tampered[target_index]["payload"])
    payload["score"] = payload["score"] + 1
    tampered[target_index]["payload"] = payload
    text = "\n".join(
        [canonical_json(meta)] + [canonical_json(event) for event in tampered]
    ) + "\n"
    result = verify_trace_text(text)
    assert result["ok"] is False
    assert any("hash mismatch" in error for error in result["errors"])


def test_all_version_scene_combos_covered():
    manifest = json.loads((DELIVERY / "manifest.json").read_text(encoding="utf-8"))
    releases = load_releases()
    expected = {
        (version, scene_id, player_id)
        for version, release in releases.items()
        for scene_id in release["scenes"]
        for player_id in ["P01", "P02"]
    }
    actual = {
        (t["version"], t["scene_id"], t["player_id"])
        for t in manifest["traces"]
    }
    assert actual == expected
    assert len(actual) == 20
