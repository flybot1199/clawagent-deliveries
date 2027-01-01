"""Frame renderer for BrickFall trajectories.

Pure stdlib palette PNG encoder (no Pillow / FFmpeg required).  Output size is
config["game"]["render_scale"] * logical size.  Colours are fixed art palette
values (not gameplay parameters).
"""
from __future__ import annotations

import struct
import zlib

PALETTE = [
    (15, 19, 37),      # 0 background
    (59, 130, 246),    # 1 brick row 0 blue
    (34, 197, 94),     # 2 brick row 1 green
    (249, 115, 22),    # 3 brick row 2 orange
    (239, 68, 68),     # 4 brick row 3 red
    (168, 85, 247),    # 5 brick row 4 purple
    (226, 232, 240),   # 6 paddle
    (250, 204, 21),    # 7 ball
    (255, 255, 255),   # 8 tough-brick outline
    (30, 42, 59),      # 9 panel
    (148, 163, 184),   # 10 grid line
    (2, 7, 23),        # 11 deep shadow
    (248, 113, 113),   # 12 light red
    (74, 222, 128),    # 13 light green
    (96, 165, 250),    # 14 light blue
    (192, 132, 252),   # 15 light purple
]


def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_palette_png(width: int, height: int, pixels: bytearray) -> bytes:
    """pixels: width*height palette indices (0..15)."""
    if len(pixels) != width * height:
        raise ValueError("pixel buffer size mismatch")
    raw = bytearray()
    stride = width
    for y in range(height):
        raw.append(0)  # filter type None
        raw.extend(pixels[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)
    plte = bytearray()
    for r, g, b in PALETTE:
        plte.extend((r, g, b))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"PLTE", bytes(plte))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _chunk(b"IEND", b"")
    )


class _Canvas:
    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.pixels = bytearray(width * height)

    def fill(self, color: int) -> None:
        self.pixels[:] = bytes([color]) * (self.width * self.height)

    def rect(self, x0: int, y0: int, x1: int, y1: int, color: int) -> None:
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.width, x1)
        y1 = min(self.height, y1)
        if x1 <= x0 or y1 <= y0:
            return
        run = bytes([color]) * (x1 - x0)
        for y in range(y0, y1):
            start = y * self.width + x0
            self.pixels[start:start + (x1 - x0)] = run

    def disc(self, cx: float, cy: float, radius: float, color: int) -> None:
        x0 = int(cx - radius - 1)
        x1 = int(cx + radius + 2)
        y0 = int(cy - radius - 1)
        y1 = int(cy + radius + 2)
        rr = radius * radius
        for y in range(max(0, y0), min(self.height, y1)):
            for x in range(max(0, x0), min(self.width, x1)):
                dx = (x + 0.5) - cx
                dy = (y + 0.5) - cy
                if dx * dx + dy * dy <= rr:
                    self.pixels[y * self.width + x] = color


def render_frame(state: dict, cfg: dict) -> bytes:
    game = cfg["game"]
    scale = game["render_scale"]
    width = int(round(game["width"] * scale))
    height = int(round(game["height"] * scale))
    canvas = _Canvas(width, height)
    canvas.fill(0)

    # playfield frame line
    canvas.rect(0, 0, width, 1, 15)

    cols = game["brick_cols"]
    rows = game["brick_rows"]
    alive = state["bricks_alive"]
    tough = state["bricks_tough"]
    for index in range(rows * cols):
        if not (alive >> index) & 1:
            continue
        row = index // cols
        col = index % cols
        lx = game["brick_left"] + col * (game["brick_width"] + game["brick_gap_x"])
        ly = game["brick_top"] + row * (game["brick_height"] + game["brick_gap_y"])
        x0 = int(round(lx * scale))
        y0 = int(round(ly * scale))
        x1 = int(round((lx + game["brick_width"]) * scale))
        y1 = int(round((ly + game["brick_height"]) * scale))
        color = 1 + (row % 5)
        canvas.rect(x0, y0, x1, y1, color)
        if (tough >> index) & 1:
            canvas.rect(x0, y0, x1, y0 + 1, 8)
            canvas.rect(x0, y1 - 1, x1, y1, 8)
            canvas.rect(x0, y0, x0 + 1, y1, 8)
            canvas.rect(x1 - 1, y0, x1, y1, 8)

    paddle_w = game["paddle_width"] * scale
    paddle_x = state["paddle"] * scale
    py0 = int(round(game["paddle_y"] * scale))
    py1 = int(round((game["paddle_y"] + game["paddle_height"]) * scale))
    canvas.rect(
        int(round(paddle_x - paddle_w / 2)), py0,
        int(round(paddle_x + paddle_w / 2)), py1, 6,
    )

    bx, by = state["ball"]
    canvas.disc(bx * scale, by * scale, max(1.0, game["ball_radius"] * scale), 7)

    if state["status"] == "win":
        canvas.rect(0, height - 4, width, height, 2)
    elif state["status"] in ("lose", "timeout"):
        canvas.rect(0, height - 4, width, height, 4)

    return encode_palette_png(width, height, canvas.pixels)
