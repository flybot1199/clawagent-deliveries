"""Trajectory (events.jsonl) I/O, schema and time-alignment checks.

Every event carries the three aligned elements required by the delivery:
``input`` (operation), ``visible_action`` (what is shown on that frame) and
``result_state`` (result), plus ``frame`` / ``t_ms`` timestamps.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

REQUIRED_ELEMENTS = ("input", "visible_action", "result_state")
REQUIRED_FIELDS = ("frame", "t_ms") + REQUIRED_ELEMENTS
ALLOWED_RESULT_STATES = ("playing", "win", "fail")
MAX_ALIGNMENT_MS = 33.0


def write_jsonl(path: str | Path, rows: Iterable[dict[str, Any]]) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            text = line.strip()
            if not text:
                continue
            try:
                row = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: event must be a JSON object")
            rows.append(row)
    return rows


def check_schema(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate required fields (non-null), frame sequence and terminal state."""
    errors: list[str] = []
    if not events:
        return {"ok": False, "errors": ["empty trajectory"], "count": 0}
    terminal_seen_at: int | None = None
    for expected_frame, event in enumerate(events):
        for field in REQUIRED_FIELDS:
            if field not in event or event[field] is None:
                errors.append(f"frame {expected_frame}: missing/null field {field!r}")
        if event.get("frame") != expected_frame:
            errors.append(f"frame {expected_frame}: frame field is {event.get('frame')!r}")
        if not isinstance(event.get("input"), list):
            errors.append(f"frame {expected_frame}: input must be a list")
        if not isinstance(event.get("visible_action"), str) or not event.get("visible_action"):
            errors.append(f"frame {expected_frame}: visible_action must be a non-empty string")
        if event.get("result_state") not in ALLOWED_RESULT_STATES:
            errors.append(f"frame {expected_frame}: bad result_state {event.get('result_state')!r}")
        if event.get("result_state") in ("win", "fail"):
            if terminal_seen_at is None:
                terminal_seen_at = expected_frame
        elif terminal_seen_at is not None:
            errors.append(f"frame {expected_frame}: result_state reverted after terminal frame")
    if terminal_seen_at is None:
        errors.append("trajectory never reaches a terminal result_state")
    return {
        "ok": not errors,
        "errors": errors,
        "count": len(events),
        "terminal_frame": terminal_seen_at,
        "fields": list(REQUIRED_FIELDS),
    }


def check_alignment(events: list[dict[str, Any]], fps: int | None = None) -> dict[str, Any]:
    """Check frame <-> t_ms alignment; max error must stay within 33 ms."""
    errors: list[str] = []
    max_error = 0.0
    first_n = min(50, len(events))
    first_n_max = 0.0
    fps_values = {event.get("fps") for event in events if event.get("fps") is not None}
    if fps is None:
        if len(fps_values) != 1:
            return {"ok": False, "errors": [f"inconsistent fps values: {sorted(fps_values)}"]}
        fps = int(next(iter(fps_values)))
    for index, event in enumerate(events):
        frame = event.get("frame")
        t_ms = event.get("t_ms")
        if not isinstance(frame, int) or not isinstance(t_ms, (int, float)):
            errors.append(f"index {index}: bad frame/t_ms types")
            continue
        expected = frame * 1000.0 / fps
        diff = abs(float(t_ms) - expected)
        max_error = max(max_error, diff)
        if index < first_n:
            first_n_max = max(first_n_max, diff)
        if diff > MAX_ALIGNMENT_MS:
            errors.append(
                f"frame {frame}: t_ms={t_ms} deviates {diff:.3f} ms from {expected:.3f} ms"
            )
    return {
        "ok": not errors,
        "errors": errors,
        "fps": fps,
        "frames": len(events),
        "first_n": first_n,
        "first_n_max_error_ms": round(first_n_max, 4),
        "max_error_ms": round(max_error, 4),
        "threshold_ms": MAX_ALIGNMENT_MS,
    }
