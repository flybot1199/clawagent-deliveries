"""MPC/1 (Motion-frame Playback Container) writer/reader.

MPC/1 is a single JSON document that bundles the deterministic frame timeline:
  format, meta, frames[].frame, frames[].tc_ms, frames[].timecode,
  frames[].input, frames[].result_state, frames[].png_base64, frames[].png_sha256

It is self-contained (frames embedded), so replaying run-001.mpc needs no
external decoder.  A side-car trajectory/frames/*.png tree is also emitted as
the FFmpeg-free fallback described in the bid.
"""
from __future__ import annotations

import base64
import hashlib
import json


def timecode_from_ms(tc_ms: float) -> str:
    total_ms = int(round(tc_ms))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    ss = total_s % 60
    total_m = total_s // 60
    mm = total_m % 60
    hh = total_m // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d}.{ms:03d}"


def write_mpc(path: str, meta: dict, frames: list) -> dict:
    out_frames = []
    for item in frames:
        png = item["png"]
        out_frames.append({
            "frame": item["frame"],
            "tc_ms": item["tc_ms"],
            "timecode": timecode_from_ms(item["tc_ms"]),
            "input": item["input"],
            "result_state": item["result_state"],
            "png_base64": base64.b64encode(png).decode("ascii"),
            "png_sha256": hashlib.sha256(png).hexdigest(),
        })
    doc = {"format": "MPC/1", "meta": meta, "frames": out_frames}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return doc


def read_mpc(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    if doc.get("format") != "MPC/1":
        raise ValueError("unsupported MPC format")
    return doc


def decode_frame_png(frame: dict) -> bytes:
    return base64.b64decode(frame["png_base64"].encode("ascii"))
