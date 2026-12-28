#!/usr/bin/env python3
"""gen_assets.py — deterministic generator for all self-made game assets.

Generates into tower-defense/assets/ (standard library only, no external
downloads):
  8 PNG sprites (16x16 RGB), 4 WAV sound effects (8 kHz mono 16-bit), 2 SVG icons.

Run: python3 scripts/gen_assets.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "tower-defense" / "assets"


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, width: int, height: int, rgb: bytearray) -> None:
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def _canvas(width: int = 16, height: int = 16, color=(0, 0, 0)) -> bytearray:
    return bytearray(color) * (width * height) if len(color) == 3 else bytearray([color[0], color[1], color[2]] * width * height)


def put(rgb: bytearray, width: int, x: int, y: int, color) -> None:
    idx = (y * width + x) * 3
    rgb[idx:idx + 3] = bytes(color)


def fill_rect(rgb: bytearray, width: int, x0: int, y0: int, w: int, h: int, color) -> None:
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if 0 <= x < width and 0 <= y < 16:
                put(rgb, width, x, y, color)


def make_sprites() -> dict:
    sprites = {}

    # tile_ground: dark mossy checker
    c = _canvas(color=(44, 59, 42))
    for y in range(16):
        for x in range(16):
            if (x // 4 + y // 4) % 2 == 0:
                put(c, 16, x, y, (52, 70, 48))
            if (x * 7 + y * 3) % 23 == 0:
                put(c, 16, x, y, (64, 84, 56))
    sprites["tile_ground"] = c

    # tower_arrow: stone base + golden arrow head
    c = _canvas(color=(34, 38, 46))
    fill_rect(c, 16, 2, 2, 12, 12, (74, 80, 92))
    fill_rect(c, 16, 4, 4, 8, 8, (202, 166, 58))
    fill_rect(c, 16, 7, 2, 2, 12, (240, 214, 96))
    fill_rect(c, 16, 5, 7, 6, 2, (240, 214, 96))
    sprites["tower_arrow"] = c

    # tower_cannon: iron base + dark barrel
    c = _canvas(color=(30, 32, 38))
    fill_rect(c, 16, 2, 2, 12, 12, (96, 106, 120))
    fill_rect(c, 16, 4, 4, 8, 8, (60, 68, 80))
    fill_rect(c, 16, 6, 6, 8, 4, (148, 160, 174))
    fill_rect(c, 16, 11, 6, 3, 4, (22, 24, 28))
    sprites["tower_cannon"] = c

    # tower_frost: ice crystal
    c = _canvas(color=(18, 34, 48))
    fill_rect(c, 16, 2, 2, 12, 12, (58, 166, 201))
    fill_rect(c, 16, 4, 4, 8, 8, (126, 214, 236))
    fill_rect(c, 16, 7, 3, 2, 10, (226, 250, 255))
    fill_rect(c, 16, 3, 7, 10, 2, (226, 250, 255))
    sprites["tower_frost"] = c

    # enemy_grunt: round red blob with eyes
    c = _canvas(color=(0, 0, 0))
    for y in range(16):
        for x in range(16):
            dx, dy = x - 7.5, y - 7.5
            if dx * dx + dy * dy <= 30:
                put(c, 16, x, y, (184, 58, 58))
            if dx * dx + dy * dy <= 8:
                put(c, 16, x, y, (226, 112, 96))
    fill_rect(c, 16, 5, 6, 2, 2, (255, 255, 255))
    fill_rect(c, 16, 9, 6, 2, 2, (255, 255, 255))
    sprites["enemy_grunt"] = c

    # enemy_runner: slim orange diamond
    c = _canvas(color=(0, 0,0))
    for y in range(16):
        for x in range(16):
            if abs(x - 7.5) + abs(y - 7.5) <= 6:
                put(c, 16, x, y, (217, 122, 43))
            if abs(x - 7.5) + abs(y - 7.5) <= 2:
                put(c, 16, x, y, (255, 198, 120))
    sprites["enemy_runner"] = c

    # enemy_tank: heavy purple block
    c = _canvas(color=(28, 18, 40))
    fill_rect(c, 16, 2, 3, 12, 10, (122, 58, 184))
    fill_rect(c, 16, 4, 5, 8, 6, (166, 106, 220))
    fill_rect(c, 16, 5, 7, 2, 2, (255, 230, 255))
    fill_rect(c, 16, 9, 7, 2, 2, (255, 230, 255))
    sprites["enemy_tank"] = c

    # base_core: blue crystal core
    c = _canvas(color=(12, 22, 38))
    fill_rect(c, 16, 2, 2, 12, 12, (47, 134, 217))
    fill_rect(c, 16, 5, 3, 6, 10, (110, 190, 245))
    fill_rect(c, 16, 3, 5, 10, 6, (110, 190, 245))
    fill_rect(c, 16, 6, 6, 4, 4, (226, 244, 255))
    sprites["base_core"] = c

    return sprites


def write_wav(path: Path, freq: float, duration_s: float, sample_rate: int = 8000, volume: float = 0.45) -> None:
    frames = int(sample_rate * duration_s)
    samples = bytearray()
    for i in range(frames):
        t = i / sample_rate
        env = min(1.0, i / (sample_rate * 0.005)) * (1.0 - i / frames)
        value = int(32767 * volume * env * math.sin(2 * math.pi * freq * t))
        samples.extend(struct.pack("<h", value))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(bytes(samples))


def make_svgs() -> dict:
    tower_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 16 16">\n'
        '  <rect width="16" height="16" rx="2" fill="#1a202b"/>\n'
        '  <rect x="2" y="4" width="12" height="10" fill="#4a505c"/>\n'
        '  <rect x="5" y="2" width="6" height="4" fill="#caa63a"/>\n'
        '  <rect x="7" y="1" width="2" height="7" fill="#f0d660"/>\n'
        '  <rect x="5" y="8" width="6" height="2" fill="#f0d660"/>\n'
        '</svg>\n'
    )
    heart_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 16 16">\n'
        '  <rect width="16" height="16" rx="2" fill="#1a202b"/>\n'
        '  <path d="M8 13 L2 7 A3 3 0 0 1 8 4 A3 3 0 0 1 14 7 Z" fill="#e85a4a"/>\n'
        '  <circle cx="5.5" cy="6" r="1" fill="#ffb0a4"/>\n'
        '</svg>\n'
    )
    return {"icon_tower.svg": tower_svg, "icon_heart.svg": heart_svg}


def generate(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, rgb in make_sprites().items():
        path = out_dir / f"{name}.png"
        write_png(path, 16, 16, rgb)
        written.append(path.name)
    sounds = {
        "shot.wav": (440.0, 0.08),
        "hit.wav": (220.0, 0.10),
        "wave_start.wav": (660.0, 0.15),
        "victory.wav": (880.0, 0.30),
    }
    for name, (freq, dur) in sounds.items():
        path = out_dir / name
        write_wav(path, freq, dur)
        written.append(path.name)
    for name, svg in make_svgs().items():
        path = out_dir / name
        path.write_text(svg, encoding="utf-8")
        written.append(path.name)
    manifest = {}
    for name in sorted(written):
        data = (out_dir / name).read_bytes()
        manifest[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate self-made game assets")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    out_dir = Path(args.out)
    manifest = generate(out_dir)
    for name, meta in manifest.items():
        rel = out_dir / name
        try:
            shown = rel.relative_to(ROOT)
        except ValueError:
            shown = rel
        print(f"{shown} bytes={meta['bytes']} sha256={meta['sha256'][:16]}")
    print(f"OK assets={len(manifest)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
