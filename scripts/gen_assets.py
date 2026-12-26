#!/usr/bin/env python3
"""生成《岛建日志》的素材：**6 张 PNG 纹理 + 3 段 WAV 音效**。

# 为什么是「生成」而不是「放二进制」

素材必须**可复现、可审计**（验收标准 4 要逐条说清来源与授权）⇒ ⇒
纹理与音效都由这个脚本按固定种子生成 ⇒ ⇒

```bash
python3 scripts/gen_assets.py
```

跑一次就得到**逐字节相同**的 9 个文件 ⇒ ⇒ 评审可以自己重跑一遍比对
（`scripts/verify_sources.py` 会核对 `SOURCES.md` 里登记的 sha256）。

# 素材清单

| 文件 | 内容 | 授权 |
| --- | --- | --- |
| `tile_wood_a.png` / `tile_wood_b.png` | 木纹（两种纹理） | 自研生成，CC0 |
| `tile_stone_a.png` / `tile_stone_b.png` | 石料斑点 | 自研生成，CC0 |
| `tile_water_a.png` / `tile_water_b.png` | 水面波纹 | 自研生成，CC0 |
| `sfx_place.wav` | 放置音效 | 自研合成，CC0 |
| `sfx_reject.wav` | 拒绝音效 | 自研合成，CC0 |
| `sfx_win.wav` | 达成音效 | 自研合成，CC0 |

# ⚠️ **不掺任何第三方素材**

全部像素与采样都是这个脚本算出来的 ⇒ ⇒ 没有版权来源不明的素材
（验收标准 4 的「不得含无授权第三方内容」这条是硬红线）。
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import random
import struct
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import render as render_mod  # noqa: E402

ASSETS_DIR = os.path.join(ROOT, "island-builder", "assets")

TILE = 32
SAMPLE_RATE = 8000


def _texture(seed: int, base: tuple, kind: str) -> render_mod.Framebuffer:
    """按种子画一张 32×32 纹理。"""
    fb = render_mod.Framebuffer(TILE, TILE, base)
    rng = random.Random(seed)
    if kind == "wood":
        for y in range(TILE):
            grain = int(18 * math.sin(y * 0.9 + rng.random() * 0.4))
            for x in range(TILE):
                fb.set(x, y, render_mod.shade(base, 1 + grain / 100.0))
        for _ in range(TILE // 2):
            x = rng.randrange(TILE)
            y = rng.randrange(TILE)
            fb.rect(x, y, 2, 2, render_mod.shade(base, 0.8))
    elif kind == "stone":
        for _ in range(TILE * 2):
            x = rng.randrange(TILE)
            y = rng.randrange(TILE)
            fb.set(x, y, render_mod.shade(base, 0.75 + rng.random() * 0.5))
    else:  # water
        for y in range(TILE):
            wave_y = int(10 * math.sin(y * 0.8))
            for x in range(TILE):
                fb.set(x, y, render_mod.shade(base, 1 + wave_y / 120.0 + rng.random() * 0.04))
    return fb


def _tone(freq: float, seconds: float, volume: float = 0.5) -> bytes:
    """合成一段单声道 8 位 PCM 波形（带包络，避免爆音）。"""
    count = int(SAMPLE_RATE * seconds)
    out = bytearray()
    total = count if count else 1
    for i in range(count):
        env = min(1.0, i / (total * 0.15)) * min(1.0, (total - i) / (total * 0.35))
        sample = int(127 + 110 * env * volume * math.sin(2 * math.pi * freq * i / SAMPLE_RATE))
        out.append(max(0, min(255, sample)))
    return bytes(out)


def _write_wav(path: str, freq: float, seconds: float, volume: float = 0.5) -> None:
    data = _tone(freq, seconds, volume)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(data)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="生成《岛建日志》的素材")
    p.add_argument("--out", default=ASSETS_DIR, help="素材目录")
    args = p.parse_args(argv)
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)

    wood = (176, 122, 68)
    stone = (140, 146, 158)
    water = (58, 118, 190)

    specs = [
        ("tile_wood_a.png", 11, wood, "wood"),
        ("tile_wood_b.png", 12, wood, "wood"),
        ("tile_stone_a.png", 21, stone, "stone"),
        ("tile_stone_b.png", 22, stone, "stone"),
        ("tile_water_a.png", 31, water, "water"),
        ("tile_water_b.png", 32, water, "water"),
    ]
    for name, seed, base, kind in specs:
        fb = _texture(seed, base, kind)
        with open(os.path.join(out_dir, name), "wb") as fh:
            fh.write(fb.to_png())

    _write_wav(os.path.join(out_dir, "sfx_place.wav"), 660.0, 0.12, 0.45)
    _write_wav(os.path.join(out_dir, "sfx_reject.wav"), 220.0, 0.16, 0.40)
    _write_wav(os.path.join(out_dir, "sfx_win.wav"), 880.0, 0.30, 0.50)

    names = sorted(os.listdir(out_dir))
    print("OK assets: 生成 %d 个素材" % len(names))
    for name in names:
        path = os.path.join(out_dir, name)
        with open(path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        print("     %-20s %8d bytes  sha256=%s" % (name, os.path.getsize(path), digest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
