"""HTML5 build: config sync, self-containment, control hints, Node parity."""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest

from tests._support import PROJECT_ROOT, REPO_ROOT

import scripts.sync_config as sync_config
from engine.config import load_config, load_planks
from engine.rules import RunLevel

WEB = PROJECT_ROOT / "web"


class WebParityTests(unittest.TestCase):
    def test_web_config_js_matches_json_carrier(self):
        on_disk = (WEB / "config.js").read_text(encoding="utf-8")
        rendered = sync_config.render_js()
        self.assertEqual(on_disk, rendered)
        payload = json.loads(rendered.split("=", 1)[1].rstrip(";\n "))
        cfg = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
        self.assertEqual(payload["config"], cfg.to_dict())
        self.assertEqual(payload["source"]["config_sha256"], cfg.fingerprint())
        self.assertEqual(len(payload["planks"]), 4)
        self.assertEqual(payload["config"]["wrong_pick_penalty_ms"], 750)
        self.assertEqual(payload["config"]["invalid_pick_penalty_ms"], 250)

    def test_web_bundle_is_self_contained(self):
        for name in ("index.html", "style.css", "game.js", "config.js"):
            self.assertTrue((WEB / name).is_file(), name)
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for asset in ("style.css", "config.js", "game.js"):
            self.assertIn(asset, html)
        for name in ("index.html", "style.css", "game.js", "config.js"):
            text = (WEB / name).read_text(encoding="utf-8")
            self.assertNotIn("http://", text, name)
            self.assertNotIn("https://", text, name)
            self.assertNotIn("//cdn", text, name)
        planks = load_planks()
        for plank in planks["planks"]:
            self.assertTrue((PROJECT_ROOT / plank["texture"]).is_file(), plank["texture"])
        for key in ("pick_sound", "tide_sound"):
            self.assertTrue((PROJECT_ROOT / planks["assets"][key]).is_file())

    def test_web_html_contains_control_hints(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for key in ("1", "2", "3", "4"):
            self.assertIn(f"<kbd>{key}</kbd>", html)
        self.assertIn("<kbd>R</kbd>", html)
        self.assertIn("重新开始", html)
        self.assertIn("同时满足跨距与承重", html)

    @unittest.skipUnless(shutil.which("node"), "node is required for the JS parity harness")
    def test_web_game_js_parity_with_python_engine(self):
        result = subprocess.run(
            ["node", str(PROJECT_ROOT / "tests" / "parity_test.js"), str(REPO_ROOT)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["runs"]["run-001"]["frames"], 87)
        self.assertEqual(payload["runs"]["run-001"]["mismatch_count"], 0)
        self.assertEqual(payload["runs"]["run-002-timeout"]["frames"], 308)
        self.assertEqual(payload["runs"]["run-002-timeout"]["mismatch_count"], 0)
        self.assertEqual(payload["runs"]["run-001"]["terminal"]["result_state"], "win")
        self.assertEqual(payload["runs"]["run-001"]["terminal"]["elapsed_ms"], 3666.667)
        self.assertEqual(payload["runs"]["run-002-timeout"]["terminal"]["result_state"], "fail")
        main_plan = RunLevel(scene="main").plan
        smoke_plan = RunLevel(scene="smoke").plan
        self.assertEqual(payload["plans"]["main"]["gap_types"], list(main_plan.gap_types))
        self.assertEqual(payload["plans"]["main"]["initial_orders"], [list(order) for order in main_plan.initial_orders])
        self.assertEqual(payload["plans"]["smoke"]["gap_types"], list(smoke_plan.gap_types))
        self.assertEqual(payload["plans"]["smoke"]["tide_period_frames"], 60)


if __name__ == "__main__":
    unittest.main()
