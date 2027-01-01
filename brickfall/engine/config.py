"""Load BrickFall configuration from JSON, with optional environment overrides.

Carrier of parameters: brickfall/config.json.
Overrides (read once at process start, no restart needed for CLI/simulator):
  BRICKFALL_CONFIG     path to an alternative config.json
  BRICKFALL_SEED       integer seed override (trajectory.seed)
  BRICKFALL_MAX_FRAMES integer max_frames override (game.max_frames)
  BRICKFALL_FPS        integer fps override (game.fps)
Rollback: unset the variable (or restore the default value below) and re-run.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_DIR / "config.json"

ENV_KEYS = {
    "BRICKFALL_CONFIG": ("__path__", None),
    "BRICKFALL_SEED": ("trajectory", "seed"),
    "BRICKFALL_MAX_FRAMES": ("game", "max_frames"),
    "BRICKFALL_FPS": ("game", "fps"),
}


def _coerce(section: str, key: str, raw: str):
    # Only integer overrides are exposed; float/bool would need explicit logic.
    if section in ("trajectory", "game"):
        return int(raw)
    raise ValueError(f"unsupported override {section}.{key}")


def load_config(path: str | os.PathLike | None = None) -> dict:
    cfg_path = Path(path) if path is not None else Path(
        os.environ.get("BRICKFALL_CONFIG", str(DEFAULT_CONFIG_PATH))
    )
    with cfg_path.open("r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    for env_name, (section, key) in ENV_KEYS.items():
        if env_name not in os.environ or section == "__path__":
            continue
        cfg[section][key] = _coerce(section, key, os.environ[env_name])
    return cfg


def clone(cfg: dict) -> dict:
    return copy.deepcopy(cfg)
