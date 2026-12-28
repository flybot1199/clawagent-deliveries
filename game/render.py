"""Deterministic screen rendering: canonical text frame + SVG redraw."""

from __future__ import annotations

import hashlib
import json


def canonical_json(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def grid_lines(grid, cfg):
    size = cfg.get("grid_size")
    empty = cfg.get("empty_tile")
    lines = []
    for row_index in range(size):
        start = row_index * size
        row = grid[start:start + size]
        lines.append(" ".join("." if value == empty else str(value) for value in row))
    return lines


def render_frame(state, scene, cfg):
    grid = list(state["grid"])
    empty = cfg.get("empty_tile")
    turns_left = cfg.get("max_turns") - state["turn"]
    if turns_left < empty:
        turns_left = empty
    return {
        "scene_id": scene["id"],
        "scene_title": scene["title"],
        "hud": {
            "score": state["score"],
            "objective_score": scene["objective_score"],
            "turn": state["turn"],
            "turns_left": turns_left,
            "energy": state["energy"],
            "energy_cap": cfg.get("energy_cap"),
            "status": state["status"],
        },
        "grid_text": grid_lines(grid, cfg),
    }


def frame_hash(frame):
    return sha256_text(canonical_json(frame))


def _escape(text):
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def render_svg(frame, cfg):
    """Redraw a canonical frame as SVG using layout values from config."""
    cell = cfg.get("render_cell_px")
    pad = cfg.get("render_pad_px")
    header = cfg.get("render_header_px")
    font = cfg.get("render_font_px")
    inset = cfg.get("render_inset_px")
    size = cfg.get("grid_size")
    width = size * cell + pad + pad
    grid_height = size * cell
    height = grid_height + header + pad
    hud = frame["hud"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="monospace" font-size="{font}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#0b1020"/>',
        f'<text x="{pad}" y="{pad + font}" fill="#e6edf3">'
        f'{_escape(frame["scene_title"])} [{_escape(frame["scene_id"])}]</text>',
        f'<text x="{pad}" y="{pad + font + font}" fill="#9ecbff">'
        f'score {hud["score"]}/{hud["objective_score"]}  turn {hud["turn"]}  '
        f'energy {hud["energy"]}/{hud["energy_cap"]}  status {_escape(hud["status"])}</text>',
    ]
    for row_index, line in enumerate(frame["grid_text"]):
        y = header + row_index * cell + cell - pad
        for col_index, token in enumerate(line.split(" ")):
            x = pad + col_index * cell + pad
            fill = "#1f6feb" if token != "." else "#161b22"
            parts.append(
                f'<rect x="{x - inset}" y="{header + row_index * cell + inset}" '
                f'width="{cell - pad}" height="{cell - pad}" rx="4" fill="{fill}"/>'
            )
            parts.append(
                f'<text x="{x}" y="{y}" fill="#ffffff">{_escape(token)}</text>'
            )
    parts.append("</svg>")
    return "".join(parts)
