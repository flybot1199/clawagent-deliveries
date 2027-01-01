#!/usr/bin/env python3
"""Deterministically generate all self-made Deep Space Guard assets.

Outputs 12 PNG, 4 WAV and 2 SVG files.  Re-running with the same --out directory
reproduces byte-identical files (tests use this as provenance evidence).

Usage:
  python3 scripts/generate_assets.py                     # write deepspace-guard/assets
  python3 scripts/generate_assets.py --out /tmp/x --hashes
"""

import argparse
import hashlib
import json
import math
import os
import struct
import wave
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "deepspace-guard", "assets")


def _chunk(kind, data):
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def write_png(path, width, height, pixel_fn):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            r, g, b = pixel_fn(x, y)
            row.extend((r & 255, g & 255, b & 255))
        rows.append(bytes(row))
    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )
    with open(path, "wb") as fh:
        fh.write(data)


def _circle_pixel(w, h, cx, cy, r, fg, bg, inner_r=0.0, inner_fg=None):
    def fn(x, y):
        d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
        if d <= r:
            if inner_fg is not None and d <= inner_r:
                return inner_fg
            return fg
        return bg

    return fn


def _ring_pixel(w, h, fg, bg, r_outer, r_inner):
    cx, cy = w / 2.0, h / 2.0

    def fn(x, y):
        d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
        if r_inner <= d <= r_outer:
            return fg
        return bg

    return fn


def _rect_pixel(w, h, bg, fg, border, margin, border_w):
    def fn(x, y):
        if x < margin or x >= w - margin or y < margin or y >= h - margin:
            return bg
        if x < margin + border_w or x >= w - margin - border_w or y < margin + border_w or y >= h - margin - border_w:
            return border
        return fg

    return fn


def _starfield_pixel(w, h, bg, stars):
    star_map = {}
    for sx, sy, color in stars:
        star_map[(sx, sy)] = color

    def fn(x, y):
        return star_map.get((x, y), bg)

    return fn


def _cross_pixel(w, h, bg, fg, arm, thick):
    cx, cy = w // 2, h // 2

    def fn(x, y):
        if abs(x - cx) < thick and abs(y - cy) <= arm:
            return fg
        if abs(y - cy) < thick and abs(x - cx) <= arm:
            return fg
        return bg

    return fn


def _burst_pixel(w, h, bg, fg, center_fg):
    cx, cy = w / 2.0, h / 2.0

    def fn(x, y):
        dx = x + 0.5 - cx
        dy = y + 0.5 - cy
        d = math.hypot(dx, dy)
        if d <= 2.0:
            return center_fg
        if d <= w / 2.0:
            angle = math.atan2(dy, dx)
            if abs(math.sin(angle * 4.0)) > 0.6 or d <= w / 4.0:
                return fg
        return bg

    return fn


def generate_pngs(out_dir):
    specs = []

    specs.append(("icon.png", 64, 64, _circle_pixel(64, 64, 32, 32, 26, (80, 220, 255), (12, 16, 44), 12, (255, 255, 255))))
    specs.append(("player_ship.png", 32, 32, _circle_pixel(32, 32, 16, 16, 12, (80, 220, 255), (0, 0, 0), 6, (200, 245, 255))))
    specs.append(("enemy_bullet_normal.png", 16, 16, _circle_pixel(16, 16, 8, 8, 6, (255, 90, 80), (0, 0, 0), 2, (255, 220, 180))))
    specs.append(("enemy_bullet_boss.png", 16, 16, _circle_pixel(16, 16, 8, 8, 6, (255, 90, 200), (0, 0, 0), 2, (255, 220, 255))))
    stars = []
    for i in range(48):
        sx = (i * 53 + 17) % 360
        sy = (i * 97 + 31) % 640
        shade = 70 + (i * 13) % 110
        stars.append((sx, sy, (shade, shade, min(255, shade + 30))))
    specs.append(("background_starfield.png", 360, 640, _starfield_pixel(360, 640, (8, 10, 24), stars)))
    specs.append(("health_full.png", 24, 24, _rect_pixel(24, 24, (0, 0, 0), (80, 230, 120), (220, 255, 230), 3, 2)))
    specs.append(("health_empty.png", 24, 24, _rect_pixel(24, 24, (0, 0, 0), (40, 44, 60), (90, 96, 120), 3, 2)))
    specs.append(("ui_start_button.png", 180, 64, _rect_pixel(180, 64, (12, 16, 44), (24, 44, 90), (110, 170, 255), 2, 3)))
    specs.append(("ui_retry_button.png", 180, 64, _rect_pixel(180, 64, (12, 16, 44), (44, 24, 60), (180, 120, 255), 2, 3)))
    specs.append(("boss_warning.png", 64, 64, _ring_pixel(64, 64, (255, 90, 200), (0, 0, 0), 28, 18)))
    specs.append(("particle_hit.png", 16, 16, _burst_pixel(16, 16, (0, 0, 0), (255, 220, 90), (255, 255, 255))))
    specs.append(("touch_marker.png", 24, 24, _cross_pixel(24, 24, (0, 0, 0), (255, 220, 90), 10, 2)))

    for name, w, h, fn in specs:
        write_png(os.path.join(out_dir, name), w, h, fn)
    return [(name, w, h) for name, w, h, _ in specs]


