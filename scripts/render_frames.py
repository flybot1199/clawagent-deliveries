#!/usr/bin/env python3
"""Render per-frame PNG sequences from trajectory JSONL (pure stdlib).

This is the FFmpeg-free fallback promised in the delivery plan: every JSONL
frame gets a 90x160 PNG whose pixels are drawn only from that frame's
visible_action/input fields, plus manifest.json binding frame -> ts_ms -> file.
"""

import json
import os
import shutil
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAJ_DIR = os.path.join(ROOT, "deepspace-guard", "trajectory")
CONFIG_PATH = os.path.join(ROOT, "deepspace-guard", "config", "game_config.json")

FRAME_W = 90
FRAME_H = 160

COLORS = {
    "bg_menu": (12, 16, 44),
    "bg_main": (8, 10, 24),
    "bg_boss": (30, 8, 22),
    "bg_end_win": (8, 30, 22),
    "bg_end_lose": (34, 10, 10),
    "star": (70, 80, 120),
    "player": (80, 220, 255),
    "bullet": (255, 90, 80),
    "bullet_boss": (255, 90, 200),
    "hp_ok": (80, 230, 120),
    "hp_low": (240, 90, 90),
    "hp_bg": (40, 44, 60),
    "button": (110, 170, 255),
    "touch": (255, 220, 90),
    "win_frame": (80, 230, 120),
    "lose_frame": (240, 90, 90),
}


def _chunk(kind, data):
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )
    with open(path, "wb") as fh:
        fh.write(png)


