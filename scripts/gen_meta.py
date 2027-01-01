#!/usr/bin/env python3
"""Recompute the content-addressed version_sha values used in CHANGELOG.md."""
from __future__ import annotations

import hashlib
import json

VERSIONS = [
    ("v0.1.0", "2026-10-05", "工程骨架：project.godot、Main.tscn、main.gd"),
    ("v0.2.0", "2026-10-09", "核心玩法：game_logic.gd（RunSession/ApplyInput/OnFrame/EndSession）"),
    ("v0.3.0", "2026-10-14", "素材生成：scripts/gen_assets.py 与 10 PNG / 3 WAV / 2 SVG"),
    ("v0.4.0", "2026-10-20", "设计草案：design-draft.md"),
    ("v0.5.0", "2026-10-26", "轨迹记录：frame_logger.gd、engine/sim.py"),
    ("v0.6.0", "2026-11-02", "MPC 回放容器：engine/mpc.py、trajectory/run-001.mpc"),
    ("v0.7.0", "2026-11-09", "Web 兜底导出：web-export/index.html、web-export/game.js"),
    ("v0.8.0", "2026-11-16", "验收文档与评审：README.md、SOURCES.md、review-log.md、supply-capacity.md"),
]


def version_sha(version: str, date: str, summary: str) -> str:
    return hashlib.sha256(f"{version}|{date}|{summary}".encode("utf-8")).hexdigest()[:12]


def all_versions() -> list:
    return [
        {"version": v, "date": d, "summary": s, "version_sha": version_sha(v, d, s)}
        for v, d, s in VERSIONS
    ]


def main() -> int:
    print(json.dumps(all_versions(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
