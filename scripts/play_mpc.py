#!/usr/bin/env python3
"""Inspect or extract an MPC/1 replay container (no FFmpeg required).

  python3 scripts/play_mpc.py --mpc brickfall/trajectory/run-001.mpc
  python3 scripts/play_mpc.py --mpc brickfall/trajectory/run-001.mpc --extract DIR

--extract writes frame_*.png plus timeline.json and player.html (open in a
browser to step/play the recorded frames with frame/input/result_state shown).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = REPO_ROOT / "brickfall"
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from engine.mpc import decode_frame_png, read_mpc, timecode_from_ms  # noqa: E402

PLAYER_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>MPC Replay</title>
<style>body{background:#050816;color:#e2e8f0;font-family:system-ui;text-align:center}
img{width:180px;height:320px;image-rendering:pixelated;border:1px solid #1e293b}
pre{text-align:left;display:inline-block;font-size:12px;max-width:90vw;overflow:auto}</style></head>
<body><h3>MPC/1 replay</h3><img id="f"><div><button id="p">播放/暂停</button></div>
<pre id="s"></pre>
<script>
const TIMELINE = __TIMELINE__;
let i = 0, playing = false;
const img = document.getElementById('f'), info = document.getElementById('s');
function show(n){ i = (n + TIMELINE.frames.length) % TIMELINE.frames.length;
  const fr = TIMELINE.frames[i];
  img.src = 'frames/' + fr.file;
  info.textContent = 'frame=' + fr.frame + ' tc_ms=' + fr.tc_ms + ' timecode=' + fr.timecode +
    ' input=' + JSON.stringify(fr.input) + '\\nresult_state=' + JSON.stringify(fr.result_state);
}
document.getElementById('p').onclick = () => { playing = !playing; };
setInterval(() => { if (playing) show(i + 1); }, 1000 / TIMELINE.meta.fps);
show(0);
</script></body></html>
"""


def inspect(path: Path) -> dict:
    doc = read_mpc(str(path))
    frames = doc["frames"]
    errors = []
    prev = -1
    for item in frames:
        if item["frame"] != prev + 1:
            errors.append(f"frame sequence broken at {item['frame']}")
        prev = item["frame"]
        if item["timecode"] != timecode_from_ms(item["tc_ms"]):
            errors.append(f"timecode mismatch at {item['frame']}")
        png = decode_frame_png(item)
        if hashlib.sha256(png).hexdigest() != item["png_sha256"]:
            errors.append(f"png sha mismatch at {item['frame']}")
    meta = doc["meta"]
    return {
        "format": doc["format"],
        "run_id": meta.get("run_id"),
        "scene_name": meta.get("scene_name"),
        "version_sha": meta.get("version_sha"),
        "fps": meta.get("fps"),
        "frame_count": len(frames),
        "meta_frame_count": meta.get("frame_count"),
        "first_timecode": frames[0]["timecode"] if frames else None,
        "last_timecode": frames[-1]["timecode"] if frames else None,
        "final_status": meta.get("final_status"),
        "final_score": meta.get("final_score"),
        "png_errors": len(errors),
        "errors": errors[:5],
    }


def extract(path: Path, out_dir: Path) -> dict:
    doc = read_mpc(str(path))
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    timeline_frames = []
    for item in doc["frames"]:
        name = f"frame_{item['frame']:04d}.png"
        (frames_dir / name).write_bytes(decode_frame_png(item))
        timeline_frames.append({
            "frame": item["frame"],
            "tc_ms": item["tc_ms"],
            "timecode": item["timecode"],
            "input": item["input"],
            "result_state": item["result_state"],
            "file": name,
        })
    timeline = {"meta": doc["meta"], "frames": timeline_frames}
    (out_dir / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    html = PLAYER_HTML.replace("__TIMELINE__", json.dumps(timeline, ensure_ascii=False, separators=(",", ":")))
    (out_dir / "player.html").write_text(html, encoding="utf-8")
    return {"extracted_frames": len(timeline_frames), "out_dir": str(out_dir)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mpc", default=str(PROJECT_DIR / "trajectory" / "run-001.mpc"))
    parser.add_argument("--extract", default=None, metavar="DIR")
    args = parser.parse_args(argv)
    path = Path(args.mpc)
    summary = inspect(path)
    print(json.dumps(summary, ensure_ascii=False))
    if args.extract:
        print(json.dumps(extract(path, Path(args.extract)), ensure_ascii=False))
    return 0 if summary["png_errors"] == 0 and not summary["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
