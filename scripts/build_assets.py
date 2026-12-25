#!/usr/bin/env python3
"""Generate the four CC0 textures and two CC0 sounds from procedural code.

All assets are self-generated from this script (seed 16644); no third-party
samples are used.  Output is deterministic: re-running the script reproduces
byte-identical files and manifest, which ``tests/test_renderer_assets.py``
verifies via sha256.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT / "bridge-crossing"
sys.path.insert(0, str(PROJECT_ROOT))

from engine.png import encode_png  # noqa: E402

ASSET_SEED = 16644
TEX_W = 64
TEX_H = 32
SAMPLE_RATE = 22050
LICENSE = "CC0-1.0"
LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"


class Lcg:
    """Small deterministic PRNG for texture grain / sound noise."""

    def __init__(self, seed: int) -> None:
        self.state = seed & 0xFFFFFFFF

    def next_u32(self) -> int:
        self.state = (1103515245 * self.state + 12345) & 0x7FFFFFFF
        return self.state

    def noise(self) -> float:
        return self.next_u32() / 0x7FFFFFFF * 2.0 - 1.0


def _clamp(value: int) -> int:
    return 0 if value < 0 else 255 if value > 255 else value


def _shade(color: tuple[int, int, int], delta: int) -> tuple[int, int, int]:
    return (_clamp(color[0] + delta), _clamp(color[1] + delta), _clamp(color[2] + delta))


def _texture_rows(kind: str, base: tuple[int, int, int], rng: Lcg) -> list[bytes]:
    rows: list[bytes] = []
    for y in range(TEX_H):
        row = bytearray()
        for x in range(TEX_W):
            delta = int(rng.noise() * 6)
            if kind == "oak":
                if y % 7 == 3:
                    delta -= 26
                if (x - 14) ** 2 + (y - 12) ** 2 < 12 or (x - 48) ** 2 + (y - 22) ** 2 < 10:
                    delta -= 34
            elif kind == "pine":
                if y % 5 == 2:
                    delta -= 14
                if x % 17 == 0:
                    delta -= 10
            elif kind == "steel":
                delta = int(rng.noise() * 3)
                if x in (4, 59) or y in (4, 27):
                    delta += 26
                if (x in (12, 51) and y in (8, 23)) or (x in (30, 34) and y == 16):
                    delta = -70
                if x % 16 == 8:
                    delta -= 12
            elif kind == "bamboo":
                if x % 16 in (0, 15):
                    delta -= 40
                if y in (9, 22):
                    delta -= 22
            row.extend(_shade(base, delta))
        rows.append(bytes(row))
    return rows


def _write_wav(path: Path, samples: list[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, s))) for s in samples))


def _pick_samples() -> list[int]:
    duration_ms = 120
    total = SAMPLE_RATE * duration_ms // 1000
    samples: list[int] = []
    rng = Lcg(ASSET_SEED + 1)
    phase = 0.0
    for i in range(total):
        t = i / total
        freq = 520.0 + 260.0 * t
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        envelope = (1.0 - t) ** 1.5
        wave_value = math.sin(phase) * 0.7 + math.sin(phase * 2.0) * 0.2 + rng.noise() * 0.05
        samples.append(int(wave_value * envelope * 24000))
    return samples


def _tide_samples() -> list[int]:
    duration_ms = 350
    total = SAMPLE_RATE * duration_ms // 1000
    samples: list[int] = []
    rng = Lcg(ASSET_SEED + 2)
    phase = 0.0
    for i in range(total):
        t = i / total
        freq = 130.0 - 50.0 * t
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        envelope = math.sin(math.pi * t) ** 0.7
        wave_value = math.sin(phase) * 0.55 + rng.noise() * 0.3 * (1.0 - t * 0.5)
        samples.append(int(wave_value * envelope * 22000))
    return samples


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> dict:
    planks_path = PROJECT_ROOT / "config" / "planks.json"
    planks_raw = json.loads(planks_path.read_text(encoding="utf-8"))
    files: list[dict] = []

    for plank in planks_raw["planks"]:
        rel = plank["texture"]
        out = PROJECT_ROOT / rel
        kind = plank["key"]
        rng = Lcg(ASSET_SEED + 100 + plank["id"])
        rows = _texture_rows(kind, tuple(plank["color"]), rng)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(encode_png(TEX_W, TEX_H, rows))
        files.append(
            {
                "path": rel,
                "kind": "texture",
                "width": TEX_W,
                "height": TEX_H,
                "bytes": out.stat().st_size,
                "sha256": _sha256(out),
                "license": LICENSE,
                "source": f"self-generated: scripts/build_assets.py (seed {ASSET_SEED}, procedural {Path(rel).name})",
            }
        )

    sounds = [
        ("assets/sounds/pick.wav", _pick_samples, 120),
        ("assets/sounds/tide.wav", _tide_samples, 350),
    ]
    for rel, sampler, duration_ms in sounds:
        out = PROJECT_ROOT / rel
        _write_wav(out, sampler())
        files.append(
            {
                "path": rel,
                "kind": "sound",
                "sample_rate": SAMPLE_RATE,
                "channels": 1,
                "sample_width_bytes": 2,
                "duration_ms": duration_ms,
                "bytes": out.stat().st_size,
                "sha256": _sha256(out),
                "license": LICENSE,
                "source": f"self-generated: scripts/build_assets.py (seed {ASSET_SEED}, procedural {Path(rel).name})",
            }
        )

    manifest = {
        "schema_version": 1,
        "generator": "scripts/build_assets.py",
        "seed": ASSET_SEED,
        "license": LICENSE,
        "license_url": LICENSE_URL,
        "ai_training_eval_modification_grant": True,
        "files": files,
    }
    manifest_path = PROJECT_ROOT / "assets" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    manifest_obj = build()
    print(f"assets written: {len(manifest_obj['files'])} files -> bridge-crossing/assets/")
    for item in manifest_obj["files"]:
        print(f"  {item['path']}  {item['bytes']} bytes  sha256={item['sha256'][:12]}  {item['license']}")
