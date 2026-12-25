"""Pure-stdlib MP4 (ISO BMFF) metadata reader for trajectory verification.

No ffmpeg/ffprobe needed at review time: this parses ``ftyp``, ``moov`` /
``mvhd`` / ``trak`` / ``mdia`` / ``mdhd`` / ``stbl`` / ``stsd`` / ``stts``
boxes and returns codec, dimensions, frame count and rational frame rate.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, Iterator

CONTAINER_BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


def iter_boxes(data: bytes, start: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int]]:
    """Yield ``(box_type, payload_start, box_end)`` for top-level boxes in range."""
    limit = len(data) if end is None else end
    pos = start
    while pos + 8 <= limit:
        size, box_type = struct.unpack(">I4s", data[pos : pos + 8])
        header = 8
        if size == 1:
            if pos + 16 > limit:
                break
            size = struct.unpack(">Q", data[pos + 8 : pos + 16])[0]
            header = 16
        elif size == 0:
            size = limit - pos
        if size < header or pos + size > limit:
            break
        yield box_type, pos + header, pos + size
        pos += size


def _find(data: bytes, start: int, end: int, box_type: bytes) -> tuple[int, int] | None:
    for kind, payload, box_end in iter_boxes(data, start, end):
        if kind == box_type:
            return payload, box_end
    return None


def _find_deep(data: bytes, path: list[bytes], start: int, end: int) -> tuple[int, int] | None:
    current: tuple[int, int] | None = (start, end)
    for box_type in path:
        if current is None:
            return None
        current = _find(data, current[0], current[1], box_type)
    return current


def _parse_mvhd(data: bytes, payload: int) -> dict[str, int]:
    version = data[payload]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", data[payload + 20 : payload + 32])
    else:
        timescale, duration = struct.unpack(">II", data[payload + 12 : payload + 20])
    return {"timescale": timescale, "duration": duration}


def _parse_mdhd(data: bytes, payload: int) -> dict[str, int]:
    version = data[payload]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", data[payload + 20 : payload + 32])
    else:
        timescale, duration = struct.unpack(">II", data[payload + 12 : payload + 20])
    return {"timescale": timescale, "duration": duration}


def _parse_stsd(data: bytes, payload: int) -> dict[str, Any]:
    entry_count = struct.unpack(">I", data[payload + 4 : payload + 8])[0]
    if entry_count < 1:
        return {"codec": None}
    entry_start = payload + 8
    entry_size, codec = struct.unpack(">I4s", data[entry_start : entry_start + 8])
    width, height = struct.unpack(">HH", data[entry_start + 32 : entry_start + 36])
    return {"codec": codec.decode("ascii", "replace"), "width": width, "height": height}


def _parse_stts(data: bytes, payload: int) -> dict[str, Any]:
    entry_count = struct.unpack(">I", data[payload + 4 : payload + 8])[0]
    deltas = set()
    total = 0
    for index in range(entry_count):
        offset = payload + 8 + index * 8
        sample_count, sample_delta = struct.unpack(">II", data[offset : offset + 8])
        total += sample_count
        deltas.add(sample_delta)
    return {"sample_count": total, "sample_deltas": sorted(deltas)}


def read_mp4_meta(path: str | Path) -> dict[str, Any]:
    data = Path(path).read_bytes()
    top = list(iter_boxes(data))
    brands = [box_type.decode("ascii", "replace") for box_type, _, _ in top]
    ftyp = _find(data, 0, len(data), b"ftyp")
    if ftyp is None:
        raise ValueError(f"{path}: missing ftyp box")
    major_brand = data[ftyp[0] : ftyp[0] + 4].decode("ascii", "replace")
    moov = _find(data, 0, len(data), b"moov")
    if moov is None:
        raise ValueError(f"{path}: missing moov box")
    mvhd = _find(data, moov[0], moov[1], b"mvhd")
    if mvhd is None:
        raise ValueError(f"{path}: missing mvhd box")
    movie = _parse_mvhd(data, mvhd[0])

    tracks: list[dict[str, Any]] = []
    for kind, payload, end in iter_boxes(data, moov[0], moov[1]):
        if kind != b"trak":
            continue
        mdhd = _find_deep(data, [b"mdia", b"mdhd"], payload, end)
        stsd = _find_deep(data, [b"mdia", b"minf", b"stbl", b"stsd"], payload, end)
        stts = _find_deep(data, [b"mdia", b"minf", b"stbl", b"stts"], payload, end)
        if not (mdhd and stsd and stts):
            continue
        media = _parse_mdhd(data, mdhd[0])
        sample = _parse_stsd(data, stsd[0])
        timing = _parse_stts(data, stts[0])
        deltas = timing["sample_deltas"]
        if len(deltas) == 1 and media["timescale"]:
            fps = media["timescale"] / deltas[0]
        elif deltas:
            fps = media["timescale"] / (sum(deltas) / len(deltas))
        else:
            fps = 0.0
        tracks.append(
            {
                "codec": sample["codec"],
                "width": sample.get("width", 0),
                "height": sample.get("height", 0),
                "timescale": media["timescale"],
                "duration_ms": round(media["duration"] * 1000.0 / media["timescale"], 3)
                if media["timescale"]
                else 0.0,
                "sample_count": timing["sample_count"],
                "sample_deltas": deltas,
                "fps": round(fps, 6),
            }
        )

    video = next((track for track in tracks if track["codec"] == "avc1"), None)
    if video is None and tracks:
        video = tracks[0]
    mdat = _find(data, 0, len(data), b"mdat")
    return {
        "major_brand": major_brand,
        "boxes": brands,
        "has_mdat": mdat is not None,
        "mdat_bytes": (mdat[1] - mdat[0]) if mdat else 0,
        "movie_timescale": movie["timescale"],
        "movie_duration_ms": round(movie["duration"] * 1000.0 / movie["timescale"], 3)
        if movie["timescale"]
        else 0.0,
        "video": video,
        "tracks": tracks,
        "bytes": len(data),
    }
