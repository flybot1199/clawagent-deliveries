"""Delivery tests for order 16669 (Deep Space Guard).

Runs with the Python standard library only:
  python3 -m unittest discover -s tests -t . -v
All data is fictional; the suite uses no network, no database and no real credentials.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "deepspace-guard")
SCRIPTS = os.path.join(ROOT, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import check_no_hardcode  # noqa: E402
import ref_engine  # noqa: E402
import validate_delivery  # noqa: E402


def _read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def _run(cmd, cwd=ROOT, env=None):
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(cmd, cwd=cwd, env=merged, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)


class DeliveryTests(unittest.TestCase):
    maxDiff = None
    RUNS = ("run-001", "run-002", "run-003")

    @classmethod
    def setUpClass(cls):
        cls.cfg = ref_engine.load_config(os.path.join(GAME, "config", "game_config.json"), env={})

    # ------------------------------------------------------------------ criterion 1
    def test_delivery_structure_complete(self):
        info = validate_delivery.check_files(GAME)
        self.assertEqual(info["errors"], [])
        self.assertEqual(info["assets"], {"png": 12, "wav": 4, "svg": 2})
        for rel in validate_delivery.REQUIRED_FILES:
            self.assertTrue(os.path.isfile(os.path.join(GAME, rel)), rel)
        for run_id in self.RUNS:
            self.assertTrue(os.path.isfile(os.path.join(GAME, "trajectory", run_id + ".jsonl")))
            self.assertTrue(os.path.isfile(os.path.join(GAME, "trajectory", run_id + ".manifest.json")))
            self.assertTrue(os.path.isfile(os.path.join(GAME, "trajectory", "sessions", run_id + ".session.json")))

    def test_readme_documents_tree_and_fields(self):
        text = _read(os.path.join(GAME, "README.md"))
        for token in ("目录树", "字段定义", "启动", "回放", "评审定位", "可供量", "来源与授权"):
            self.assertIn(token, text, token)
        for token in (
            "project.godot", "main.tscn", "scenes/menu.tscn", "scenes/boss.tscn", "scenes/end.tscn",
            "config/game_config.json", "scripts/game_engine.gd", "scripts/spawner.gd", "scripts/session.gd",
            "scripts/game_config.gd", "scripts/touch_input.gd", "web-export/index.html",
            "trajectory/run-001.jsonl", "trajectory/run-001.manifest.json", "trajectory/sessions",
            "SOURCES.md", "CHANGELOG.md", "design-draft.md", "review-log.md", "supply-capacity.md",
        ):
            self.assertIn(token, text, token)
        for field in (
            "frame", "ts_ms", "scene_name", "input.type", "input.x / input.y",
            "visible_action.scene", "visible_action.player.x / y", "visible_action.bullets",
            "visible_action.wave", "visible_action.hp", "visible_action.score",
            "result_state", "result_reason", "expected",
        ):
            self.assertIn("| " + field + " |", text, field)

    def test_mobile_export_and_touch_support(self):
        project = _read(os.path.join(GAME, "project.godot"))
        self.assertIn('run/main_scene="res://main.tscn"', project)
        self.assertIn("window/size/viewport_width=360", project)
        self.assertIn("window/size/viewport_height=640", project)
        self.assertIn("window/handheld/orientation=1", project)
        presets = _read(os.path.join(GAME, "export_presets.cfg"))
        self.assertIn('platform="Android"', presets)
        self.assertIn('platform="iOS"', presets)
        self.assertIn("orientation/portrait=true", presets)
        touch = _read(os.path.join(GAME, "scripts", "touch_input.gd"))
        self.assertIn("InputEventScreenTouch", touch)
        self.assertIn("InputEventScreenDrag", touch)
        self.assertIn("touch.margin", _read(os.path.join(GAME, "config", "README.md")))
        html = _read(os.path.join(GAME, "web-export", "index.html"))
        self.assertIn("viewport", html)
        self.assertIn("touch-action: none", html)
        app = _read(os.path.join(GAME, "web-export", "app.js"))
        self.assertIn("pointerdown", app)
        self.assertIn("pointermove", app)
        self.assertTrue(os.path.isfile(os.path.join(GAME, "scenes", "menu.tscn")))
        self.assertTrue(os.path.isfile(os.path.join(GAME, "scenes", "boss.tscn")))
        self.assertTrue(os.path.isfile(os.path.join(GAME, "scenes", "end.tscn")))

    # ------------------------------------------------------------------ criterion 2
    def test_web_runtime_node_headless(self):
        if not shutil.which("node"):
            self.skipTest("node not available")
        script = r"""
