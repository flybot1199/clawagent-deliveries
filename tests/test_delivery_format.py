import json
from pathlib import Path

from delivery.build import build_dataset
from delivery.validate import verify_dataset

ROOT = Path(__file__).resolve().parent.parent
DELIVERY = ROOT / "delivery" / "16753"


def test_manifest_matches_committed_files_and_hashes():
    result = verify_dataset(DELIVERY)
    assert result["ok"] is True, result["errors"]
    assert result["counts"] == {
        "projects": 1,
        "versions": 3,
        "scenes": 4,
        "players": 2,
        "traces": 20,
        "trace_ticks": 275,
        "screen_events": 295,
        "operation_events": 275,
        "result_events": 275,
        "reviews": 6,
        "issues": 3,
        "bug_repros": 2,
    }


def test_delivery_structure_doc_covers_required_sections():
    doc = (ROOT / "docs" / "delivery_format.md").read_text(encoding="utf-8")
    for token in [
        "目录结构",
        "manifest.json",
        "inventory.json",
        "traces/",
        "reviews/reviews.jsonl",
        "reviews/bug_repros/",
        "meta",
        "operation",
        "screen",
        "result",
        "ts_ms = tick * tick_rate_ms",
        "tick_rate_ms",
        "版本",
        "场景",
    ]:
        assert token in doc, token
    for rel in [
        "docs/delivery_format.md",
        "docs/inventory.md",
        "docs/provenance_and_license.md",
        "docs/design_draft.md",
        "docs/version_history.md",
        "docs/orders/16753.md",
    ]:
        assert (ROOT / rel).is_file(), rel
    root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/orders/16753.md" in root_readme
    for name in ["playtrace", "review", "bug_repro", "manifest"]:
        schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
        assert schema["$schema"].startswith("https://json-schema.org/")


def test_rebuild_is_byte_identical(tmp_path):
    out = tmp_path / "16753"
    manifest = build_dataset(out_dir=out)
    out_files = sorted(
        p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()
    )
    committed_files = sorted(
        p.relative_to(DELIVERY).as_posix() for p in DELIVERY.rglob("*") if p.is_file()
    )
    assert out_files == committed_files
    for rel in out_files:
        assert (out / rel).read_bytes() == (DELIVERY / rel).read_bytes(), rel
    assert manifest["counts"]["traces"] == 20


def test_inventory_matches_manifest_counts_and_capacity(tmp_path):
    manifest = json.loads((DELIVERY / "manifest.json").read_text(encoding="utf-8"))
    inventory = json.loads((DELIVERY / "inventory.json").read_text(encoding="utf-8"))
    assert inventory["this_order"] == manifest["counts"]
    expansion = inventory["expandable_same_template"]
    assert expansion["release_scene_combos"] == 10
    assert expansion["traces_at_order_players"] == manifest["counts"]["traces"] == 20
    assert expansion["traces_at_4_players"] == 40
    doc = (ROOT / "docs" / "inventory.md").read_text(encoding="utf-8")
    for token in ["20", "40", "275", "6", "2", "4", "3"]:
        assert token in doc, token
    out = tmp_path / "expand"
    expanded = build_dataset(out_dir=out, players=["P01", "P02", "P03", "P04"])
    assert expanded["counts"]["traces"] == 40
    assert expanded["counts"]["players"] == 4
