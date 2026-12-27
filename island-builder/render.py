"""逐帧渲染：把网格画成 PNG 序列（**只用标准库**）。

# 为什么自己写 PNG

评审的机器可能没有 PIL / numpy ⇒ ⇒ 用 `zlib` + `struct` 手写最小 PNG
编码器 ⇒ ⇒ `python3 island-builder/run_session.py` 在任何一台装了
Python 3 的机器上都能跑出**逐字节相同**的帧序列。

# 画面内容

- 背景 / 地形（按种子生成的海岛轮廓，深度不同颜色不同）
- 建造格（三种块各自的颜色）
- 网格线
- HUD：标题、帧号、进度条（放置进度 / 目标）
"""

from __future__ import annotations

import os
import struct
import zlib
from typing import Any, Dict, List, Optional, Sequence, Tuple

from engine import CELL_EMPTY, CELL_CHARS

Color = Tuple[int, int, int]

# 格子字符 → 块的种类（画面配色用）
CELL_KIND = {v: k for k, v in CELL_CHARS.items()}

# ---- 3×5 点阵字体（HUD 用） --------------------------------------------
#
# 每个字模是 5 行、每行 3 个点（`#` = 点，` ` = 空）。

FONT: Dict[str, Sequence[str]] = {
    " ": ("   ", "   ", "   ", "   ", "   "),
    "A": ("###", "# #", "###", "# #", "# #"),
    "B": ("## ", "# #", "## ", "# #", "## "),
    "C": ("###", "#  ", "#  ", "#  ", "###"),
    "D": ("## ", "# #", "# #", "# #", "## "),
    "E": ("###", "#  ", "## ", "#  ", "###"),
    "F": ("###", "#  ", "## ", "#  ", "#  "),
    "G": ("###", "#  ", "# #", "# #", "###"),
    "H": ("# #", "# #", "###", "# #", "# #"),
    "I": ("###", " # ", " # ", " # ", "###"),
    "J": ("  #", "  #", "  #", "# #", "###"),
    "K": ("# #", "# #", "## ", "# #", "# #"),
    "L": ("#  ", "#  ", "#  ", "#  ", "###"),
    "M": ("# #", "###", "###", "# #", "# #"),
    "N": ("## ", "# #", "# #", "# #", "# #"),
    "O": ("###", "# #", "# #", "# #", "###"),
    "P": ("###", "# #", "###", "#  ", "#  "),
    "Q": ("###", "# #", "# #", "###", "  #"),
    "R": ("###", "# #", "## ", "# #", "# #"),
    "S": ("###", "#  ", "###", "  #", "###"),
    "T": ("###", " # ", " # ", " # ", " # "),
    "U": ("# #", "# #", "# #", "# #", "###"),
    "V": ("# #", "# #", "# #", " # ", " # "),
    "W": ("# #", "# #", "###", "###", "# #"),
    "X": ("# #", " # ", " # ", " # ", "# #"),
    "Y": ("# #", " # ", "###", " # ", " # "),
    "Z": ("###", "  #", " # ", "#  ", "###"),
    "0": ("###", "# #", "# #", "# #", "###"),
    "1": (" # ", "## ", " # ", " # ", "###"),
    "2": ("###", "  #", "###", "#  ", "###"),
    "3": ("###", "  #", "###", "  #", "###"),
    "4": ("# #", "# #", "###", "  #", "  #"),
    "5": ("###", "#  ", "###", "  #", "###"),
    "6": ("###", "#  ", "###", "# #", "###"),
    "7": ("###", "  #", " # ", " # ", " # "),
    "8": ("###", "# #", "###", "# #", "###"),
    "9": ("###", "# #", "###", "  #", "###"),
    ":": ("   ", " # ", "   ", " # ", "   "),
    "/": ("  #", "  #", " # ", "#  ", "#  "),
    "-": ("   ", "   ", "###", "   ", "   "),
    ".": ("   ", "   ", "   ", "   ", " # "),
}


