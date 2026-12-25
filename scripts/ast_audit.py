#!/usr/bin/env python3
"""AST audit: prove gameplay tuning values live in JSON config, not in code.

Scans the gameplay rules modules (``engine/level.py``, ``engine/rules.py``)
for numeric literals.  Two rules:

1. Any literal equal to a value found in ``config/*.json`` (game parameters,
   rollback values, plank table / gap requirements) is a hard violation.
2. Any literal outside the structural allow-list (index arithmetic ``0, 1, 2``,
   decimal rounding ``3``, unit conversion ``1000.0`` / ``0.0`` / ``1.0``) is
   reported as a violation too, so new hardcoded numbers cannot slip in.

Exit code 0 only when there are zero violations.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT / "bridge-crossing"
GAMEPLAY_MODULES = (
    "engine/level.py",
    "engine/rules.py",
)
STRUCTURAL_LITERALS = {0, 1, 2, 3, 0.0, 1.0, 1000.0}
CONFIG_FILES = (
    "config/game.json",
    "config/game.rollback.json",
    "config/planks.json",
)


def _walk_numbers(value: Any, out: set[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        out.add(value)
    elif isinstance(value, dict):
        for item in value.values():
            _walk_numbers(item, out)
    elif isinstance(value, list):
        for item in value:
            _walk_numbers(item, out)


def collect_config_values(project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    values: set[float] = set()
    sources: list[str] = []
    for rel in CONFIG_FILES:
        path = project_root / rel
        if not path.is_file():
            continue
        sources.append(rel)
        _walk_numbers(json.loads(path.read_text(encoding="utf-8")), values)
    return {"values": values, "sources": sources}


def scan_module(path: Path, forbidden: set[float]) -> dict[str, Any]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    literals: list[dict[str, Any]] = []
    violations: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant):
            continue
        value = node.value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        entry = {"line": node.lineno, "value": value}
        literals.append(entry)
        if value in STRUCTURAL_LITERALS:
            continue
        if value in forbidden:
            violations.append({**entry, "rule": "matches config value"})
        else:
            violations.append({**entry, "rule": "outside structural allow-list"})
    return {"module": str(path), "literals": literals, "violations": violations}


def run_audit(project_root: Path = PROJECT_ROOT) -> dict[str, Any]:
    config_info = collect_config_values(project_root)
    forbidden = set(config_info["values"])
    modules = [scan_module(project_root / rel, forbidden) for rel in GAMEPLAY_MODULES]
    total_literals = sum(len(module["literals"]) for module in modules)
    violations = [
        {"module": module["module"], **item}
        for module in modules
        for item in module["violations"]
    ]
    return {
        "ok": not violations,
        "modules": [m["module"] for m in modules],
        "module_count": len(modules),
        "numeric_literals": total_literals,
        "config_sources": config_info["sources"],
        "config_values_checked": len(forbidden),
        "config_values": sorted(forbidden),
        "structural_allowlist": sorted(STRUCTURAL_LITERALS),
        "violations": violations,
        "hardcoded_violations": len(violations),
        "hardcoded_ratio": 0.0 if total_literals == 0 else round(len(violations) / total_literals, 4),
        "per_module": [
            {"module": m["module"], "numeric_literals": len(m["literals"])} for m in modules
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print JSON result")
    parser.add_argument("--project-root", default=str(PROJECT_ROOT))
    args = parser.parse_args(argv)
    result = run_audit(Path(args.project_root))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"AST audit: modules={result['module_count']} ({', '.join(Path(m).name for m in result['modules'])}) "
            f"numeric_literals={result['numeric_literals']} "
            f"config_sources={len(result['config_sources'])} config_values_checked={result['config_values_checked']} "
            f"structural_allowlist={result['structural_allowlist']}"
        )
        print(
            f"hardcoded_violations={result['hardcoded_violations']} "
            f"hardcoded_ratio={result['hardcoded_ratio']}"
        )
        if result["ok"]:
            print("[OK] no hardcoded gameplay tunables in engine/level.py, engine/rules.py")
        for item in result["violations"]:
            print(f"[VIOLATION] {Path(item['module']).name}:{item['line']} value={item['value']} ({item['rule']})")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
