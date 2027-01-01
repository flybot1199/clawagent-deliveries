#!/usr/bin/env python3
"""Prove gameplay tunables are not hard-coded in the engine implementations.

Checks:
  1. AST scan of scripts/ref_engine.py: only unit/index literals 0,1,2,10,1000
     (and .0 variants) may appear.
  2. Literal scan of web-export/game.js and Godot logic scripts (game_engine.gd,
     spawner.gd, session.gd) with the same allow-list.
  3. Distinctive config tunable values (360, 640, 560, 480, 330, ...) must not
     appear as numeric literals anywhere in those files.

Usage: python3 scripts/check_no_hardcode.py [--root .] [--json]
Exit 0 when clean, 1 when a violation is found.
"""

import argparse
import ast
import json
import os
import re
import sys

ALLOWED = {0.0, 1.0, 2.0, 10.0, 1000.0}
SCAN_FILES = [
    "scripts/ref_engine.py",
    "deepspace-guard/web-export/game.js",
    "deepspace-guard/scripts/game_engine.gd",
    "deepspace-guard/scripts/spawner.gd",
    "deepspace-guard/scripts/session.gd",
]
DEFAULT_DISTINCTIVE = [360, 640, 560, 480, 330, 80, 300, 180, 64, 500, 400, 24, 25, 18]

NUM_RE = re.compile(r"(?<![A-Za-z0-9_$])(?:0[xX][0-9a-fA-F]+|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)(?![A-Za-z0-9_$])")


def _strip_c_like_comments_and_strings(src):
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "*":
            end = src.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if c == "/" and nxt == "/":
            end = src.find("\n", i + 2)
            i = n if end == -1 else end
            continue
        if c in ("'", '"', "`"):
            quote = c
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == quote:
                    i += 1
                    break
                i += 1
            out.append(" ")
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _strip_gdscript_comments_and_strings(src):
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == "#":
            end = src.find("\n", i)
            i = n if end == -1 else end
            continue
        if c in ("'", '"'):
            quote = c
            i += 1
            while i < n:
                if src[i] == "\\":
                    i += 2
                    continue
                if src[i] == quote:
                    i += 1
                    break
                i += 1
            out.append(" ")
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _parse_number(token):
    try:
        if token.lower().startswith("0x"):
            return float(int(token, 16))
        return float(token)
    except ValueError:
        return None


def scan_python_literals(path):
    with open(path, "r", encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)
    violations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            val = float(node.value)
            if val not in ALLOWED:
                violations.append({"line": getattr(node, "lineno", 0), "literal": node.value})
    return violations


def scan_text_literals(path, strip_fn):
    with open(path, "r", encoding="utf-8") as fh:
        clean = strip_fn(fh.read())
    violations = []
    distinct_hits = []
    for m in NUM_RE.finditer(clean):
        token = m.group(0)
        val = _parse_number(token)
        line = clean.count("\n", 0, m.start()) + 1
        if val is None:
            continue
        if val not in ALLOWED:
            violations.append({"line": line, "literal": token})
        if val == int(val) and int(val) in DEFAULT_DISTINCTIVE:
            distinct_hits.append({"line": line, "literal": token})
    return violations, distinct_hits


def check(root="."):
    root = os.path.abspath(root)
    cfg_path = os.path.join(root, "deepspace-guard", "config", "game_config.json")
    distinctive = DEFAULT_DISTINCTIVE
    if os.path.isfile(cfg_path):
        with open(cfg_path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        distinctive = cfg.get("hardcode_guard", {}).get("distinctive_values", DEFAULT_DISTINCTIVE)
    result = {
        "ok": True,
        "allowed_literals": sorted(ALLOWED),
        "distinctive_values": distinctive,
        "files": [],
        "violations": [],
        "distinctive_hits": [],
    }
    for rel in SCAN_FILES:
        path = os.path.join(root, rel)
        entry = {"file": rel, "exists": os.path.isfile(path)}
        if not entry["exists"]:
            entry["violations"] = []
            result["files"].append(entry)
            result["ok"] = False
            continue
        if rel.endswith(".py"):
            v = scan_python_literals(path)
            hits = []
        else:
            strip = _strip_gdscript_comments_and_strings if rel.endswith(".gd") else _strip_c_like_comments_and_strings
            v, hits = scan_text_literals(path, strip)
            # Re-scan distinctive against the config list (not only defaults).
            with open(path, "r", encoding="utf-8") as fh:
                clean = strip(fh.read())
            hits = []
            for m in NUM_RE.finditer(clean):
                val = _parse_number(m.group(0))
                if val is None:
                    continue
                line = clean.count("\n", 0, m.start()) + 1
                if val == int(val) and int(val) in distinctive:
                    hits.append({"line": line, "literal": m.group(0)})
        entry["violations"] = v
        entry["distinctive_hits"] = hits
        result["files"].append(entry)
        for item in v:
            result["violations"].append({"file": rel, **item})
        for item in hits:
            result["distinctive_hits"].append({"file": rel, **item})
    if result["violations"] or result["distinctive_hits"]:
        result["ok"] = False
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    res = check(args.root)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"ok": res["ok"], "violations": len(res["violations"]), "distinctive_hits": len(res["distinctive_hits"]), "files": [f["file"] for f in res["files"]]}, ensure_ascii=False))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