class Framebuffer:
    """一块 RGB 画布。"""

    def __init__(self, width: int, height: int, background: Color) -> None:
        self.width = int(width)
        self.height = int(height)
        self.pixels = bytearray(bytes(background) * (self.width * self.height))

    def set(self, x: int, y: int, color: Color) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            off = (y * self.width + x) * 3
            self.pixels[off:off + 3] = bytes(color)

    def rect(self, x: int, y: int, w: int, h: int, color: Color) -> None:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def text(self, x: int, y: int, message: str, color: Color, scale: int = 1) -> None:
        """画一行大写文本（3×5 点阵，`scale` 放大）。"""
        cursor = x
        for ch in message.upper():
            glyph = FONT.get(ch, FONT[" "])
            for row, line in enumerate(glyph):
                for col, cell in enumerate(line):
                    if cell == "#":
                        self.rect(cursor + col * scale, y + row * scale, scale, scale, color)
            cursor += 4 * scale
        return cursor

    # ---- PNG -----------------------------------------------------------

    def to_png(self) -> bytes:
        """编码成 PNG 字节（RGB、8 位、每行一个 filter 字节 0）。"""
        raw = bytearray()
        stride = self.width * 3
        for y in range(self.height):
            raw.append(0)
            raw.extend(self.pixels[y * stride:(y + 1) * stride])
        return _png_chunks(self.width, self.height, zlib.compress(bytes(raw), 9))


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def _png_chunks(width: int, height: int, idat: bytes) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b""))


def shade(base: Color, factor: float) -> Color:
    return (max(0, min(255, int(base[0] * factor))),
            max(0, min(255, int(base[1] * factor))),
            max(0, min(255, int(base[2] * factor))))


def render_frame(session, frame_index: int, config: Dict[str, Any]) -> Framebuffer:
    """画第 `frame_index` 帧。"""
    cfg = config["render"]
    fb = Framebuffer(cfg["frame_width"], cfg["frame_height"], tuple(cfg["background"]))
    cell_w = cfg["frame_width"] // session.size
    cell_h = cfg["frame_height"] // session.size
    palette = cfg["palette"]
    terrain = tuple(cfg["terrain"])
    grid_line = tuple(cfg["grid_line"])
    max_h = max((max(row) for row in session.heights), default=1) or 1
    for y in range(session.size):
        for x in range(session.size):
            px = x * cell_w
            py = y * cell_h
            height = session.heights[y][x]
            if height > 0:
                fb.rect(px, py, cell_w, cell_h, shade(terrain, 0.6 + 0.5 * height / max_h))
            else:
                fb.rect(px, py, cell_w, cell_h, shade(tuple(cfg["background"]), 1.6))
            cell = session.grid[y][x]
            if cell != CELL_EMPTY:
                kind = CELL_KIND.get(cell, "wood")
                color = palette.get(kind)
                if color:
                    pad = cfg["cell_padding"]
                    fb.rect(px + pad, py + pad, cell_w - 2 * pad, cell_h - 2 * pad, tuple(color))
            fb.rect(px, py, cell_w, 1, grid_line)
            fb.rect(px, py, 1, cell_h, grid_line)
    # ---- HUD ----
    ink = tuple(cfg["hud"]["ink"])
    fb.text(2, 2, cfg["hud"]["text"], ink, 1)
    fb.text(2, 9, "FRAME %04d" % frame_index, ink, 1)
    goal = max(1, session.goal)
    bar_w = cfg["frame_width"] - 4
    filled = int(bar_w * min(1.0, session.placed / goal))
    fb.rect(2, cfg["frame_height"] - 6, bar_w, 3, shade(ink, 0.35))
    fb.rect(2, cfg["frame_height"] - 6, filled, 3, ink)
    return fb


def write_frames(session, config: Dict[str, Any], frames_dir: str,
                 recorder=None) -> List[str]:
    """把一整段轨迹渲染成 PNG 序列，返回文件路径列表。"""
    os.makedirs(frames_dir, exist_ok=True)
    written: List[str] = []
    records = recorder.records if recorder is not None else []
    for rec in records:
        idx = int(rec["frame"])
        fb = render_frame(session, idx, config)
        path = os.path.join(frames_dir, "frame-%04d.png" % idx)
        with open(path, "wb") as fh:
            fh.write(fb.to_png())
        written.append(path)
    return written
