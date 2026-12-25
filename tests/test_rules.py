"""Rules engine: PickPlank, timing, win/fail boundaries, tide, freeze."""

from __future__ import annotations

import unittest

from tests._support import PROJECT_ROOT

from engine.config import load_config, load_planks
from engine.level import (
    PickPlank,
    create_level,
    pick_plank,
    valid_display_index,
)
from engine.rules import RunLevel, initial_snapshot, on_frame

CFG = load_config(PROJECT_ROOT / "config" / "game.json", environ={})
PLANKS = load_planks(PROJECT_ROOT / "config" / "planks.json")


def _fresh(seed: int = 7632):
    return create_level(CFG, PLANKS, seed)


def _wrong_index(state) -> int:
    valid = valid_display_index(state)
    return next(i for i in range(state.cfg.plank_options) if i != valid)


def _advance_to_next_select(state, max_frames: int = 100) -> dict:
    for _ in range(max_frames):
        event = on_frame(state, [])
        if state.phase == "select":
            return event
    raise AssertionError("did not reach next gap")


class RulesTests(unittest.TestCase):
    def test_run_level_is_deterministic_for_same_seed(self):
        first = RunLevel(seed=7632, config_path=str(PROJECT_ROOT / "config" / "game.json"))
        second = RunLevel(seed=7632, config_path=str(PROJECT_ROOT / "config" / "game.json"))
        other = RunLevel(seed=1, config_path=str(PROJECT_ROOT / "config" / "game.json"))
        self.assertEqual(first.plan.gap_types, second.plan.gap_types)
        self.assertEqual(first.plan.initial_orders, second.plan.initial_orders)
        self.assertEqual(first.plan.gap_types, (1, 2, 3, 0, 2))
        self.assertEqual(first.plan.initial_orders[0], (2, 3, 1, 0))
        self.assertNotEqual(first.plan.gap_types, other.plan.gap_types)
        first_events = [initial_snapshot(first)] + [on_frame(first, []) for _ in range(30)]
        second_events = [initial_snapshot(second)] + [on_frame(second, []) for _ in range(30)]
        self.assertEqual(first_events, second_events)

    def test_hard_config_has_unique_valid_plank_per_gap(self):
        state = _fresh()
        self.assertEqual(len(state.plan.gap_types), CFG.gap_count)
        for gap, required_id in enumerate(state.plan.gap_types):
            required_key = PLANKS["planks"][required_id]["key"]
            req = PLANKS["gap_requirements"][required_key]
            fits = []
            for display_index, plank_id in enumerate(state.orders[gap]):
                plank = PLANKS["planks"][plank_id]
                if req["span_min_m"] <= plank["span_m"] <= req["span_max_m"] and plank["load_kg"] >= req["load_min_kg"]:
                    fits.append(display_index)
            self.assertEqual(len(fits), 1, f"gap {gap} must have exactly one valid display index")
            self.assertEqual(state.orders[gap][fits[0]], required_id)
        self.assertIsNotNone(valid_display_index(state))

    def test_pick_plank_accepts_valid_indices_0_to_3(self):
        state = _fresh()
        index = valid_display_index(state)
        self.assertIn(index, (0, 1, 2, 3))
        self.assertIs(PickPlank, pick_plank)
        self.assertTrue(PickPlank(state, index))
        self.assertEqual(state.bridge[0], state.plan.gap_types[0])
        self.assertEqual(state.phase, "walking")
        self.assertFalse(state.available[0][index])
        self.assertEqual(state.last_action["type"], "plank_placed")
        self.assertEqual(state.penalty_ms, 0)

    def test_pick_plank_rejects_out_of_range(self):
        state = _fresh()
        expected_penalty = 0
        for bad_index in (-1, 4, 5, 999):
            before_bridge = list(state.bridge)
            result = pick_plank(state, bad_index)
            expected_penalty += CFG.invalid_pick_penalty_ms
            self.assertFalse(result, f"index {bad_index} must be rejected")
            self.assertEqual(state.bridge, before_bridge)
            self.assertEqual(state.penalty_ms, expected_penalty)
            self.assertEqual(state.last_action["type"], "pick_invalid")
            self.assertEqual(state.last_action["reason"], "out_of_range")
            self.assertEqual(state.phase, "select")
        # bool and non-int are rejected without exception
        self.assertFalse(pick_plank(state, True))
        self.assertFalse(pick_plank(state, "2"))
        self.assertEqual(state.penalty_ms, expected_penalty + 2 * CFG.invalid_pick_penalty_ms)

    def test_pick_plank_rejects_unavailable_plank(self):
        state = _fresh()
        wrong = _wrong_index(state)
        self.assertFalse(pick_plank(state, wrong))
        self.assertEqual(state.penalty_ms, CFG.wrong_pick_penalty_ms)
        self.assertFalse(state.available[0][wrong])
        self.assertIsNone(state.bridge[0])
        self.assertEqual(state.last_action["type"], "plank_rejected")
        # picking the already-used index is an invalid pick
        self.assertFalse(pick_plank(state, wrong))
        self.assertEqual(state.penalty_ms, CFG.wrong_pick_penalty_ms + CFG.invalid_pick_penalty_ms)
        self.assertEqual(state.last_action["type"], "pick_invalid")
        self.assertEqual(state.last_action["reason"], "unavailable")

    def test_wrong_plank_applies_stun_penalty(self):
        state = _fresh()
        wrong = _wrong_index(state)
        event = on_frame(state, [f"pick:{wrong}"])
        self.assertEqual(event["result_state"], "playing")
        self.assertEqual(event["frame"], 1)
        self.assertEqual(event["penalty_ms"], CFG.wrong_pick_penalty_ms)
        self.assertAlmostEqual(event["elapsed_ms"], 1000.0 / CFG.fps + CFG.wrong_pick_penalty_ms, places=3)
        self.assertEqual(event["remaining_ms"], round(CFG.time_limit_ms - 1000.0 / CFG.fps - CFG.wrong_pick_penalty_ms, 3))
        self.assertTrue(event["visible_action"].startswith("plank_rejected:gap=0"))
        self.assertIn(f"penalty_ms={CFG.wrong_pick_penalty_ms}", event["visible_action"])

    def test_correct_plank_advances_bridge_slot(self):
        state = _fresh()
        index = valid_display_index(state)
        placed = on_frame(state, [f"pick:{index}"])
        self.assertTrue(placed["visible_action"].startswith("plank_placed:gap=0"))
        self.assertEqual(state.phase, "walking")
        self.assertIsNone(state.bridge[1])
        # placed at frame 1 (33.333 ms); walk_end = 33.333 + 350 = 383.333 ms;
        # frame 11 = 366.667 ms (still walking), frame 12 = 400.0 ms (arrived)
        for frame in range(2, 12):
            event = on_frame(state, [])
            self.assertEqual(event["slot"], 0)
            self.assertTrue(event["visible_action"].startswith("walking:gap=0"))
            self.assertEqual(frame, event["frame"])
        arrived = on_frame(state, [])  # frame 12
        self.assertEqual(arrived["frame"], 12)
        self.assertEqual(arrived["slot"], 1)
        self.assertEqual(state.phase, "select")
        self.assertEqual(arrived["visible_action"], "arrived_next_gap:gap=1")
        self.assertEqual(state.bridge[0], state.plan.gap_types[0])
        self.assertEqual(state.penalty_ms, 0)
        # picking while walking is blocked and does not mutate the bridge
        state2 = _fresh()
        on_frame(state2, [f"pick:{valid_display_index(state2)}"])  # frame 1 -> walking
        blocked = on_frame(state2, ["pick:0"])
        self.assertTrue(blocked["visible_action"].startswith("pick_blocked:index=0:reason=walking"))
        self.assertEqual(blocked["slot"], 0)
        self.assertEqual(state2.penalty_ms, 0)

    def test_fail_when_elapsed_exceeds_time_limit(self):
        state = _fresh()
        for frame in range(1, 300):
            event = on_frame(state, [])
            self.assertEqual(event["result_state"], "playing")
        at_limit = on_frame(state, [])  # frame 300 = 10000.0 ms exactly -> still playing
        self.assertEqual(at_limit["frame"], 300)
        self.assertEqual(at_limit["elapsed_ms"], 10000.0)
        self.assertEqual(at_limit["result_state"], "playing")
        past_limit = on_frame(state, [])  # frame 301 = 10033.333 ms > 10000 -> fail
        self.assertEqual(past_limit["frame"], 301)
        self.assertAlmostEqual(past_limit["elapsed_ms"], 10033.333, places=3)
        self.assertGreater(past_limit["elapsed_ms"], CFG.time_limit_ms)
        self.assertEqual(past_limit["result_state"], "fail")
        self.assertEqual(past_limit["remaining_ms"], 0.0)
        self.assertTrue(past_limit["visible_action"].startswith("timeout:frame=301"))

    def test_input_frozen_after_fail(self):
        state = _fresh()
        for _ in range(301):
            failed = on_frame(state, [])
        self.assertEqual(failed["result_state"], "fail")
        snapshot_before = dict(failed)
        frozen = on_frame(state, ["pick:0"])
        self.assertEqual(frozen["frame"], 302)
        self.assertEqual(frozen["result_state"], "fail")
        self.assertTrue(frozen["frozen"])
        self.assertEqual(frozen["input"], ["pick:0"])
        self.assertEqual(frozen["visible_action"], "input_frozen:attempted=pick:0")
        self.assertEqual(frozen["elapsed_ms"], snapshot_before["elapsed_ms"])
        self.assertEqual(frozen["remaining_ms"], 0.0)
        self.assertEqual(frozen["slot"], snapshot_before["slot"])
        self.assertEqual(frozen["penalty_ms"], snapshot_before["penalty_ms"])
        self.assertEqual(frozen["bridge"], snapshot_before["bridge"])
        self.assertEqual(state.penalty_ms, 0)
        self.assertEqual(state.bridge, [None] * CFG.gap_count)
        # direct API is frozen too
        self.assertFalse(pick_plank(state, 0))
        self.assertEqual(state.penalty_ms, 0)
        self.assertEqual(state.bridge, [None] * CFG.gap_count)
        # further frames stay frozen and keep advancing only the frame counter
        again = on_frame(state, [])
        self.assertEqual(again["frame"], 303)
        self.assertTrue(again["frozen"])
        self.assertEqual(again["visible_action"], "frozen_idle")

    def test_win_when_five_slots_filled_and_character_reaches_bank(self):
        state = _fresh()
        win = None
        for _ in range(400):
            index = valid_display_index(state)
            event = on_frame(state, [f"pick:{index}"] if index is not None else [])
            if event["result_state"] == "win":
                win = event
                break
        self.assertIsNotNone(win)
        self.assertEqual(win["slot"], CFG.gap_count)
        self.assertEqual(len(win["bridge"]), CFG.gap_count)
        self.assertTrue(all(isinstance(item, int) for item in win["bridge"]))
        self.assertEqual(tuple(win["bridge"]), state.plan.gap_types)
        self.assertLessEqual(win["elapsed_ms"], CFG.time_limit_ms)
        self.assertTrue(win["visible_action"].startswith("bank_reached:frame="))
        self.assertEqual(win["penalty_ms"], 0)
        post = on_frame(state, ["pick:0"])
        self.assertTrue(post["frozen"])
        self.assertEqual(post["result_state"], "win")
        self.assertEqual(post["visible_action"], "input_frozen:attempted=pick:0")

    def test_tide_swaps_only_available_planks_and_keeps_unique_solution(self):
        state = _fresh()
        before = [list(order) for order in state.orders]
        for _ in range(60):
            event = on_frame(state, [])
        self.assertEqual(event["frame"], 60)
        self.assertTrue(event["visible_action"].startswith("tide_swapped:gap=0"))
        self.assertNotEqual(state.orders[0], before[0])
        self.assertEqual(sorted(state.orders[0]), sorted(before[0]))
        self.assertTrue(all(state.available[0]))
        self.assertIsNotNone(valid_display_index(state))

        # tide after a wrong pick must not swap/revive unavailable planks
        state2 = _fresh()
        wrong = _wrong_index(state2)
        on_frame(state2, [f"pick:{wrong}"])
        for _ in range(59):
            event = on_frame(state2, [])
        self.assertEqual(event["frame"], 60)
        self.assertTrue(event["visible_action"].startswith("tide_swapped:gap=0"))
        self.assertFalse(state2.available[0][wrong])
        self.assertIsNotNone(valid_display_index(state2))
        self.assertEqual(sorted(state2.orders[0]), [0, 1, 2, 3])

    def test_invalid_input_action_is_visible(self):
        state = _fresh()
        event = on_frame(state, ["dance:1"])
        self.assertEqual(event["result_state"], "playing")
        self.assertEqual(event["visible_action"], "input_unknown:raw=dance:1")
        self.assertEqual(event["frame"], 1)


if __name__ == "__main__":
    unittest.main()
