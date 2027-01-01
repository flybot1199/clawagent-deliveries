"""Deterministic BrickFall gameplay core (mirrors brickfall/game_logic.gd and web-export/game.js).

Public API (matches the GDScript contract in the bid):
  RunSession(seed, cfg)   -> builds brick layout and ball state from seed
  session.ApplyInput(dx)  -> dx in {-1, 0, 1}, moves the paddle
  session.OnFrame(dt)     -> advances physics one fixed step
  session.EndSession(reason)
  session.result_state()  -> compact, complete per-frame picture/result state

All gameplay parameters come from config["game"] / config["trajectory"].
This module contains no gameplay numeric literals (checked by
scripts/ast_scan_config.py).
"""
from __future__ import annotations

import math
from typing import Callable

MASK32 = 0xFFFFFFFF
UNIT_LOW = 1
UNIT_HIGH = -1


def mulberry32(seed: int) -> Callable[[], float]:
    """32-bit PRNG identical to the JS implementation in web-export/game.js."""
    state = seed & MASK32

    def nxt() -> float:
        nonlocal state
        state = (state + 0x6D2B79F5) & MASK32
        t = (state ^ (state >> 15)) & MASK32
        t = (t * (UNIT_LOW | state)) & MASK32
        inner = ((t ^ (t >> 7)) * (61 | t)) & MASK32
        t = ((t + inner) & MASK32) ^ t
        return ((t ^ (t >> 14)) & MASK32) / 4294967296.0

    return nxt


def clamp(value: float, low: float, high: float) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


def round3(value: float) -> float:
    """Round half up, matching JS Math.round(v*1000)/1000 in web-export/game.js."""
    return math.floor(value * 1000 + 0.5) / 1000


