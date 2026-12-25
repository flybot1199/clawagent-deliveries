"""End-to-end checks of scripts/verify_delivery.py (the 8-point verifier)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest

from tests._support import REPO_ROOT

EXPECTED_CHECKS = (
    "deliverables/required-files",
    "docs/structure-and-format",
    "engine/runnable+ast",
    "trajectory/schema",
    "trajectory/alignment",
    "review/version-scene-locatable",
    "supply/capacity",
    "license/provenance",
)


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "scripts/verify_delivery.py", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


class VerifyDeliveryTests(unittest.TestCase):
    def test_verify_delivery_script_reports_8_passed(self):
        result = _run(["--root", "bridge-crossing", "--trajectory", "trajectory/run-001.mp4"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = [line for line in result.stdout.splitlines() if line.startswith("[")]
        ok_lines = [line for line in lines if line.startswith("[OK]")]
        self.assertEqual(len(ok_lines), 8, result.stdout)
        self.assertNotIn("[FAIL]", result.stdout)
        self.assertRegex(result.stdout.splitlines()[-1], r"^8 passed \(8/8 checks\) in [0-9.]+s$")
        for name in EXPECTED_CHECKS:
            self.assertIn(f"[OK] {name}:", result.stdout)

    def test_verify_delivery_accepts_mpc_alias(self):
        result = _run(["--root", "bridge-crossing", "--trajectory", "trajectory/run-001.mpc"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("[note] --trajectory trajectory/run-001.mpc: .mpc alias -> .mp4", result.stdout)
        self.assertIn("8 passed (8/8 checks)", result.stdout)

    def test_verify_delivery_default_trajectory_and_json_details(self):
        result = _run(["--root", "bridge-crossing", "--json"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["passed"], 8)
        self.assertEqual(payload["total"], 8)
        by_name = {item["name"]: item for item in payload["results"]}
        self.assertEqual(tuple(by_name), EXPECTED_CHECKS)
        engine = by_name["engine/runnable+ast"]["details"]
        self.assertEqual(engine["fail_frame"], 301)
        self.assertEqual(engine["win_state"], "win")
        self.assertEqual(engine["ast_hardcoded"], 0)
        self.assertGreaterEqual(engine["ast_config_values"], 30)
        alignment = by_name["trajectory/alignment"]["details"]
        self.assertTrue(alignment["config_matches_current"])
        for run_id in ("run-001", "run-002-timeout"):
            run = alignment["runs"][run_id]
            self.assertTrue(run["ok"], run_id)
            self.assertEqual(run["replay_errors"], 0)
            self.assertLessEqual(run["max_error_ms"], 33.0)
            self.assertGreater(run["video_sample_count"], 0)
        review = by_name["review/version-scene-locatable"]["details"]
        self.assertEqual(review["count"], 4)
        self.assertTrue(all(entry["ok"] for entry in review["entries"]))
        license_details = by_name["license/provenance"]["details"]
        self.assertEqual(license_details["textures"], 4)
        self.assertEqual(license_details["sounds"], 2)
        self.assertTrue(license_details["grant"])


if __name__ == "__main__":
    unittest.main()
