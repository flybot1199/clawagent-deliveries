#!/usr/bin/env python3
"""check_config.py — proof that gameplay tunables live in config, not hard-coded.

1. Schema: validates tower-defense/config/game_config.json (all required keys,
   towers/scenes fields, env_overrides targets).
2. Literal scan (equivalent of AST scan for GDScript/JS): strips comments and
   strings, then collects every numeric literal in the core simulation files.
   Only structural constants are allowed:
     0, 1, 2, 5, 10 (parseInt radix), 13, 17 (xorshift32 shifts), 1.0 (dt),
     50 (round-half-up), 100 (percent denominator), 1000 (ms per second),
     0xFFFFFFFF, 0x9E3779B9 (xorshift32 mask/seed fallback).
   main.gd visual constants (LOGICAL_W/H, VIEW_SCALE, MARGIN_X/Y, CELL_PX) are
   allowed only before `func _draw()`; rendering/UI code is excluded.
3. Reference coverage: every gameplay config key must be looked up by name in
   both the JS core and the GDScript core.

Run: python3 scripts/check_config.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT / "tower-defense"
CONFIG_PATH = PROJECT / "config" / "game_config.json"

STRUCTURAL_LITERALS = {
    "0", "1", "2", "5", "10", "13", "17", "1.0",
    "50", "100", "1000", "0x9E3779B9", "0xFFFFFFFF",
}
MAIN_GD_VISUAL_LITERALS = {"0.0", "2.0", "4.0", "16.0", "24.0", "32.0", "144.0", "192.0"}
METADATA_KEYS = {"config_version"}
TOWER_FIELDS = ["cost", "damage", "range_steps", "cooldown_frames", "slow_percent", "slow_frames"]
SCENE_FIELDS = ["path", "starting_gold", "enemy_hp_percent", "wave_enemy_growth", "enemy_speed_steps_per_frame"]
REQUIRED_TOP = [
    "config_version", "tick_rate_hz", "max_frames", "max_waves", "base_hp", "leak_damage",
    "wave_gap_frames", "spawn_interval_frames", "wave_base_enemies", "enemy_hp_base",
    "enemy_hp_wave_growth", "enemy_hp_variance_percent_min", "enemy_hp_variance_percent_max",
    "score_per_kill", "gold_per_kill", "score_per_wave", "gold_per_wave", "grid_cols",
    "grid_rows", "cell_steps", "seed_default", "default_scene", "env_overrides",
    "towers", "scenes",
]

CORE_FILES = [
    PROJECT / "web-export" / "engine.js",
    PROJECT / "web-export" / "wave_logic.js",
    PROJECT / "web-export" / "event_recorder.js",
    PROJECT / "main.gd",
    PROJECT / "wave_logic.gd",
    PROJECT / "event_recorder.gd",
]

NUM_RE = re.compile(r"(?<![\w.])(0x[0-9A-Fa-f]+|\d+\.\d+|\d+)(?![\w.])")


def strip_code(text: str, is_gd: bool) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    text = re.sub(r"//[^\n]*", "", text)
    if is_gd:
        text = re.sub(r"#[^\n]*", "", text)
    return text


def extract_literals(text: str, is_gd: bool) -> list[str]:
    return NUM_RE.findall(strip_code(text, is_gd))


def check_schema(config: dict) -> list[str]:
    errors: list[str] = []
    for key in REQUIRED_TOP:
        if key not in config:
            errors.append(f"missing config key: {key}")
    if errors:
        return errors
    numeric_keys = [k for k in REQUIRED_TOP if k not in {"config_version", "env_overrides", "towers", "scenes", "default_scene"}]
    for key in numeric_keys:
        if not isinstance(config[key], (int, float)):
            errors.append(f"config key {key} must be numeric")
    env_map = config["env_overrides"]
    if not isinstance(env_map, dict) or not env_map:
        errors.append("env_overrides must be a non-empty object")
    else:
        for env_name, target in env_map.items():
            if target not in config:
                errors.append(f"env_overrides[{env_name}] targets unknown key {target}")
            if not re.match(r"^TD_[A-Z0-9_]+$", env_name):
                errors.append(f"env override name should match TD_*: {env_name}")
    towers = config["towers"]
    if not isinstance(towers, dict) or not towers:
        errors.append("towers must be a non-empty object")
    else:
        for name, spec in towers.items():
            for field in TOWER_FIELDS:
                if field not in spec:
                    errors.append(f"tower {name} missing field {field}")
    scenes = config["scenes"]
    if not isinstance(scenes, dict) or not scenes:
        errors.append("scenes must be a non-empty object")
    else:
        for name, spec in scenes.items():
            for field in SCENE_FIELDS:
                if field not in spec:
                    errors.append(f"scene {name} missing field {field}")
            path = spec.get("path", [])
            if len(path) < 2:
                errors.append(f"scene {name} path needs >= 2 waypoints")
            for i in range(len(path) - 1):
                if path[i][0] != path[i + 1][0] and path[i][1] != path[i + 1][1]:
                    errors.append(f"scene {name} path segment {i} not axis-aligned")
    return errors


def check() -> tuple[bool, list[str], dict]:
    errors: list[str] = []
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    errors.extend(check_schema(config))

    scanned: dict[str, list[str]] = {}
    for path in CORE_FILES:
        text = path.read_text(encoding="utf-8")
        is_gd = path.suffix == ".gd"
        if path.name == "main.gd":
            marker = text.find("func _draw()")
            if marker >= 0:
                text = text[:marker]
        literals = extract_literals(text, is_gd)
        allowed = set(STRUCTURAL_LITERALS)
        if path.name == "main.gd":
            allowed |= MAIN_GD_VISUAL_LITERALS
        unexpected = sorted(set(literals) - allowed, key=lambda x: (len(x), x))
        scanned[str(path.relative_to(ROOT))] = unexpected
        if unexpected:
            errors.append(f"unexpected numeric literal(s) in {path.relative_to(ROOT)}: {unexpected}")

    js_texts = "\n".join((PROJECT / "web-export" / f).read_text(encoding="utf-8")
                         for f in ["engine.js", "wave_logic.js", "event_recorder.js"])
    gd_texts = "\n".join((PROJECT / f).read_text(encoding="utf-8")
                         for f in ["main.gd", "wave_logic.gd", "event_recorder.gd"])
    def _js_ref(name: str) -> bool:
        return re.search(r"\b" + re.escape(name) + r"\b", js_texts) is not None

    def _gd_ref(name: str) -> bool:
        return f'"{name}"' in gd_texts

    gameplay_keys = [k for k in REQUIRED_TOP if k not in METADATA_KEYS]
    for key in gameplay_keys:
        if not _js_ref(key):
            errors.append(f"JS core does not reference config key {key}")
        if not _gd_ref(key):
            errors.append(f"GDScript core does not reference config key {key}")
    for field in TOWER_FIELDS:
        if not _js_ref(field) or not _gd_ref(field):
            errors.append(f"tower field {field} not referenced in both cores")
    for field in SCENE_FIELDS:
        if not _js_ref(field) or not _gd_ref(field):
            errors.append(f"scene field {field} not referenced in both cores")

    summary = {
        "config_keys": len(gameplay_keys),
        "env_overrides": len(config.get("env_overrides", {})),
        "towers": len(config.get("towers", {})),
        "scenes": len(config.get("scenes", {})),
        "scanned_files": len(CORE_FILES),
        "unexpected_literals": sum(len(v) for v in scanned.values()),
    }
    return len(errors) == 0, errors, summary


def main() -> int:
    ok, errors, summary = check()
    if not ok:
        for err in errors:
            print("ERROR:", err)
        return 1
    print(
        "OK config_keys={config_keys} env_overrides={env_overrides} towers={towers} "
        "scenes={scenes} scanned_files={scanned_files} unexpected_literals={unexpected_literals}".format(**summary)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
