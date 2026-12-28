#!/usr/bin/env python3
"""mpc_format.py — reader/writer for the MPC1 timed frame container.

Why a custom container: FFmpeg's "mpc" codec/muxer is Musepack (audio only) and
FFmpeg 6 is not installed in this environment, so the trajectory ships a
self-describing "Motion Picture Container" (MPC1):

  bytes 0..3        magic b"MPC1"
  bytes 4..7        uint32 little-endian header_len
  bytes 8..8+len    UTF-8 JSON header:
                      format, version, fps, width, height, frame_count,
                      duration_ms, scene_name, version_sha, seed,
                      frames: [{frame, ts_ms, offset, length, sha256}, ...]
  payload           PNG bytes concatenated; frame.offset is relative to the
                    start of the payload (8 + header_len)

This gives frame-accurate timecodes (ts_ms) that can be compared 1:1 with
trajectory/events.jsonl.
"""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

MAGIC = b"MPC1"


def write_mpc(path: Path, meta: dict, frames: list[tuple[int, int, bytes]]) -> dict:
    """Write an MPC1 file. frames = [(frame, ts_ms, png_bytes), ...]."""
    entries = []
    payload = bytearray()
    for frame, ts_ms, png in frames:
        offset = len(payload)
        payload.extend(png)
        entries.append(
            {
                "frame": frame,
                "ts_ms": ts_ms,
                "offset": offset,
                "length": len(png),
                "sha256": hashlib.sha256(png).hexdigest(),
            }
        )
    header = {
        "format": "MPC1",
        "version": 1,
        "fps": meta["fps"],
        "width": meta["width"],
        "height": meta["height"],
        "frame_count": len(entries),
        "duration_ms": entries[-1]["ts_ms"] if entries else 0,
        "scene_name": meta["scene_name"],
        "version_sha": meta["version_sha"],
        "seed": meta["seed"],
        "frames": entries,
    }
    header_bytes = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    data = MAGIC + struct.pack("<I", len(header_bytes)) + header_bytes + bytes(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return header


def read_mpc(path: Path) -> tuple[dict, list[bytes]]:
    data = Path(path).read_bytes()
    if data[:4] != MAGIC:
        raise ValueError(f"Not an MPC1 file (bad magic): {path}")
    header_len = struct.unpack("<I", data[4:8])[0]
    header = json.loads(data[8:8 + header_len].decode("utf-8"))
    if header.get("format") != "MPC1":
        raise ValueError("Unsupported MPC format field")
    payload_start = 8 + header_len
    frames = []
    for entry in header["frames"]:
        start = payload_start + entry["offset"]
        chunk = data[start:start + entry["length"]]
        if len(chunk) != entry["length"]:
            raise ValueError(f"Truncated frame {entry['frame']}")
        if hashlib.sha256(chunk).hexdigest() != entry["sha256"]:
            raise ValueError(f"Checksum mismatch at frame {entry['frame']}")
        frames.append(chunk)
    return header, frames


def extract_frames(path: Path, out_dir: Path) -> int:
    header, frames = read_mpc(path)
    out_dir.mkdir(parents=True, exist_ok=True)
    for entry, chunk in zip(header["frames"], frames):
        (out_dir / f"frame-{entry['frame']:04d}.png").write_bytes(chunk)
    return len(frames)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("usage: mpc_format.py <file.mpc> [extract_dir]")
        raise SystemExit(2)
    header, frames = read_mpc(Path(sys.argv[1]))
    print(
        f"OK format={header['format']} frame_count={header['frame_count']} "
        f"fps={header['fps']} scene={header['scene_name']} version={header['version_sha']}"
    )
    if len(sys.argv) > 2:
        n = extract_frames(Path(sys.argv[1]), Path(sys.argv[2]))
        print(f"extracted={n}")