const path = require('path');
const fs = require('fs');
const root = process.argv[1];
const DSG = require(path.join(root, 'deepspace-guard', 'web-export', 'game.js'));
const cfg = JSON.parse(fs.readFileSync(path.join(root, 'deepspace-guard', 'config', 'game_config.json'), 'utf8'));
const sess = JSON.parse(fs.readFileSync(path.join(root, 'deepspace-guard', 'trajectory', 'sessions', 'run-001.session.json'), 'utf8'));
const records = DSG.runSession(cfg, sess);
const last = records[records.length - 1];
const e = new DSG.Engine(cfg);
e.startSession();
e.SpawnWave(1);
const waveBullets = e.bullets.length;
e.OnTouch(-50, 99999);
const clamped = { x: e.touchX, y: e.touchY };
e.EndSession('time_survived');
const out = {
  api: ['OnTouch', 'OnFrame', 'SpawnWave', 'EndSession', 'step'].every(k => typeof e[k] === 'function'),
  frames: records.length,
  final_scene: last.scene_name,
  final_result: last.result_state,
  wave_bullets: waveBullets,
  base_count: cfg.waves.base_count,
  clamped: clamped,
  margin: cfg.touch.margin,
  height: cfg.playfield.height
};
console.log(JSON.stringify(out));
"""
        proc = _run(["node", "-e", script, ROOT])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertTrue(out["api"])
        self.assertEqual(out["frames"], 310)
        self.assertEqual(out["final_scene"], "end")
        self.assertEqual(out["final_result"], "victory")
        self.assertEqual(out["wave_bullets"], out["base_count"])
        self.assertEqual(out["clamped"], {"x": out["margin"], "y": out["height"] - out["margin"]})

    def test_reference_engine_replays_committed_trajectories(self):
        expected_final = {"run-001": "victory", "run-002": "defeat", "run-003": "victory"}
        classes = {}
        for run_id in self.RUNS:
            session = json.loads(_read(os.path.join(GAME, "trajectory", "sessions", run_id + ".session.json")))
            committed = _jsonl(os.path.join(GAME, "trajectory", run_id + ".jsonl"))
            replayed = ref_engine.run_session(self.cfg, session)
            classes[run_id] = session["class"]
            self.assertEqual(len(replayed), len(committed), run_id)
            end_results = []
            for idx, (a, b) in enumerate(zip(committed, replayed)):
                tag = f"{run_id}:{idx}"
                for key in ("frame", "ts_ms", "scene_name", "result_state", "result_reason", "expected"):
                    self.assertEqual(a[key], b[key], f"{tag} {key}")
                self.assertEqual(a["input"]["type"], b["input"]["type"], tag)
                self.assertAlmostEqual(a["input"]["x"], b["input"]["x"], places=2, msg=tag)
                self.assertAlmostEqual(a["input"]["y"], b["input"]["y"], places=2, msg=tag)
                for key in ("scene", "wave", "hp", "score"):
                    self.assertEqual(a["visible_action"][key], b["visible_action"][key], f"{tag} {key}")
                self.assertAlmostEqual(a["visible_action"]["player"]["x"], b["visible_action"]["player"]["x"], places=2, msg=tag)
                self.assertAlmostEqual(a["visible_action"]["player"]["y"], b["visible_action"]["player"]["y"], places=2, msg=tag)
                self.assertEqual(len(a["visible_action"]["bullets"]), len(b["visible_action"]["bullets"]), tag)
                for ba, bb in zip(a["visible_action"]["bullets"], b["visible_action"]["bullets"]):
                    self.assertEqual((ba["id"], ba["kind"]), (bb["id"], bb["kind"]), tag)
                    self.assertAlmostEqual(ba["x"], bb["x"], places=2, msg=tag)
                    self.assertAlmostEqual(ba["y"], bb["y"], places=2, msg=tag)
                self.assertEqual(a["result_state"], a["expected"], f"{tag} error_rate must be 0")
                if a["scene_name"] == "end" and (idx == 0 or committed[idx - 1]["scene_name"] != "end"):
                    end_results.append(a["result_state"])
            self.assertEqual(replayed[-1]["result_state"], expected_final[run_id], run_id)
            if run_id == "run-003":
                self.assertEqual(end_results, ["defeat", "victory"])
                first_retry = next(r for r in replayed if r["scene_name"] == "main" and r["frame"] > 190)
                self.assertEqual(first_retry["input"]["type"], "tap")
            self.assertEqual(replayed[-1]["result_state"], replayed[-1]["expected"], run_id)
        self.assertEqual(set(classes.values()), {"clear", "defeat", "retry"})

    def test_trajectory_three_elements_and_timestamps(self):
        info = validate_delivery.check_trajectory_alignment(GAME, self.cfg)
        self.assertEqual(info["errors"], [])
        tol = self.cfg["trajectory"]["ts_tolerance_ms"]
        self.assertEqual(tol, 33)
        self.assertEqual(set(info["stats"].keys()), set(self.RUNS))
        total_png = 0
        for run_id in self.RUNS:
            stats = info["stats"][run_id]
            self.assertEqual(stats["error_rate"], 0.0)
            self.assertLessEqual(stats["max_ts_error_ms"], tol)
            self.assertLessEqual(stats["max_frame_interval_error_ms"], tol)
            self.assertEqual(stats["scenes"], ["boss", "end", "main", "menu"])
            records = _jsonl(os.path.join(GAME, "trajectory", run_id + ".jsonl"))
            manifest = json.loads(_read(os.path.join(GAME, "trajectory", run_id + ".manifest.json")))
            session = json.loads(_read(os.path.join(GAME, "trajectory", "sessions", run_id + ".session.json")))
            self.assertEqual(manifest["class"], session["class"])
            self.assertEqual(manifest["frame_count"], len(records))
            self.assertEqual(manifest["fps"], self.cfg["timing"]["fps"])
            self.assertEqual([m["frame"] for m in manifest["frames"]], list(range(len(records))))
            for rec, mf in zip(records, manifest["frames"]):
                self.assertIn("input", rec)
                self.assertIn("visible_action", rec)
                self.assertIn("result_state", rec)
                self.assertEqual(rec["frame"], mf["frame"])
                self.assertEqual(rec["ts_ms"], mf["ts_ms"])
                self.assertEqual(rec["ts_ms"], (rec["frame"] * 1000 + 30) // 60)
                png = os.path.join(GAME, "trajectory", mf["file"])
                self.assertTrue(os.path.isfile(png), png)
                with open(png, "rb") as fh:
                    head = fh.read(24)
                self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
                total_png += 1
        self.assertEqual(total_png, 310 + 194 + 498)
        self.assertEqual(info["stats"]["run-001"]["frames"], 310)
        self.assertEqual(info["stats"]["run-002"]["frames"], 194)
        self.assertEqual(info["stats"]["run-003"]["frames"], 498)

    def test_js_replay_matches_committed_trajectories(self):
        if not shutil.which("node"):
            self.skipTest("node not available")
        expected_final = {"run-001": "victory", "run-002": "defeat", "run-003": "victory"}
        for run_id in self.RUNS:
            proc = _run(["node", os.path.join(SCRIPTS, "verify_trajectory.js"), run_id])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            out = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["problems"], 0, out)
            self.assertEqual(out["error_rate"], 0, out)
            self.assertEqual(out["final_scene"], "end", out)
            self.assertEqual(out["final_result_state"], expected_final[run_id], out)
            self.assertEqual(out["frames_committed"], out["frames_replayed"], out)

    def test_godot_project_static_structure(self):
        info = validate_delivery.check_godot_project(GAME)
        self.assertEqual(info["errors"], [])
        self.assertIn(info["mode"], ("static", "godot_headless"))
        engine_text = _read(os.path.join(GAME, "scripts", "game_engine.gd"))
        for symbol in ("func OnTouch", "func SpawnWave", "func OnFrame", "func EndSession", "func apply_input"):
            self.assertIn(symbol, engine_text, symbol)
        spawner = _read(os.path.join(GAME, "scripts", "spawner.gd"))
        for token in ('cfg["waves"]', 'cfg["bullet"]["speed"]', 'cfg["session"]["boss_start_wave"]'):
            self.assertIn(token, spawner, token)
        self.assertIn("time_survived", _read(os.path.join(GAME, "scripts", "session.gd")))
        for rel in ("main.tscn", "scenes/menu.tscn", "scenes/boss.tscn", "scenes/end.tscn"):
            self.assertTrue(os.path.isfile(os.path.join(GAME, rel)), rel)

    def test_review_entries_bind_version_scene_and_frame(self):
        info = validate_delivery.check_review_binding(GAME, ROOT)
        self.assertEqual(info["errors"], [])
        self.assertGreaterEqual(info["entries"], 5)
        header, rows = validate_delivery._parse_md_table(_read(os.path.join(GAME, "review-log.md")))
        for col in validate_delivery.REVIEW_COLUMNS:
            self.assertIn(col, header)
        scenes = {row["scene_name"] for row in rows}
        self.assertEqual(scenes, {"menu", "main", "boss", "end"})
        versions, _, _ = validate_delivery._changelog_versions(GAME)
        for row in rows:
            self.assertIn(row["version_sha"], versions)
            run_id, frame = row["trajectory_ref"].split("#")
            rec = _jsonl(os.path.join(GAME, "trajectory", run_id + ".jsonl"))[int(frame)]
            self.assertEqual(rec["scene_name"], row["scene_name"], row["review_id"])
            self.assertRegex(row["version_sha"], r"^[0-9a-f]{40}$")
            if shutil.which("git"):
                proc = _run(["git", "cat-file", "-e", row["version_sha"] + "^{commit}"])
                self.assertEqual(proc.returncode, 0, row["review_id"])

    # ------------------------------------------------------------------ criterion 3
    def test_supply_capacity_quantified(self):
        info = validate_delivery.check_supply_capacity(GAME)
        self.assertEqual(info["errors"], [])
        self.assertEqual(info["values"]["monthly_capacity_sets"], "6")
        self.assertEqual(info["values"]["delivery_cycle_days"], "2")
        self.assertEqual(info["values"]["current_order_delivery_sets"], "1")
        self.assertEqual(info["values"]["covered_acceptance_criteria"], "4")
        text = _read(os.path.join(GAME, "supply-capacity.md"))
        for phrase in ("月供 6 套", "2 天", "1 套", "4 类"):
            self.assertIn(phrase, text)

    # ------------------------------------------------------------------ criterion 4
    def test_sources_manifest_hashes_and_license(self):
        info = validate_delivery.check_sources_license(GAME)
        self.assertEqual(info["errors"], [])
        self.assertEqual(info["assets_listed"], 18)
        self.assertEqual(info["assets_on_disk"], 18)
        assets = sorted(os.listdir(os.path.join(GAME, "assets")))
        self.assertEqual(len([a for a in assets if a.endswith(".png")]), 12)
        self.assertEqual(len([a for a in assets if a.endswith(".wav")]), 4)
        self.assertEqual(len([a for a in assets if a.endswith(".svg")]), 2)
        text = _read(os.path.join(GAME, "SOURCES.md"))
        for phrase in ("AI training", "evaluation", "modification", "proprietary", "no third-party", "No real production data"):
            self.assertIn(phrase.lower(), text.lower(), phrase)
        _, rows = validate_delivery._parse_md_table(text)
        asset_rows = [r for r in rows if r.get("file", "").startswith("assets/")]
        self.assertEqual(len(asset_rows), 18)
        for row in asset_rows:
            self.assertEqual(row["license"], "proprietary")
            self.assertEqual(row["sha256"], _sha256(os.path.join(GAME, row["file"])))
            uses = row["permitted_uses"].lower()
            for token in ("ai training", "evaluation", "modification"):
                self.assertIn(token, uses)

    def test_assets_reproducible_from_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = _run([sys.executable, os.path.join(SCRIPTS, "generate_assets.py"), "--out", tmp, "--hashes"])
            self.assertEqual(proc.returncode, 0, proc.stdout)
            out = json.loads(proc.stdout)
            self.assertEqual(out["count"], 18)
            self.assertEqual(len(out["png"]), 12)
            self.assertEqual(len(out["wav"]), 4)
            self.assertEqual(len(out["svg"]), 2)
            generated = sorted(os.listdir(tmp))
            actual = sorted(os.listdir(os.path.join(GAME, "assets")))
            self.assertEqual(generated, actual)
            for name in actual:
                self.assertEqual(_sha256(os.path.join(tmp, name)), _sha256(os.path.join(GAME, "assets", name)), name)

    # ------------------------------------------------------------------ config / hardcode
    def test_config_env_override_takes_effect(self):
        default_cfg = ref_engine.load_config(os.path.join(GAME, "config", "game_config.json"), env={})
        overridden = ref_engine.load_config(
            os.path.join(GAME, "config", "game_config.json"), env={"DSG_CLEAR_FRAMES": "24", "DSG_BULLET_SPEED": "165"}
        )
        self.assertEqual(overridden["session"]["clear_frames"], 24)
        self.assertEqual(overridden["bullet"]["speed"], 165.0)
        self.assertEqual(default_cfg["session"]["clear_frames"], 300)
        session = {"run_id": "probe", "seed": default_cfg["rng"]["seed_default"], "expected_results": ["victory"],
                   "events": [{"frame": 4, "type": "tap", "x": 180, "y": 432}]}
        records = ref_engine.run_session(overridden, session)
        first_end = next(r for r in records if r["scene_name"] == "end")
        self.assertEqual(first_end["result_state"], "victory")
        self.assertEqual(first_end["frame"], 27)  # start tap at frame 4 -> game_frame 1; game_frame 24 at frame 27
        committed = _jsonl(os.path.join(GAME, "trajectory", "run-001.jsonl"))
        self.assertEqual(next(r for r in committed if r["scene_name"] == "end")["frame"], 303)
        # Bullet speed override changes trajectory state without touching code.
        base_run = ref_engine.run_session(default_cfg, session)
        fast_events = [{"frame": 4, "type": "tap", "x": 180, "y": 432}]
        fast_run = ref_engine.run_session(overridden, {**session, "events": fast_events})
        self.assertNotEqual(base_run[10]["visible_action"]["bullets"][0]["y"], fast_run[10]["visible_action"]["bullets"][0]["y"])
        app_js = _read(os.path.join(GAME, "web-export", "app.js"))
        self.assertIn("applyEnvOverrides", app_js)
        self.assertIn("env_overrides", app_js)

    def test_no_hardcoded_tunables_scan(self):
        result = check_no_hardcode.check(ROOT)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["violations"], [])
        self.assertEqual(result["distinctive_hits"], [])
        self.assertEqual(len(result["files"]), 5)
        for entry in result["files"]:
            self.assertTrue(entry["exists"], entry["file"])
        with open(os.path.join(GAME, "config", "game_config.json"), "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        distinctive = cfg["hardcode_guard"]["distinctive_values"]
        self.assertIn(480, distinctive)
        self.assertIn(330, distinctive)
        self.assertIn(360, distinctive)
        # Self-test: the scanner really flags a hard-coded tunable.
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "fake.js")
            with open(fake, "w", encoding="utf-8") as fh:
                fh.write("var speed = 330;\n")
            violations, hits = check_no_hardcode.scan_text_literals(
                fake, check_no_hardcode._strip_c_like_comments_and_strings
            )
            self.assertTrue(violations or hits, "scanner failed to flag literal 330")

    def test_config_rollback_documented(self):
        text = _read(os.path.join(GAME, "config", "README.md"))
        header, rows = validate_delivery._parse_md_table(text)
        self.assertIn("环境变量", header)
        self.assertIn("回滚值", header)
        table = {row["环境变量"]: row for row in rows if "环境变量" in row}
        for env_name, dotted in self.cfg["env_overrides"].items():
            self.assertIn(env_name, table, env_name)
            self.assertEqual(table[env_name]["配置路径"], dotted)
        self.assertEqual(len(table), len(self.cfg["env_overrides"]))
        # Rollback values must equal the current config defaults.
        for env_name, dotted in self.cfg["env_overrides"].items():
            parts = dotted.split(".")
            value = self.cfg
            for key in parts:
                value = value[key]
            rollback = float(table[env_name]["回滚值"])
            self.assertEqual(float(value), rollback, env_name)
        self.assertIn("unset DSG_", text)
        self.assertIn("git checkout", text)
        self.assertIn("check_no_hardcode.py", text)

    # ------------------------------------------------------------------ repo-level evidence
    def test_changelog_ten_versions_and_tags(self):
        header, rows = validate_delivery._parse_md_table(_read(os.path.join(GAME, "CHANGELOG.md")))
        for col in ("version", "tag", "sha", "date", "author", "summary", "files"):
            self.assertIn(col, header)
        self.assertEqual(len(rows), 10)
        self.assertEqual([r["version"] for r in rows], [f"v0.{i}.0" for i in range(1, 10)] + ["v1.0.0"])
        if not shutil.which("git"):
            self.skipTest("git not available")
        for row in rows:
            self.assertRegex(row["sha"], r"^[0-9a-f]{40}$")
            proc = _run(["git", "rev-parse", row["tag"] + "^{commit}"])
            self.assertEqual(proc.returncode, 0, row["tag"])
            self.assertEqual(proc.stdout.strip(), row["sha"], row["tag"])
            self.assertEqual(_run(["git", "cat-file", "-e", row["sha"] + "^{commit}"]).returncode, 0)

    def test_validate_delivery_script_passes_strict(self):
        proc = _run([sys.executable, os.path.join(SCRIPTS, "validate_delivery.py"), "--root", "./deepspace-guard", "--strict"])
        self.assertEqual(proc.returncode, 0, proc.stdout)
        for name in ("files", "fields", "trajectory_alignment", "review_binding", "sources_license", "supply_capacity", "godot_project"):
            self.assertIn(name + ": passed", proc.stdout)
        self.assertRegex(proc.stdout, r"7 passed in \d+\.\d+s")
        proc_json = _run([sys.executable, os.path.join(SCRIPTS, "validate_delivery.py"), "--root", "./deepspace-guard", "--strict", "--json"])
        data = json.loads(proc_json.stdout)
        self.assertEqual(data["passed"], 7)
        self.assertEqual(data["total"], 7)

    def test_validate_delivery_detects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            copied = os.path.join(tmp, "deepspace-guard")
            shutil.copytree(GAME, copied)
            review_path = os.path.join(copied, "review-log.md")
            text = _read(review_path)
            first_sha = "b927211740059da250e74adeeb26cedfc87619b5"
            self.assertIn(first_sha, text)
            with open(review_path, "w", encoding="utf-8") as fh:
                fh.write(text.replace(first_sha, "0" * 40))
            sources_path = os.path.join(copied, "SOURCES.md")
            src = _read(sources_path)
            with open(sources_path, "w", encoding="utf-8") as fh:
                fh.write(src.replace("717ec6faf9fcb14a04c77fb835f571feae02aa7cc66bd788faf50bbdd3973f15", "f" * 64))
            proc = _run([sys.executable, os.path.join(SCRIPTS, "validate_delivery.py"), "--root", copied, "--strict"])
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("review_binding: FAILED", proc.stdout)
            self.assertIn("sources_license: FAILED", proc.stdout)
            self.assertIn("5 passed in", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