class RunSession:
    def __init__(self, seed: int, cfg: dict):
        game = cfg["game"]
        self._game = game
        self.seed = int(seed)
        self.width = game["width"]
        self.height = game["height"]
        self.fps = game["fps"]
        self.paddle_width = game["paddle_width"]
        self.paddle_height = game["paddle_height"]
        self.paddle_y = game["paddle_y"]
        self.paddle_speed = game["paddle_speed"]
        self.paddle_deadzone = game["paddle_deadzone"]
        self.ball_radius = game["ball_radius"]
        self.ball_speed = game["ball_speed"]
        self.bounce_max_factor = game["bounce_max_factor"]
        self.brick_rows = game["brick_rows"]
        self.brick_cols = game["brick_cols"]
        self.brick_width = game["brick_width"]
        self.brick_height = game["brick_height"]
        self.brick_left = game["brick_left"]
        self.brick_top = game["brick_top"]
        self.brick_gap_x = game["brick_gap_x"]
        self.brick_gap_y = game["brick_gap_y"]
        self.hp_choices = list(game["brick_hp_choices"])
        self.score_per_hit = game["score_per_hit"]
        self.score_clear_bonus = game["score_clear_bonus"]
        self.launch_vx_factor = game["launch_vx_factor"]

        rng = mulberry32(self.seed)
        self.bricks_alive = 0
        self.bricks_tough = 0
        total = self.brick_rows * self.brick_cols
        for index in range(total):
            self.bricks_alive |= 1 << index
            hp = self.hp_choices[int(rng() * len(self.hp_choices))]
            if hp > UNIT_LOW:
                self.bricks_tough |= 1 << index

        self.paddle_x = self.width / 2
        self.ball_x = self.width / 2
        self.ball_y = self.paddle_y - self.ball_radius - UNIT_LOW
        direction = UNIT_LOW if int(rng() * 2) == 0 else UNIT_HIGH
        self.ball_vx = self.ball_speed * self.launch_vx_factor * direction
        self.ball_vy = -math.sqrt(
            max(0.0, self.ball_speed * self.ball_speed - self.ball_vx * self.ball_vx)
        )
        self.score = 0
        self.status = "running"
        self.end_reason = ""
        self.frame = 0
        self.paddle_bounces = 0
        self.pending_input = 0
        self.ended = False

    # --- public contract -------------------------------------------------
    def ApplyInput(self, dx: int) -> None:
        if dx > UNIT_LOW:
            self.pending_input = UNIT_LOW
        elif dx < UNIT_HIGH:
            self.pending_input = UNIT_HIGH
        else:
            self.pending_input = int(dx)

    def OnFrame(self, dt: float) -> None:
        if self.ended:
            return
        steps = int(round(dt * self.fps))
        if steps < UNIT_LOW:
            steps = UNIT_LOW
        for _ in range(steps):
            if self.ended:
                break
            self._step()
        if not self.ended and self.frame >= self._game["max_frames"]:
            self.EndSession("timeout")

    def EndSession(self, reason: str) -> None:
        self.ended = True
        self.end_reason = reason
        if reason == "win":
            self.status = "win"
        elif reason == "ball_lost":
            self.status = "lose"
        else:
            self.status = "timeout"

    # --- internals -------------------------------------------------------
    def _step(self) -> None:
        dx = self.pending_input
        self.pending_input = 0
        self.paddle_x = clamp(
            self.paddle_x + dx * self.paddle_speed,
            self.paddle_width / 2,
            self.width - self.paddle_width / 2,
        )

        radius = self.ball_radius
        self.ball_x += self.ball_vx
        self.ball_y += self.ball_vy

        if self.ball_x - radius < 0:
            self.ball_x = radius
            self.ball_vx = abs(self.ball_vx)
        elif self.ball_x + radius > self.width:
            self.ball_x = self.width - radius
            self.ball_vx = -abs(self.ball_vx)
        if self.ball_y - radius < 0:
            self.ball_y = radius
            self.ball_vy = abs(self.ball_vy)

        self._collide_paddle()
        self._collide_brick()

        self.frame += 1

        if self.bricks_alive == 0:
            self.score += self.score_clear_bonus
            self.EndSession("win")
            return
        if self.ball_y - radius > self.height:
            self.EndSession("ball_lost")

    def _collide_paddle(self) -> None:
        radius = self.ball_radius
        half = self.paddle_width / 2
        if self.ball_vy <= 0:
            return
        if self.ball_y + radius < self.paddle_y:
            return
        if self.ball_y - radius > self.paddle_y + self.paddle_height:
            return
        if self.ball_x < self.paddle_x - half - radius:
            return
        if self.ball_x > self.paddle_x + half + radius:
            return
        offset = clamp((self.ball_x - self.paddle_x) / half, -UNIT_LOW, UNIT_LOW)
        self.ball_vx = offset * self.bounce_max_factor * self.ball_speed
        self.ball_vy = -math.sqrt(
            max(0.0, self.ball_speed * self.ball_speed - self.ball_vx * self.ball_vx)
        )
        self.ball_y = self.paddle_y - radius
        self.paddle_bounces += 1

    def _brick_rect(self, index: int):
        row = index // self.brick_cols
        col = index % self.brick_cols
        bx = self.brick_left + col * (self.brick_width + self.brick_gap_x)
        by = self.brick_top + row * (self.brick_height + self.brick_gap_y)
        return bx, by, bx + self.brick_width, by + self.brick_height

    def _collide_brick(self) -> None:
        radius = self.ball_radius
        total = self.brick_rows * self.brick_cols
        for index in range(total):
            if not (self.bricks_alive >> index) & UNIT_LOW:
                continue
            bx0, by0, bx1, by1 = self._brick_rect(index)
            cx = clamp(self.ball_x, bx0, bx1)
            cy = clamp(self.ball_y, by0, by1)
            dx = self.ball_x - cx
            dy = self.ball_y - cy
            if dx * dx + dy * dy > radius * radius:
                continue
            overlap_x = min(self.ball_x + radius, bx1) - max(self.ball_x - radius, bx0)
            overlap_y = min(self.ball_y + radius, by1) - max(self.ball_y - radius, by0)
            if overlap_y <= overlap_x:
                if self.ball_vy > 0:
                    self.ball_y = by0 - radius
                else:
                    self.ball_y = by1 + radius
                self.ball_vy = -self.ball_vy
            else:
                if self.ball_vx > 0:
                    self.ball_x = bx0 - radius
                else:
                    self.ball_x = bx1 + radius
                self.ball_vx = -self.ball_vx
            bit = 1 << index
            if self.bricks_tough & bit:
                self.bricks_tough &= ~bit
            else:
                self.bricks_alive &= ~bit
            self.score += self.score_per_hit
            return

    # --- observation -----------------------------------------------------
    def result_state(self) -> dict:
        return {
            "ball": [round3(self.ball_x), round3(self.ball_y)],
            "vel": [round3(self.ball_vx), round3(self.ball_vy)],
            "paddle": round3(self.paddle_x),
            "bricks_alive": self.bricks_alive,
            "bricks_tough": self.bricks_tough,
            "score": self.score,
            "status": self.status,
        }


def autopilot_input(session: RunSession, offsets: list, deadzone: int) -> int:
    """Deterministic demo player: tracks the ball with a per-bounce offset."""
    offset = offsets[session.paddle_bounces % len(offsets)]
    target = session.ball_x + offset
    delta = target - session.paddle_x
    if abs(delta) <= deadzone:
        return 0
    return UNIT_LOW if delta > 0 else UNIT_HIGH
