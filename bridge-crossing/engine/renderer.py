"""Deterministic software renderer: turns a frame snapshot into an RGB Canvas.

Every trajectory frame is rendered from the same event JSON that is written to
``events.jsonl``, so the video / PNG frames and the JSONL are aligned by
construction.  No third-party imaging library is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.config import GameConfig
from engine.font import draw_text, text_width
from engine.png import write_png

Color = tuple[int, int, int]

SKY: Color = (12, 20, 36)
RIVER: Color = (18, 64, 92)
RIVER_HI: Color = (26, 86, 118)
BANK: Color = (92, 74, 50)
BANK_DARK: Color = (66, 52, 34)
DECK: Color = (52, 44, 36)
DECK_HI: Color = (92, 80, 64)
WHITE: Color = (240, 244, 248)
MUTED: Color = (140, 156, 172)
YELLOW: Color = (250, 214, 90)
RED: Color = (232, 96, 96)
GREEN: Color = (120, 214, 120)
CARD: Color = (22, 34, 54)
CARD_USED: Color = (34, 38, 46)
PANEL: Color = (8, 12, 20)

RIVER_Y = 62
RIVER_BOTTOM = 132
DECK_Y = 92
DECK_H = 10
LEFT_BANK_W = 44
RIGHT_BANK_X = 276
CARD_Y = 138
CARD_H = 22
STATUS_Y = 166
STATUS_MAX_CHARS = 52


@dataclass
class Canvas:
    width: int
    height: int
    pixels: bytearray

    @classmethod
    def create(cls, width: int, height: int, background: Color = (0, 0, 0)) -> "Canvas":
        canvas = cls(width=width, height=height, pixels=bytearray(width * height * 3))
        canvas.fill_rect(0, 0, width, height, background)
        return canvas

    def fill_rect(self, x: int, y: int, w: int, h: int, color: Color) -> None:
        red, green, blue = color
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        row = bytes((red, green, blue)) * (x1 - x0)
        stride = self.width * 3
        for py in range(y0, y1):
            start = py * stride + x0 * 3
            self.pixels[start : start + len(row)] = row

    def outline(self, x: int, y: int, w: int, h: int, color: Color, thickness: int = 1) -> None:
        self.fill_rect(x, y, w, thickness, color)
        self.fill_rect(x, y + h - thickness, w, thickness, color)
        self.fill_rect(x, y, thickness, h, color)
        self.fill_rect(x + w - thickness, y, thickness, h, color)

    def text(self, x: int, y: int, text: str, color: Color, scale: int = 1) -> None:
        draw_text(self.pixels, self.width, self.height, x, y, text, color, scale)

    def text_centered(self, y: int, text: str, color: Color, scale: int = 1) -> None:
        x = max(0, (self.width - text_width(text, scale)) // 2)
        self.text(x, y, text, color, scale)

    def rows(self) -> list[bytes]:
        stride = self.width * 3
        return [bytes(self.pixels[y * stride : (y + 1) * stride]) for y in range(self.height)]

    def write_png(self, path: str | Path) -> None:
        write_png(path, self.width, self.height, self.rows())


def _plank(planks_data: dict[str, Any], key: str) -> dict[str, Any]:
    for plank in planks_data["planks"]:
        if plank["key"] == key:
            return plank
    raise KeyError(f"unknown plank {key!r}")


def _draw_scene(canvas: Canvas, event: dict[str, Any], cfg: GameConfig, planks_data: dict[str, Any]) -> None:
    width = canvas.width
    canvas.fill_rect(0, 0, width, RIVER_Y, SKY)
    canvas.fill_rect(0, RIVER_Y, width, RIVER_BOTTOM - RIVER_Y, RIVER)
    for wave in range(RIVER_Y + 14, RIVER_BOTTOM, 22):
        canvas.fill_rect(0, wave, width, 1, RIVER_HI)
    canvas.fill_rect(0, RIVER_Y, LEFT_BANK_W, RIVER_BOTTOM - RIVER_Y, BANK)
    canvas.fill_rect(LEFT_BANK_W - 6, RIVER_Y, 6, RIVER_BOTTOM - RIVER_Y, BANK_DARK)
    canvas.fill_rect(RIGHT_BANK_X, RIVER_Y, width - RIGHT_BANK_X, RIVER_BOTTOM - RIVER_Y, BANK)
    canvas.fill_rect(RIGHT_BANK_X, RIVER_Y, 6, RIVER_BOTTOM - RIVER_Y, BANK_DARK)
    canvas.fill_rect(0, RIVER_BOTTOM - 2, width, 2, BANK_DARK)

    gap_count = cfg.gap_count
    left = LEFT_BANK_W + 4
    usable = RIGHT_BANK_X - left - 4
    slot_w = usable // gap_count
    for gap in range(gap_count):
        sx = left + gap * slot_w
        placed = event["bridge"][gap] if gap < len(event["bridge"]) else None
        if placed is not None:
            color = planks_data["planks"][placed]["color"]
            canvas.fill_rect(sx, DECK_Y, slot_w - 4, DECK_H, tuple(color))
            canvas.fill_rect(sx, DECK_Y, slot_w - 4, 2, DECK_HI)
        else:
            canvas.fill_rect(sx, DECK_Y, slot_w - 4, DECK_H, DECK)
            for dash in range(sx + 2, sx + slot_w - 6, 8):
                canvas.fill_rect(dash, DECK_Y + DECK_H // 2 - 1, 4, 2, DECK_HI)
        if gap == event["slot"] and event["result_state"] == "playing":
            canvas.outline(sx - 1, DECK_Y - 2, slot_w - 2, DECK_H + 4, YELLOW)

    cx = max(LEFT_BANK_W - 2, min(RIGHT_BANK_X - 8, int(round(event["character_x"]))))
    canvas.fill_rect(cx, DECK_Y - 16, 8, 14, YELLOW)
    canvas.fill_rect(cx + 2, DECK_Y - 20, 4, 4, YELLOW)


def _draw_hud(canvas: Canvas, event: dict[str, Any], cfg: GameConfig) -> None:
    remaining = max(0.0, float(event["remaining_ms"])) / 1000.0
    time_color = RED if remaining <= 3.0 else WHITE
    canvas.text(6, 6, f"TIME {remaining:.1f}", time_color)
    gap_show = min(event["slot"] + 1, cfg.gap_count)
    canvas.text(120, 6, f"GAP {gap_show}/{cfg.gap_count}", WHITE)
    canvas.text(250, 6, f"SEED {event['seed']}", MUTED)
    canvas.text(6, 18, f"BRIDGE {cfg.difficulty.upper()}", MUTED)
    canvas.text(120, 18, f"PENALTY {event['penalty_ms']}", RED if event["penalty_ms"] else MUTED)

    need = event["gap_need"]
    canvas.text(6, 32, "NEED", YELLOW)
    canvas.text(
        38,
        32,
        f"SPAN {need['span_min_m']:.2f}-{need['span_max_m']:.2f} LOAD {need['load_min_kg']}KG",
        WHITE,
    )


def _draw_options(canvas: Canvas, event: dict[str, Any], planks_data: dict[str, Any]) -> None:
    width = canvas.width
    count = len(event["options"])
    margin = 6
    card_w = (width - margin * 2 - (count - 1) * 3) // count
    for pos, option in enumerate(event["options"]):
        x = margin + pos * (card_w + 3)
        plank = _plank(planks_data, option["plank"])
        available = bool(option["available"])
        background = CARD if available else CARD_USED
        canvas.fill_rect(x, CARD_Y, card_w, CARD_H, background)
        canvas.outline(x, CARD_Y, card_w, CARD_H, (60, 78, 100), 1)
        stripe = tuple(plank["color"]) if available else (70, 74, 80)
        canvas.fill_rect(x + 2, CARD_Y + 2, 4, CARD_H - 4, stripe)
        label = f"{option['index']} {plank['name']}"
        canvas.text(x + 9, CARD_Y + 4, label, WHITE if available else MUTED)
        canvas.text(
            x + 9,
            CARD_Y + 13,
            f"{plank['span_m']:.1f}M {plank['load_kg']}KG",
            WHITE if available else MUTED,
        )


def _draw_status(canvas: Canvas, event: dict[str, Any]) -> None:
    canvas.fill_rect(0, STATUS_Y - 3, canvas.width, canvas.height - STATUS_Y + 3, PANEL)
    action = str(event["visible_action"]).upper()[:STATUS_MAX_CHARS]
    color = YELLOW if event["frozen"] else WHITE
    canvas.text(6, STATUS_Y + 1, action, color)


def _draw_terminal(canvas: Canvas, event: dict[str, Any]) -> None:
    state = event["result_state"]
    if state == "playing":
        return
    canvas.fill_rect(0, 56, canvas.width, 34, PANEL)
    canvas.fill_rect(0, 56, canvas.width, 1, MUTED)
    canvas.fill_rect(0, 89, canvas.width, 1, MUTED)
    elapsed = float(event["elapsed_ms"]) / 1000.0
    if state == "win":
        canvas.text_centered(60, f"WIN {elapsed:.2f}S", GREEN, scale=2)
    else:
        canvas.text_centered(60, f"FAIL TIME UP {elapsed:.2f}S", RED, scale=2)
    if event["frozen"]:
        canvas.text_centered(80, "INPUT FROZEN", YELLOW, scale=1)


def render_frame(event: dict[str, Any], cfg: GameConfig, planks_data: dict[str, Any]) -> Canvas:
    """Render one trajectory event to a Canvas (pure function of its inputs)."""
    canvas = Canvas.create(cfg.canvas_width, cfg.canvas_height, SKY)
    _draw_scene(canvas, event, cfg, planks_data)
    _draw_hud(canvas, event, cfg)
    _draw_options(canvas, event, planks_data)
    _draw_status(canvas, event)
    _draw_terminal(canvas, event)
    return canvas