def _write_wav(path, samples, sample_rate=22050):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(struct.pack("<h", s) for s in samples))


def _tone(duration, freq_start, freq_end, volume, sample_rate=22050, harmonics=0.0, noise_seed=0, noise_level=0.0):
    n = int(duration * sample_rate)
    samples = []
    phase = 0.0
    noise_state = noise_seed & 0xFFFFFFFF
    for i in range(n):
        t = i / max(1, n - 1)
        freq = freq_start + (freq_end - freq_start) * t
        phase += 2.0 * math.pi * freq / sample_rate
        env = min(1.0, i / (0.01 * sample_rate + 1e-9)) * (1.0 - t)
        value = math.sin(phase)
        if harmonics > 0:
            value += harmonics * math.sin(phase * 2.0)
        if noise_level > 0:
            noise_state = (noise_state * 1664525 + 1013904223) & 0xFFFFFFFF
            noise = (noise_state / 0xFFFFFFFF) * 2.0 - 1.0
            value += noise * noise_level
        value = max(-1.0, min(1.0, value)) * environment_scale(env, volume)
        samples.append(int(value * 32767))
    return samples


def environment_scale(env, volume):
    return env * volume


def generate_wavs(out_dir):
    wavs = [
        ("sfx_shoot.wav", _tone(0.09, 880.0, 440.0, 0.45, harmonics=0.2)),
        ("sfx_hit.wav", _tone(0.16, 180.0, 90.0, 0.6, noise_seed=16669, noise_level=0.35)),
        ("sfx_explode.wav", _tone(0.28, 300.0, 50.0, 0.65, noise_seed=7601, noise_level=0.5)),
        ("sfx_win.wav", _tone(0.42, 440.0, 1320.0, 0.4, harmonics=0.15)),
    ]
    for name, samples in wavs:
        _write_wav(os.path.join(out_dir, name), samples)
    return [name for name, _ in wavs]


LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="360" height="120" viewBox="0 0 360 120">
  <rect width="360" height="120" fill="#0c102c"/>
  <circle cx="52" cy="60" r="26" fill="#50dcff"/>
  <circle cx="52" cy="60" r="12" fill="#ffffff"/>
  <text x="96" y="52" fill="#e6eeff" font-family="sans-serif" font-size="26" font-weight="bold">DEEP SPACE</text>
  <text x="96" y="86" fill="#6eaaff" font-family="sans-serif" font-size="26" font-weight="bold">GUARD</text>
</svg>
"""

TOUCH_GUIDE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="360" height="640" viewBox="0 0 360 640">
  <rect width="360" height="640" fill="#080a18"/>
  <rect x="8" y="8" width="344" height="624" fill="none" stroke="#465078" stroke-width="2"/>
  <circle cx="180" cy="560" r="18" fill="#50dcff" opacity="0.85"/>
  <circle cx="250" cy="470" r="24" fill="none" stroke="#ffdc5a" stroke-width="3" stroke-dasharray="6 4"/>
  <circle cx="250" cy="470" r="6" fill="#ffdc5a"/>
  <line x1="186" y1="548" x2="242" y2="480" stroke="#ffdc5a" stroke-width="3"/>
  <text x="180" y="40" fill="#e6eeff" font-family="sans-serif" font-size="18" text-anchor="middle">TOUCH / DRAG MAPS TO PLAYER TARGET</text>
  <text x="180" y="600" fill="#aab4d4" font-family="sans-serif" font-size="16" text-anchor="middle">touch (x, y) -&gt; OnTouch(pos)</text>
</svg>
"""


def generate_svgs(out_dir):
    with open(os.path.join(out_dir, "logo.svg"), "w", encoding="utf-8") as fh:
        fh.write(LOGO_SVG)
    with open(os.path.join(out_dir, "touch_guide.svg"), "w", encoding="utf-8") as fh:
        fh.write(TOUCH_GUIDE_SVG)
    return ["logo.svg", "touch_guide.svg"]


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--hashes", action="store_true")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    pngs = generate_pngs(args.out)
    wavs = generate_wavs(args.out)
    svgs = generate_svgs(args.out)
    result = {
        "png": [name for name, _, _ in pngs],
        "wav": wavs,
        "svg": svgs,
        "count": len(pngs) + len(wavs) + len(svgs),
    }
    if args.hashes:
        result["sha256"] = {
            name: sha256_of(os.path.join(args.out, name))
            for name in sorted(os.listdir(args.out))
            if os.path.isfile(os.path.join(args.out, name))
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
