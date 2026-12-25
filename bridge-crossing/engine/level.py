"""Level construction and plank picking for the timed bridge crossing.

Gameplay summary (hard difficulty):
  * The bridge has ``gap_count`` gaps.  Each gap has ``plank_options`` candidate
    planks shown at display indices 0..3; exactly one plank satisfies the gap's
    span window and load requirement.
  * ``pick_plank(state, n)`` validates the index range and availability, and on
    a correct pick records the plank in the bridge array.
  * A wrong pick costs ``wrong_pick_penalty_ms``; an invalid pick costs
    ``invalid_pick_penalty_ms``; walking after a placement takes ``walk_ms``.
  * Every ``tide_period_frames`` frames during selection, two still-available
    planks swap display indices (never the used/unavailable ones), so the
    player has to re-read the board.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from engine.config import GameConfig, requirement_for_plank
from engine.rng import SplitMix64, TIDE_SEED_SALT

MAX_ROUND_DECIMALS = 3


def round3(value: float) -> float:
    return round(value, MAX_ROUND_DECIMALS)


@dataclass(frozen=True)
class LevelPlan:
    seed: int
    gap_types: tuple[int, ...]
    initial_orders: tuple[tuple[int, ...], ...]
    tide_period_frames: int
    tide_seed: int


@dataclass
class LevelState:
    cfg: GameConfig
    planks_data: dict[str, Any]
    plan: LevelPlan
    slot: int = 0
    bridge: list[int | None] = field(default_factory=list)
    orders: list[list[int]] = field(default_factory=list)
    available: list[list[bool]] = field(default_factory=list)
    phase: str = "select"
    walk_end_ms: float = 0.0
    penalty_ms: int = 0
    frame: int = 0
    elapsed_ms: float = 0.0
    last_action: dict[str, Any] = field(default_factory=dict)
    tide_rng: SplitMix64 | None = field(default=None, repr=False)

    @property
    def result_state(self) -> str:
        return self.phase if self.phase in ("win", "fail") else "playing"

    def plank_key(self, plank_id: int) -> str:
        return self.planks_data["planks"][plank_id]["key"]

    def plank_name(self, plank_id: int) -> str:
        return self.planks_data["planks"][plank_id]["name"]


def build_plan(cfg: GameConfig, planks_data: dict[str, Any], seed: int) -> LevelPlan:
    plank_count = len(planks_data["planks"])
    rng = SplitMix64(seed)
    base = list(range(plank_count))
    rng.shuffle(base)
    gap_types = base[: cfg.gap_count]
    while len(gap_types) < cfg.gap_count:
        gap_types.append(rng.randbelow(plank_count))

    initial_orders: list[tuple[int, ...]] = []
    for _ in range(cfg.gap_count):
        order = list(range(plank_count))
        rng.shuffle(order)
        initial_orders.append(tuple(order))

    tide_period_frames = max(1, round(cfg.tide_period_ms * cfg.fps / 1000))
    return LevelPlan(
        seed=seed,
        gap_types=tuple(gap_types),
        initial_orders=tuple(initial_orders),
        tide_period_frames=tide_period_frames,
        tide_seed=(seed ^ TIDE_SEED_SALT) & ((1 << 64) - 1),
    )


def create_level(cfg: GameConfig, planks_data: dict[str, Any], seed: int) -> LevelState:
    plan = build_plan(cfg, planks_data, seed)
    state = LevelState(cfg=cfg, planks_data=planks_data, plan=plan)
    state.bridge = [None] * cfg.gap_count
    state.orders = [list(order) for order in plan.initial_orders]
    state.available = [[True] * cfg.plank_options for _ in range(cfg.gap_count)]
    state.tide_rng = SplitMix64(plan.tide_seed)
    state.last_action = {"type": "level_start", "frame": 0}
    return state


def _reject(state: LevelState, payload: dict[str, Any]) -> bool:
    state.last_action = payload
    return False


def pick_plank(state: LevelState, n: int) -> bool:
    """Pick the plank shown at display index ``n`` for the current gap.

    Returns True only when ``n`` is an in-range, still-available plank that
    satisfies the current gap requirement (and the bridge array is updated).
    Invalid picks never mutate ``bridge``; while selecting they add
    ``invalid_pick_penalty_ms``; once the level is terminal all input is
    frozen.
    """
    cfg = state.cfg
    if state.phase in ("win", "fail"):
        return _reject(
            state,
            {
                "type": "input_frozen",
                "attempted": [f"pick:{n}"],
                "frame": state.frame,
            },
        )
    if isinstance(n, bool) or not isinstance(n, int):
        if state.phase == "select":
            state.penalty_ms += cfg.invalid_pick_penalty_ms
        return _reject(
            state,
            {
                "type": "pick_invalid",
                "index": str(n),
                "reason": "not_an_int",
                "penalty_ms": cfg.invalid_pick_penalty_ms,
                "frame": state.frame,
            },
        )
    if n < 0 or n >= cfg.plank_options:
        if state.phase == "select":
            state.penalty_ms += cfg.invalid_pick_penalty_ms
            return _reject(
                state,
                {
                    "type": "pick_invalid",
                    "index": n,
                    "reason": "out_of_range",
                    "gap": state.slot,
                    "penalty_ms": cfg.invalid_pick_penalty_ms,
                    "frame": state.frame,
                },
            )
        return _reject(
            state,
            {"type": "pick_blocked", "index": n, "reason": "walking", "frame": state.frame},
        )
    if state.phase == "walking":
        return _reject(
            state,
            {"type": "pick_blocked", "index": n, "reason": "walking", "frame": state.frame},
        )

    gap = state.slot
    row_orders = state.orders[gap]
    row_available = state.available[gap]

    if not row_available[n]:
        state.penalty_ms += cfg.invalid_pick_penalty_ms
        return _reject(
            state,
            {
                "type": "pick_invalid",
                "index": n,
                "reason": "unavailable",
                "gap": gap,
                "penalty_ms": cfg.invalid_pick_penalty_ms,
                "frame": state.frame,
            },
        )

    plank_id = row_orders[n]
    row_available[n] = False
    if plank_id == state.plan.gap_types[gap]:
        state.bridge[gap] = plank_id
        state.phase = "walking"
        state.walk_end_ms = state.elapsed_ms + cfg.walk_ms
        state.last_action = {
            "type": "plank_placed",
            "index": n,
            "gap": gap,
            "plank": state.plank_key(plank_id),
            "frame": state.frame,
        }
        return True

    state.penalty_ms += cfg.wrong_pick_penalty_ms
    state.last_action = {
        "type": "plank_rejected",
        "index": n,
        "gap": gap,
        "plank": state.plank_key(plank_id),
        "penalty_ms": cfg.wrong_pick_penalty_ms,
        "frame": state.frame,
    }
    return False


# CamelCase alias from the delivery bid (order 16644).
PickPlank = pick_plank


def valid_display_index(state: LevelState) -> int | None:
    """Display index of the unique valid plank for the current gap, if selecting."""
    if state.phase != "select":
        return None
    gap = state.slot
    required = state.plan.gap_types[gap]
    for index, plank_id in enumerate(state.orders[gap]):
        if state.available[gap][index] and plank_id == required:
            return index
    return None


def gap_requirement(state: LevelState) -> dict[str, Any]:
    safe_slot = min(state.slot, state.cfg.gap_count - 1)
    plank_id = state.plan.gap_types[safe_slot]
    return requirement_for_plank(state.planks_data, state.plank_key(plank_id))
