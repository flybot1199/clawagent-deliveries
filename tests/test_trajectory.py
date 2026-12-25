"""Trajectory checks: schema, 33 ms alignment, MP4 frames, replay."""

from __future__ import annotations

import hashlib
import json
import unittest

from tests._support import PROJECT_ROOT, REPO_ROOT, TRAJECTORY_DIR, git_commit_exists

from engine.config import load_config
from engine.mp4_meta import read_mp4_meta
from engine.png import png_info
from engine.replay import config_from_dict, replay_events, replay_stats
from engine.replay_trace import check_alignment, check_schema, read_jsonl

MANIFEST = json.loads((TRAJECTORY_DIR / "manifest.json").read_text(encoding="utf-8"))
EVENTS = read_jsonl(TRAJECTORY_DIR / "events.jsonl")
TIMEOUT_EVENTS = read_jsonl(TRAJECTORY_DIR / "events-timeout.jsonl")


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrajectorySchemaTests(unittest.TestCase):
    def test_manifest_matches_files(self):
        current = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
        self.assertEqual(MANIFEST["config_sha256"], current.fingerprint())
        self.assertEqual(MANIFEST["config"], current.to_dict())
        self.assertTrue(git_commit_exists(MANIFEST["engine_version"]))
        self.assertEqual(MANIFEST["primary_run"], "run-001")
        run = MANIFEST["runs"]["run-001"]
        self.assertFalse(run["events"]["schema_ok"] is False)
        self.assertTrue(run["events"]["schema_ok"])
        self.assertEqual(run["events"]["schema_errors"], [])
        self.assertEqual(_sha256(TRAJECTORY_DIR / run["events"]["path"]), run["events"]["sha256"])
        self.assertEqual(_sha256(TRAJECTORY_DIR / run["inputs"]["path"]), run["inputs"]["sha256"])
        self.assertEqual(_sha256(TRAJECTORY_DIR / run["video"]["path"]), run["video"]["sha256"])
        self.assertEqual(run["frames"]["count"], 87)
        self.assertEqual(run["frame_count"], 87)
        timeout_run = MANIFEST["runs"]["run-002-timeout"]
        self.assertEqual(_sha256(TRAJECTORY_DIR / timeout_run["events"]["path"]), timeout_run["events"]["sha256"])
        self.assertEqual(_sha256(TRAJECTORY_DIR / timeout_run["video"]["path"]), timeout_run["video"]["sha256"])
        self.assertEqual(timeout_run["frame_count"], 308)

    def test_events_jsonl_schema_and_no_nulls(self):
        schema = check_schema(EVENTS)
        self.assertTrue(schema["ok"], schema["errors"])
        self.assertEqual(schema["count"], 87)
        self.assertEqual(schema["terminal_frame"], 80)
        self.assertEqual(EVENTS[0]["result_state"], "playing")
        self.assertEqual(EVENTS[0]["visible_action"], "level_start")
        self.assertEqual(EVENTS[80]["result_state"], "win")
        self.assertEqual(EVENTS[80]["elapsed_ms"], 3666.667)
        self.assertEqual(EVENTS[80]["slot"], 5)
        self.assertEqual(EVENTS[80]["bridge"], [1, 2, 3, 0, 2])
        self.assertEqual(EVENTS[80]["penalty_ms"], 1000)
        # required three elements present and non-null on every frame
        for event in EVENTS:
            for field in ("frame", "t_ms", "input", "visible_action", "result_state"):
                self.assertIn(field, event)
                self.assertIsNotNone(event[field], f"frame {event.get('frame')} field {field}")
            self.assertIsInstance(event["input"], list)
            self.assertIsInstance(event["visible_action"], str)
            self.assertTrue(event["visible_action"])
            self.assertIn(event["result_state"], ("playing", "win", "fail"))
        actions = " ".join(event["visible_action"] for event in EVENTS)
        for expected in ("plank_rejected", "pick_invalid:index=9:reason=out_of_range", "plank_placed", "bank_reached", "input_frozen"):
            self.assertIn(expected, actions)
        # post-win frames are frozen, keep timecode, ignore input
        for event in EVENTS[81:]:
            self.assertEqual(event["result_state"], "win")
            self.assertTrue(event["frozen"])
            self.assertEqual(event["input"], ["pick:0"])
            self.assertEqual(event["visible_action"], "input_frozen:attempted=pick:0")
            self.assertAlmostEqual(event["frame"] * 1000.0 / 30.0, event["t_ms"], places=3)
            self.assertEqual(event["elapsed_ms"], EVENTS[80]["elapsed_ms"])
            self.assertEqual(event["bridge"], EVENTS[80]["bridge"])
        self.assertEqual([event["frame"] for event in EVENTS], list(range(87)))

    def test_timeout_events_schema_and_boundary(self):
        schema = check_schema(TIMEOUT_EVENTS)
        self.assertTrue(schema["ok"], schema["errors"])
        self.assertEqual(schema["count"], 308)
        self.assertEqual(schema["terminal_frame"], 301)
        at_limit = TIMEOUT_EVENTS[300]
        past_limit = TIMEOUT_EVENTS[301]
        self.assertEqual(at_limit["elapsed_ms"], 10000.0)
        self.assertEqual(at_limit["result_state"], "playing")
        self.assertGreater(past_limit["elapsed_ms"], 10000.0)
        self.assertEqual(past_limit["elapsed_ms"], 10033.333)
        self.assertEqual(past_limit["result_state"], "fail")
        self.assertTrue(past_limit["visible_action"].startswith("timeout:frame=301"))
        for event in TIMEOUT_EVENTS[302:]:
            self.assertTrue(event["frozen"])
            self.assertEqual(event["result_state"], "fail")
            self.assertEqual(event["input"], ["pick:0"])
            self.assertEqual(event["visible_action"], "input_frozen:attempted=pick:0")
            self.assertEqual(event["elapsed_ms"], 10033.333)
        tide_frames = [event["frame"] for event in TIMEOUT_EVENTS if event["visible_action"].startswith("tide_swapped")]
        self.assertEqual(tide_frames, [60, 120, 180, 240, 300])

    def test_first_50_and_all_frames_align_within_33ms(self):
        for name, events in (("run-001", EVENTS), ("run-002-timeout", TIMEOUT_EVENTS)):
            alignment = check_alignment(events, 30)
            self.assertTrue(alignment["ok"], alignment["errors"])
            self.assertEqual(alignment["first_n"], 50)
            self.assertEqual(alignment["first_n_max_error_ms"], 0.0003, name)
            self.assertEqual(alignment["max_error_ms"], 0.0003, name)
            self.assertLessEqual(alignment["first_n_max_error_ms"], 33.0)
            self.assertLessEqual(alignment["max_error_ms"], 33.0)
            self.assertLess(alignment["max_error_ms"], 0.001)

    def test_mp4_video_matches_events(self):
        for name, events, video_file in (
            ("run-001", EVENTS, "run-001.mp4"),
            ("run-002-timeout", TIMEOUT_EVENTS, "run-002-timeout.mp4"),
        ):
            meta = read_mp4_meta(TRAJECTORY_DIR / video_file)
            video = meta["video"]
            self.assertEqual(video["codec"], "avc1", name)
            self.assertEqual((video["width"], video["height"]), (320, 180), name)
            self.assertEqual(video["fps"], 30.0, name)
            self.assertEqual(video["sample_count"], len(events), name)
            expected_ms = len(events) * 1000.0 / 30.0
            self.assertLessEqual(abs(video["duration_ms"] - expected_ms), 0.5, name)
            self.assertLessEqual(abs(meta["movie_duration_ms"] - expected_ms), 1.0, name)
            self.assertTrue(meta["has_mdat"], name)
            self.assertEqual(meta["major_brand"], "isom", name)
            self.assertGreater(meta["mdat_bytes"], 0, name)
            self.assertEqual(video["sample_deltas"], [512], name)  # 15360/512 = 30 fps
        self.assertEqual(read_mp4_meta(TRAJECTORY_DIR / "run-001.mp4")["video"]["duration_ms"], 2900.0)
        self.assertEqual(read_mp4_meta(TRAJECTORY_DIR / "run-002-timeout.mp4")["video"]["duration_ms"], 10266.667)

    def test_frames_png_count_matches_events(self):
        frames_dir = TRAJECTORY_DIR / "frames"
        files = sorted(frames_dir.glob("frame_*.png"))
        self.assertEqual(len(files), len(EVENTS))
        self.assertEqual(files[0].name, "frame_0000.png")
        self.assertEqual(files[-1].name, "frame_0086.png")
        for index in (0, 4, 19, 37, 60, 80, 81, 86):
            info = png_info(frames_dir / f"frame_{index:04d}.png")
            self.assertEqual((info["width"], info["height"]), (320, 180))
            self.assertEqual(EVENTS[index]["frame"], index)

    def test_replay_reproduces_every_frame(self):
        config = config_from_dict(MANIFEST["config"])
        for name, events in (("run-001", EVENTS), ("run-002-timeout", TIMEOUT_EVENTS)):
            result = replay_events(events, config)
            self.assertTrue(result["ok"], result["errors"][:5])
            self.assertEqual(result["errors"], [], name)
            self.assertEqual(result["compared"], len(events), name)

    def test_replay_stats_error_rate_zero(self):
        config = config_from_dict(MANIFEST["config"])
        stats = replay_stats(EVENTS, config)
        self.assertTrue(stats["ok"], stats["errors"][:5])
        self.assertEqual(stats["rounds"], 3)
        self.assertEqual(stats["compared_frames"], 87)
        self.assertEqual(stats["mismatched_frames"], 0)
        self.assertEqual(stats["error_rate"], 0.0)
        self.assertGreater(stats["median_total_ms"], 0.0)
        self.assertGreater(stats["p95_per_frame_ms"], 0.0)


if __name__ == "__main__":
    unittest.main()
