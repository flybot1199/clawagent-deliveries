import json
from pathlib import Path

from game.recorder import parse_trace_text
from game.repro import run_repro
from game.scenes import load_releases, load_scenes

ROOT = Path(__file__).resolve().parent.parent
DELIVERY = ROOT / "delivery" / "16753"


def _reviews():
    lines = (DELIVERY / "reviews" / "reviews.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _bugs():
    folder = DELIVERY / "reviews" / "bug_repros"
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}


def test_reviews_linked_to_valid_version_scene_and_trace():
    releases = load_releases()
    scenes = load_scenes()
    reviews = _reviews()
    assert len(reviews) == 6
    for review in reviews:
        assert review["version"] in releases
        assert review["scene_id"] in releases[review["version"]]["scenes"]
        assert review["scene_id"] in scenes
        assert review["version_ref"] == f"game/releases.json#{review['version']}"
        assert review["scene_ref"] == f"game/scenes.json#{review['scene_id']}"
        trace_path = DELIVERY / review["trace_file"]
        assert trace_path.is_file()
        meta, _ = parse_trace_text(trace_path.read_text(encoding="utf-8"))
        assert meta["trace_id"] == review["trace_id"]
        assert (meta["version"], meta["scene_id"], meta["player_id"]) == (
            review["version"],
            review["scene_id"],
            review["player_id"],
        )


def test_review_trace_outcome_matches_trace():
    for review in _reviews():
        trace_path = DELIVERY / review["trace_file"]
        meta, events = parse_trace_text(trace_path.read_text(encoding="utf-8"))
        expected = {
            "final_status": meta["final_status"],
            "final_score": meta["final_score"],
            "turns": meta["final_turn"],
            "operation_events": sum(1 for e in events if e["kind"] == "operation"),
        }
        assert review["trace_outcome"] == expected
        assert 1 <= review["rating"] <= 5
        assert review["verdict"] in {"pass", "fail"}


def test_bug_repro_bug1_fixed_between_versions():
    bug = _bugs()["BUG-07741-01"]
    assert bug["version"] == "v1.0.0"
    assert bug["scene_id"] == "s02_market"
    assert bug["status"] == "fixed"
    assert bug["fixed_in"] == "v1.0.1"
    assert bug["reproduced_on_declared_version"] is True
    assert bug["reproduced_on_compare_version"] is False
    declared = run_repro("repro_bug_01", version="v1.0.0")
    compare = run_repro("repro_bug_01", version="v1.0.1")
    assert declared == bug["evidence"]["declared_version_result"]
    assert compare == bug["evidence"]["compare_version_result"]
    assert declared["observed_gain_on_full_energy"] == 60
    assert declared["expected_gain_on_full_energy"] == 30
    assert compare["observed_gain_on_full_energy"] == 30


def test_bug_repro_bug2_open_in_v102():
    bug = _bugs()["BUG-07741-02"]
    assert bug["version"] == "v1.0.2"
    assert bug["scene_id"] == "s01_tutorial"
    assert bug["status"] == "open"
    assert bug["planned_fix"] == "v1.0.3"
    assert bug["reproduced_on_declared_version"] is True
    declared = run_repro("repro_bug_02", version="v1.0.2")
    assert declared == bug["evidence"]["declared_version_result"]
    assert declared["after"] == {"turn": 1, "energy": 7, "score": 0}
    assert bug["reproduced_on_compare_version"] is True


def test_review_coverage_and_issue_links():
    reviews = _reviews()
    bugs = _bugs()
    review_ids = {r["review_id"] for r in reviews}
    pairs = {(r["version"], r["scene_id"]) for r in reviews}
    assert {v for v, _ in pairs} == {"v1.0.0", "v1.0.1", "v1.0.2"}
    assert {s for _, s in pairs} == set(load_scenes())
    findings = [(r, f) for r in reviews for f in r["findings"]]
    assert len(findings) == 3
    for review, finding in findings:
        assert 1 <= review["rating"] <= 5
        assert review["verdict"] in {"pass", "fail"}
        if finding["bug_repro_id"]:
            assert finding["bug_repro_id"] in bugs
    for bug in bugs.values():
        for review_id in bug["linked_review_ids"]:
            assert review_id in review_ids
