"""Assets (PNG/WAV) provenance and deterministic software renderer."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
import wave
from pathlib import Path

from tests._support import PROJECT_ROOT, REPO_ROOT

import scripts.build_assets as build_assets
from engine.config import load_config, load_planks
from engine.png import png_info
from engine.renderer import render_frame
from engine.rules import RunLevel, initial_snapshot, on_frame

CFG = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
PLANKS = load_planks(PROJECT_ROOT / "config" / "planks.json")
ASSETS = PROJECT_ROOT / "assets"


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


class AssetTests(unittest.TestCase):
    def test_assets_manifest_matches_files_and_sha256(self):
        manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
        files = manifest["files"]
        self.assertEqual(len(files), 6)
        self.assertEqual(sum(1 for item in files if item["kind"] == "texture"), 4)
        self.assertEqual(sum(1 for item in files if item["kind"] == "sound"), 2)
        self.assertEqual(manifest["license"], "CC0-1.0")
        self.assertIs(manifest["ai_training_eval_modification_grant"], True)
        self.assertTrue((REPO_ROOT / manifest["generator"]).is_file())
        for item in files:
            path = PROJECT_ROOT / item["path"]
            self.assertTrue(path.is_file(), item["path"])
            self.assertEqual(path.stat().st_size, item["bytes"], item["path"])
            self.assertEqual(_sha256(path), item["sha256"], item["path"])
            self.assertEqual(item["license"], "CC0-1.0")
            self.assertTrue(item["source"].startswith("self-generated: scripts/build_assets.py"))

    def test_asset_generation_is_deterministic(self):
        manifest_path = ASSETS / "manifest.json"
        before_manifest = manifest_path.read_text(encoding="utf-8")
        before_hashes = {
            item["path"]: item["sha256"]
            for item in json.loads(before_manifest)["files"]
        }
        build_assets.build()
        after_manifest = manifest_path.read_text(encoding="utf-8")
        after_hashes = {
            item["path"]: item["sha256"]
            for item in json.loads(after_manifest)["files"]
        }
        self.assertEqual(before_manifest, after_manifest)
        self.assertEqual(before_hashes, after_hashes)

    def test_png_textures_are_valid_rgb_pngs(self):
        manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            if item["kind"] != "texture":
                continue
            info = png_info(PROJECT_ROOT / item["path"])
            self.assertEqual((info["width"], info["height"]), (64, 32), item["path"])
            self.assertEqual(info["bit_depth"], 8)
            self.assertEqual(info["color_type"], 2)

    def test_wav_sounds_are_16bit_mono_pcm(self):
        manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            if item["kind"] != "sound":
                continue
            with wave.open(str(PROJECT_ROOT / item["path"]), "rb") as handle:
                self.assertEqual(handle.getnchannels(), 1, item["path"])
                self.assertEqual(handle.getsampwidth(), 2, item["path"])
                self.assertEqual(handle.getframerate(), item["sample_rate"], item["path"])
                self.assertEqual(handle.getnframes(), item["sample_rate"] * item["duration_ms"] // 1000, item["path"])

    def test_font_covers_renderer_strings(self):
        from engine.font import GLYPHS

        for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .:-/=>!?%+,_":
            self.assertIn(char, GLYPHS)

    def test_renderer_frame_is_deterministic_and_correct_size(self):
        event = initial_snapshot(RunLevel(scene="main"))
        first = render_frame(event, CFG, PLANKS)
        second = render_frame(event, CFG, PLANKS)
        self.assertEqual(first.pixels, second.pixels)
        self.assertEqual((first.width, first.height), (320, 180))
        self.assertEqual(len(first.pixels), 320 * 180 * 3)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "frame.png"
            first.write_png(out)
            info = png_info(out)
        self.assertEqual((info["width"], info["height"]), (320, 180))
        # rendering must not mutate the event snapshot
        self.assertEqual(event, initial_snapshot(RunLevel(scene="main")))

    def test_renderer_shows_load_requirement_and_plank_load(self):
        """Regression for review R-004: load values must be rendered."""
        event = initial_snapshot(RunLevel(scene="main"))
        base = render_frame(event, CFG, PLANKS).pixels

        need_changed = copy.deepcopy(event)
        need_changed["gap_need"]["load_min_kg"] += 77
        need_pixels = render_frame(need_changed, CFG, PLANKS).pixels
        need_diff = sum(
            1
            for y in range(30, 42)
            for x in range(0, 320)
            if need_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
            != base[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
        )
        self.assertGreater(need_diff, 0, "gap load requirement must change rendered pixels")

        planks_changed = copy.deepcopy(PLANKS)
        plank_key = event["options"][0]["plank"]
        for plank in planks_changed["planks"]:
            if plank["key"] == plank_key:
                plank["load_kg"] += 55
        plank_pixels = render_frame(event, CFG, planks_changed).pixels
        card_diff = sum(
            1
            for y in range(136, 162)
            for x in range(0, 320)
            if plank_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
            != base[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
        )
        self.assertGreater(card_diff, 0, "plank load must change rendered card pixels")

    def test_renderer_terminal_overlay_and_frozen_status(self):
        state = RunLevel(scene="main")
        win_event = None
        for _ in range(400):
            from engine.level import valid_display_index

            index = valid_display_index(state)
            event = on_frame(state, [f"pick:{index}"] if index is not None else [])
            if event["result_state"] == "win":
                win_event = event
                break
        self.assertIsNotNone(win_event)
        frozen_event = on_frame(state, ["pick:0"])
        self.assertTrue(frozen_event["frozen"])

        win_pixels = render_frame(win_event, CFG, PLANKS).pixels
        frozen_pixels = render_frame(frozen_event, CFG, PLANKS).pixels
        overlay = sum(
            1
            for y in range(54, 92)
            for x in range(0, 320)
            if win_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
            != frozen_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
        )
        self.assertGreater(overlay, 0, "INPUT FROZEN must be drawn in the overlay band")
        status_diff = sum(
            1
            for y in range(164, 180)
            for x in range(0, 320)
            if win_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
            != frozen_pixels[(y * 320 + x) * 3 : (y * 320 + x) * 3 + 3]
        )
        self.assertGreater(status_diff, 0, "frozen status strip must differ from terminal action")


if __name__ == "__main__":
    unittest.main()
