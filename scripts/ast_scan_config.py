#!/usr/bin/env python3
"""Prove gameplay parameters are not hardcoded in engine/browser/gameplay code.

Python engine modules are parsed with `ast`; GDScript and JavaScript sources are
scanned token-wise.  Every distinctive value from config.json["game"] and
trajectory.seed is checked against those sources; the only allowed carriers are
brickfall/config.json, brickfall/web-export/config.js (generated) and docs.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROJECT_DIR = REPO_ROOT / "brickfall"

# Distinctive gameplay values that must never appear as literals in engine code.
BANNED = [1500, 360, 640, 72, 12, 600, 9, 13, 0.75, 38, 18, 41, 10, 100, 20261001]

PY_FILES = ["engine/config.py", "engine/sim.py", "engine/mpc.py", "engine/render.py"]
GD_FILES = ["game_logic.gd", "frame_logger.gd"]
JS_FILES = ["web-export/game.js", "web-export/app.js"]


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"#[^\n]*", "", text)
    return text


def _scan_python(path: Path) -> list:
    violations = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            for banned in BANNED:
                if float(node.value) == float(banned):
                    violations.append({
                        "file": str(path.relative_to(REPO_ROOT)),
                        "line": getattr(node, "lineno", 0),
                        "literal": node.value,
                    })
    return violations


def _scan_text(path: Path) -> list:
    violations = []
    text = _strip_comments(path.read_text(encoding="utf-8"))
    for banned in BANNED:
        token = repr(banned) if isinstance(banned, float) else str(banned)
        pattern = r"(?<![\w.])" + re.escape(token) + r"(?![\w.])"
        for match in re.finditer(pattern, text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append({
                "file": str(path.relative_to(REPO_ROOT)),
                "line": line,
                "literal": banned,
            })
    return violations


def scan(project_dir: Path = PROJECT_DIR) -> dict:
    violations = []
    scanned = []
    for rel in PY_FILES:
        p = project_dir / rel
        if p.exists():
            scanned.append(rel)
            violations.extend(_scan_python(p))
    for rel in GD_FILES + JS_FILES:
        p = project_dir / rel
        if p.exists():
            scanned.append(rel)
            violations.extend(_scan_text(p))
    return {
        "banned_values_checked": BANNED,
        "files_scanned": scanned,
        "violations": violations,
        "ok": len(violations) == 0,
    }


def main() -> int:
    result = scan()
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
