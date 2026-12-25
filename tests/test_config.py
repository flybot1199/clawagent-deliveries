"""Config carrier, env overrides, rollback and AST hardcode audit."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._support import PROJECT_ROOT, REPO_ROOT

import scripts.ast_audit as ast_audit
from scripts.verify_delivery import parse_markdown_tables
from engine.config import ConfigError, load_config, load_planks, load_scenes
from engine.level import create_level
from engine.rules import RunLevel, on_frame


def _run_until_terminal(state, inputs=None, limit=500):
    event = None
    for _ in range(limit):
        event = on_frame(state, inputs or [])
        if event["result_state"] in ("win", "fail"):
            return event
    raise AssertionError("run did not terminate")


class ConfigCarrierTests(unittest.TestCase):
    def test_config_loads_from_json_carrier(self):
        cfg = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
        raw = json.loads((PROJECT_ROOT / "config" / "game.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg.seed, 7632)
        self.assertEqual(cfg.fps, 30)
        self.assertEqual(cfg.time_limit_ms, 10000)
        self.assertEqual(cfg.gap_count, 5)
        self.assertEqual(cfg.plank_options, 4)
        self.assertEqual(cfg.walk_ms, 350)
        self.assertEqual(cfg.wrong_pick_penalty_ms, 750)
        self.assertEqual(cfg.invalid_pick_penalty_ms, 250)
        self.assertEqual(cfg.tide_period_ms, 2000)
        self.assertEqual(cfg.difficulty, "hard")
        self.assertEqual(cfg.to_dict(), raw)
        self.assertRegex(cfg.fingerprint(), r"^[0-9a-f]{64}$")
        self.assertEqual(cfg.fingerprint(), load_config(PROJECT_ROOT / "config" / "game.json", environ={}).fingerprint())

    def test_env_override_takes_effect_without_restart(self):
        default = load_config(environ={})
        overridden = load_config(environ={"BRIDGE_TIME_LIMIT_MS": "5000", "BRIDGE_WRONG_PICK_PENALTY_MS": "100"})
        self.assertEqual(default.time_limit_ms, 10000)
        self.assertEqual(overridden.time_limit_ms, 5000)
        self.assertEqual(overridden.wrong_pick_penalty_ms, 100)
        self.assertNotEqual(default.fingerprint(), overridden.fingerprint())

    def test_config_override_changes_fail_frame(self):
        base = create_level(load_config(environ={}), load_planks(), 7632)
        base_terminal = _run_until_terminal(base)
        self.assertEqual((base_terminal["frame"], base_terminal["result_state"]), (301, "fail"))

        with mock.patch.dict(os.environ, {"BRIDGE_TIME_LIMIT_MS": "5000"}, clear=True):
            overridden_state = RunLevel(scene="main")
            overridden = _run_until_terminal(overridden_state)
        # frame 150 = 5000.0 ms (not > limit), frame 151 = 5033.333 ms (> 5000)
        self.assertEqual(overridden_state.cfg.time_limit_ms, 5000)
        self.assertEqual((overridden["frame"], overridden["result_state"]), (151, "fail"))
        self.assertGreater(overridden["elapsed_ms"], 5000)
        self.assertLess(overridden["frame"], base_terminal["frame"])

    def test_unknown_env_override_rejected(self):
        with self.assertRaises(ConfigError):
            load_config(environ={"BRIDGE_TIME_LIMT_MS": "5000"})

    def test_invalid_config_values_rejected(self):
        with self.assertRaises(ConfigError):
            load_config(environ={"BRIDGE_FPS": "999"})
        with self.assertRaises(ConfigError):
            load_config(environ={"BRIDGE_TIME_LIMIT_MS": "abc"})
        with self.assertRaises(ConfigError):
            load_config(environ={"BRIDGE_PLANK_OPTIONS": "3"})

    def test_rollback_config_loads_and_is_less_punishing(self):
        current = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
        rollback = load_config(PROJECT_ROOT / "config" / "game.rollback.json", environ={})
        self.assertEqual(rollback.time_limit_ms, 12000)
        self.assertEqual(rollback.wrong_pick_penalty_ms, 500)
        self.assertEqual(rollback.invalid_pick_penalty_ms, 200)
        self.assertEqual(rollback.walk_ms, 300)
        self.assertGreater(rollback.time_limit_ms, current.time_limit_ms)
        self.assertLess(rollback.wrong_pick_penalty_ms, current.wrong_pick_penalty_ms)
        state = create_level(rollback, load_planks(), rollback.seed)
        terminal = _run_until_terminal(state)
        # frame 360 = 12000.0 ms (not > limit), frame 361 = 12033.333 ms (> 12000)
        self.assertEqual((terminal["frame"], terminal["result_state"]), (361, "fail"))
        self.assertGreater(terminal["elapsed_ms"], 12000)

    def test_rollback_table_in_parameters_md_matches_json(self):
        current = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
        rollback = load_config(PROJECT_ROOT / "config" / "game.rollback.json", environ={})
        text = (PROJECT_ROOT / "config" / "parameters.md").read_text(encoding="utf-8")
        table = next(
            table
            for table in parse_markdown_tables(text)
            if "参数" in table["header"] and any("回滚值" in column for column in table["header"])
        )
        rollback_column = next(column for column in table["header"] if "回滚值" in column)
        rows = {row["参数"].strip("`"): row for row in table["rows"]}
        for key in ("time_limit_ms", "wrong_pick_penalty_ms", "invalid_pick_penalty_ms", "walk_ms", "tide_period_ms", "fps", "seed"):
            self.assertIn(key, rows)
            self.assertEqual(str(getattr(current, key)), rows[key]["当前值（`config/game.json`）"].strip("`"))
            self.assertEqual(str(getattr(rollback, key)), rows[key][rollback_column].strip("`"))

    def test_planks_table_has_unique_solution_per_gap(self):
        data = load_planks()
        planks = data["planks"]
        self.assertEqual(len(planks), 4)
        for key, req in data["gap_requirements"].items():
            fit = [
                plank["key"]
                for plank in planks
                if req["span_min_m"] <= plank["span_m"] <= req["span_max_m"]
                and plank["load_kg"] >= req["load_min_kg"]
            ]
            self.assertEqual(fit, [key], f"gap requirement {key} must match exactly one plank")

    def test_scenes_registry_resolves_main_and_smoke(self):
        scenes = load_scenes()
        self.assertEqual(set(scenes), {"main", "smoke"})
        self.assertEqual(RunLevel(scene="main").plan.seed, 7632)
        self.assertEqual(RunLevel(scene="smoke").plan.seed, 1)
        self.assertEqual(RunLevel().plan.seed, 7632)
        with self.assertRaises(ConfigError):
            RunLevel(scene="does-not-exist")

    def test_ast_audit_finds_zero_hardcoded_tunables(self):
        result = ast_audit.run_audit(PROJECT_ROOT)
        self.assertTrue(result["ok"], result["violations"])
        self.assertEqual(result["violations"], [])
        self.assertEqual(result["hardcoded_violations"], 0)
        self.assertEqual(result["hardcoded_ratio"], 0.0)
        self.assertEqual(result["module_count"], 2)
        self.assertGreaterEqual(result["numeric_literals"], 20)
        self.assertGreaterEqual(result["config_values_checked"], 30)
        self.assertEqual(result["config_sources"], ["config/game.json", "config/game.rollback.json", "config/planks.json"])

    def test_ast_audit_detects_injected_hardcoded_value(self):
        config_values = ast_audit.collect_config_values(PROJECT_ROOT)["values"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad_module.py"
            path.write_text("def f():\n    limit = 10000\n    magic = 42\n    return limit, magic\n", encoding="utf-8")
            result = ast_audit.scan_module(path, config_values)
        reasons = {(item["value"], item["rule"]) for item in result["violations"]}
        self.assertIn((10000, "matches config value"), reasons)
        self.assertIn((42, "outside structural allow-list"), reasons)


if __name__ == "__main__":
    unittest.main()
