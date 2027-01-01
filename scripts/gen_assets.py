#!/usr/bin/env python3
"""Generate the BrickFall asset set procedurally (all original, proprietary).

Outputs under brickfall/assets/:
  10 PNG  (palette PNGs written with the stdlib encoder)
  3 WAV   (16-bit mono PCM, generated sine synthesis)
  2 SVG   (hand-authored vector icons emitted by this script)
  manifest.json (sizes + sha256 + license for every asset)

Everything is reproducible from the fixed seed and this script; no third-party
art, audio, fonts or real production data are used.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = REPO_ROOT / "brickfall"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from engine.render import encode_palette_png  # noqa: E402

ASSET_SEED = 20261014
WAV_RATE = 22050


def _canvas(w: int, h: int, color: int = 0) -> bytearray:
    return bytearray([color]) * (w * h)


def _rect(buf: bytearray, w: int, h: int, x0: int, y0: int, x1: int, y1: int, color: int) -> None:
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            buf[y * w + x] = color


def _disc(buf: bytearray, w: int, h: int, cx: float, cy: float, radius: float, color: int) -> None:
    for y in range(h):
        for x in range(w):
            dx = (x + 0.5) - cx
            dy = (y + 0.5) - cy
            if dx * dx + dy * dy <= radius * radius:
                buf[y * w + x] = color


def _brick(color: int, light: int, dark: int) -> bytes:
    w, h = 38, 18
    buf = _canvas(w, h, color)
    _rect(buf, w, h, 0, 0, w, 2, light)
    _rect(buf, w, h, 0, h - 2, w, h, dark)
    _rect(buf, w, h, 0, 0, 2, h, light)
    _rect(buf, w, h, w - 2, 0, w, h, dark)
    _rect(buf, w, h, 4, 4, 8, 6, light)
    _rect(buf, w, h, 10, 4, 14, 6, light)
    return encode_palette_png(w, h, buf)


def _png_assets() -> dict:
    assets = {}
    assets["png/brick_blue.png"] = _brick(1, 14, 9)
    assets["png/brick_green.png"] = _brick(2, 13, 9)
    assets["png/brick_orange.png"] = _brick(3, 7, 9)
    assets["png/brick_red.png"] = _brick(4, 12, 9)
    assets["png/brick_purple.png"] = _brick(5, 15, 9)

    w, h = 72, 12
    buf = _canvas(w, h, 6)
    _rect(buf, w, h, 0, 0, w, 2, 8)
    _rect(buf, w, h, 0, h - 2, w, h, 10)
    _rect(buf, w, h, 4, 4, 16, 6, 14)
    assets["png/paddle.png"] = encode_palette_png(w, h, buf)

    w, h = 16, 16
    buf = _canvas(w, h, 0)
    _disc(buf, w, h, 8.0, 8.0, 7.0, 7)
    _disc(buf, w, h, 5.5, 5.5, 2.0, 8)
    assets["png/ball.png"] = encode_palette_png(w, h, buf)

    w, h = 180, 320
    buf = _canvas(w, h, 0)
    for y in range(0, h, 20):
        _rect(buf, w, h, 0, y, w, y + 1, 11)
    for x in range(0, w, 20):
        _rect(buf, w, h, x, 0, x + 1, h, 11)
    for i in range(12):
        _rect(buf, w, h, 20 + i * 12, 20 + i * 24, 24 + i * 12, 22 + i * 24, 9)
    assets["png/background.png"] = encode_palette_png(w, h, buf)

    w, h = 8, 8
    buf = _canvas(w, h, 0)
    for y in range(h):
        for x in range(w):
            if abs(x - 3.5) + abs(y - 3.5) <= 4.0:
                buf[y * w + x] = 14
    assets["png/particle_shard.png"] = encode_palette_png(w, h, buf)

    w, h = 180, 64
    buf = _canvas(w, h, 9)
    _rect(buf, w, h, 0, 0, w, 2, 10)
    _rect(buf, w, h, 0, h - 2, w, h, 10)
    _rect(buf, w, h, 10, 12, 170, 16, 10)
    _rect(buf, w, h, 10, 28, 120, 32, 10)
    assets["png/ui_panel.png"] = encode_palette_png(w, h, buf)
    return assets


def _wav_bytes(samples: list) -> bytes:
    import io

    payload = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(WAV_RATE)
        wf.writeframes(payload)
    return buf.getvalue()


def _synth(duration: float, f_start: float, f_end: float, decay: float) -> bytes:
    count = int(WAV_RATE * duration)
    samples = []
    phase = 0.0
    for i in range(count):
        t = i / count
        freq = f_start + (f_end - f_start) * t
        phase += 2.0 * math.pi * freq / WAV_RATE
        env = math.exp(-decay * t)
        samples.append(math.sin(phase) * env)
    return _wav_bytes(samples)


def _wav_assets() -> dict:
    return {
        "wav/sfx_hit_brick.wav": _synth(0.16, 440.0, 330.0, 4.0),
        "wav/sfx_bounce_paddle.wav": _synth(0.12, 660.0, 520.0, 5.0),
        "wav/sfx_lose.wav": _synth(0.35, 330.0, 110.0, 3.0),
    }


def _svg_assets() -> dict:
    pause = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        '<rect width="24" height="24" rx="4" fill="#1e293b"/>'
        '<rect x="7" y="6" width="3" height="12" fill="#e2e8f0"/>'
        '<rect x="14" y="6" width="3" height="12" fill="#e2e8f0"/>'
        "</svg>\n"
    )
    restart = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
        '<rect width="24" height="24" rx="4" fill="#1e293b"/>'
        '<path d="M12 5a7 7 0 1 0 6.3 4" fill="none" stroke="#e2e8f0" stroke-width="2.2" stroke-linecap="round"/>'
        '<path d="M18 4v6h-6z" fill="#e2e8f0"/>'
        "</svg>\n"
    )
    return {
        "svg/icon_pause.svg": pause.encode("utf-8"),
        "svg/icon_restart.svg": restart.encode("utf-8"),
    }


def main() -> int:
    assets_root = PROJECT_DIR / "assets"
    for sub in ("png", "wav", "svg"):
        (assets_root / sub).mkdir(parents=True, exist_ok=True)

    groups = {
        "png": _png_assets(),
        "wav": _wav_assets(),
        "svg": _svg_assets(),
    }
    manifest = {
        "asset_seed": ASSET_SEED,
        "generator": "scripts/gen_assets.py",
        "license": "proprietary",
        "notice": "All assets are procedurally generated or authored for this project; no third-party content or real personal data.",
        "assets": [],
    }
    counts = {"png": 0, "wav": 0, "svg": 0}
    for kind, files in groups.items():
        for rel, data in sorted(files.items()):
            path = assets_root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entry = {
                "path": f"assets/{rel}",
                "type": kind,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "license": "proprietary",
                "source": "procedural-original",
                "generator": "scripts/gen_assets.py",
                "asset_seed": ASSET_SEED,
            }
            if kind == "png":
                w, h = struct.unpack(">II", data[16:24])
                entry["width"] = w
                entry["height"] = h
            if kind == "wav":
                entry["sample_rate"] = WAV_RATE
                entry["channels"] = 1
                entry["bits"] = 16
            manifest["assets"].append(entry)
            counts[kind] += 1
    manifest["counts"] = counts
    manifest["total"] = sum(counts.values())
    (assets_root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"assets": counts, "total": manifest["total"], "seed": ASSET_SEED}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