class Canvas:
    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.rows = [bytearray(bytes(bg) * width) for _ in range(height)]

    def px(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            row = self.rows[y]
            row[x * 3 : x * 3 + 3] = bytes(color)

    def fill_rect(self, x0, y0, x1, y1, color):
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            for x in range(max(0, int(x0)), min(self.w, int(x1) + 1)):
                self.px(x, y, color)

    def outline_rect(self, x0, y0, x1, y1, color):
        for x in range(max(0, int(x0)), min(self.w, int(x1) + 1)):
            self.px(x, int(y0), color)
            self.px(x, int(y1), color)
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            self.px(int(x0), y, color)
            self.px(int(x1), y, color)

    def circle(self, cx, cy, r, color):
        r2 = r * r
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                dx = x - cx
                dy = y - cy
                if dx * dx + dy * dy <= r2:
                    self.px(x, y, color)


def _scaled(cfg, x, y):
    w = cfg["playfield"]["width"]
    h = cfg["playfield"]["height"]
    return x * FRAME_W / w, y * FRAME_H / h


def render_record(cfg, rec):
    scene = rec["visible_action"]["scene"]
    result = rec["result_state"]
    if scene == "menu":
        bg = COLORS["bg_menu"]
    elif scene == "boss":
        bg = COLORS["bg_boss"]
    elif scene == "end":
        bg = COLORS["bg_end_win"] if result == "victory" else COLORS["bg_end_lose"]
    else:
        bg = COLORS["bg_main"]
    cv = Canvas(FRAME_W, FRAME_H, bg)
    frame = rec["frame"]

    # Decorative starfield (twinkle is a pure function of frame index).
    for i in range(12):
        sx = (i * 53 + 17) % FRAME_W
        sy = (i * 97 + 31) % FRAME_H
        if (frame + i * 7) % 5 != 0:
            cv.px(sx, sy, COLORS["star"])

    va = rec["visible_action"]
    player = cfg["player"]
    bullet_cfg = cfg["bullet"]
    sx_scale = FRAME_W / cfg["playfield"]["width"]
    sy_scale = FRAME_H / cfg["playfield"]["height"]

    # HP bar.
    bar_w = 42
    bar_x, bar_y = 3, 3
    cv.fill_rect(bar_x, bar_y, bar_x + bar_w, bar_y + 3, COLORS["hp_bg"])
    hp = max(0, va["hp"])
    max_hp = player["max_hp"]
    fill_w = int(round(bar_w * min(hp, max_hp) / max_hp))
    hp_color = COLORS["hp_low"] if hp * 2 <= max_hp else COLORS["hp_ok"]
    if fill_w > 0:
        cv.fill_rect(bar_x, bar_y, bar_x + fill_w - 1, bar_y + 3, hp_color)

    # Wave tick marks along bottom.
    for i in range(min(va["wave"], 8)):
        cv.fill_rect(3 + i * 5, FRAME_H - 4, 6 + i * 5, FRAME_H - 2, COLORS["star"])

    # Bullets.
    r_b = max(1.5, bullet_cfg["radius"] * sx_scale)
    for b in va["bullets"]:
        bx, by = _scaled(cfg, b["x"], b["y"])
        color = COLORS["bullet_boss"] if b.get("kind") == "boss" else COLORS["bullet"]
        cv.circle(bx, by, r_b, color)

    # Player.
    px, py = _scaled(cfg, va["player"]["x"], va["player"]["y"])
    cv.circle(px, py, max(2.0, player["radius"] * sx_scale), COLORS["player"])

    # Touch / tap marker.
    inp = rec["input"]
    if inp["type"] in ("touch", "tap"):
        ix, iy = _scaled(cfg, inp["x"], inp["y"])
        cv.circle(ix, iy, 1.5, COLORS["touch"])
        cv.px(int(ix), int(iy), COLORS["touch"])

    # UI buttons.
    if scene == "menu":
        btn = cfg["touch"]["start_button"]
        x0, y0 = _scaled(cfg, btn["x"], btn["y"])
        x1, y1 = _scaled(cfg, btn["x"] + btn["w"], btn["y"] + btn["h"])
        if (frame // 6) % 2 == 0:
            cv.outline_rect(x0, y0, x1, y1, COLORS["button"])
        else:
            cv.fill_rect(x0, y0, x1, y1, COLORS["button"])
    if scene == "end":
        btn = cfg["touch"]["retry_button"]
        x0, y0 = _scaled(cfg, btn["x"], btn["y"])
        x1, y1 = _scaled(cfg, btn["x"] + btn["w"], btn["y"] + btn["h"])
        cv.outline_rect(x0, y0, x1, y1, COLORS["button"])
        border = COLORS["win_frame"] if result == "victory" else COLORS["lose_frame"]
        cv.outline_rect(0, 0, FRAME_W - 1, FRAME_H - 1, border)
    return cv


def main():
    with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    frames_root = os.path.join(TRAJ_DIR, "frames")
    if os.path.isdir(frames_root):
        shutil.rmtree(frames_root)
    runs = sorted(f[:-6] for f in os.listdir(TRAJ_DIR) if f.endswith(".jsonl"))
    for run_id in runs:
        jsonl_path = os.path.join(TRAJ_DIR, run_id + ".jsonl")
        session_path = os.path.join(TRAJ_DIR, "sessions", run_id + ".session.json")
        with open(session_path, "r", encoding="utf-8") as fh:
            session = json.load(fh)
        out_dir = os.path.join(frames_root, run_id)
        os.makedirs(out_dir, exist_ok=True)
        manifest_frames = []
        with open(jsonl_path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                cv = render_record(cfg, rec)
                rel = f"frames/{run_id}/{rec['frame']:06d}.png"
                write_png(os.path.join(TRAJ_DIR, rel), FRAME_W, FRAME_H, cv.rows)
                manifest_frames.append({"frame": rec["frame"], "ts_ms": rec["ts_ms"], "file": rel})
        manifest = {
            "run_id": run_id,
            "class": session["class"],
            "fps": cfg["timing"]["fps"],
            "width": FRAME_W,
            "height": FRAME_H,
            "tolerance_ms": cfg["trajectory"]["ts_tolerance_ms"],
            "frame_count": len(manifest_frames),
            "first_ts_ms": manifest_frames[0]["ts_ms"],
            "last_ts_ms": manifest_frames[-1]["ts_ms"],
            "frames": manifest_frames,
        }
        with open(os.path.join(TRAJ_DIR, run_id + ".manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        print(json.dumps({"run_id": run_id, "frames": len(manifest_frames), "dir": f"trajectory/frames/{run_id}"}))


if __name__ == "__main__":
    main()
