"""Configuration carrier for the game and delivery tooling.

Precedence (low -> high): config/default.json < file (OF_CONFIG or --config) < env (OF_*).
Config is loaded once at process start; changes require a restart (no hot reload).
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / "config" / "default.json"

ENV_MAP = {
    "OF_FORMAT_VERSION": "format_version",
    "OF_TICK_RATE_MS": "tick_rate_ms",
    "OF_MAX_TURNS": "max_turns",
    "OF_GRID_SIZE": "grid_size",
    "OF_ENERGY_CAP": "energy_cap",
    "OF_SCORE_UNIT": "score_unit",
    "OF_TILE_LEVELS": "tile_levels",
    "OF_NOOP_DRAIN": "noop_drain",
    "OF_REJECT_DRAIN": "reject_drain",
    "OF_SCRIPT_NOOP_EVERY": "script_noop_every",
    "OF_VIEWER_HOST": "viewer_host",
    "OF_VIEWER_PORT": "viewer_port",
    "OF_RENDER_CELL_PX": "render_cell_px",
    "OF_RENDER_PAD_PX": "render_pad_px",
    "OF_RENDER_HEADER_PX": "render_header_px",
    "OF_RENDER_FONT_PX": "render_font_px",
}

DEFAULT_SOURCE = "default:config/default.json"


class Config:
    def __init__(self, values, sources, defaults):
        self._values = dict(values)
        self._sources = dict(sources)
        self._defaults = dict(defaults)

    def get(self, key):
        if key not in self._values:
            raise KeyError(f"unknown config key: {key}")
        return copy.deepcopy(self._values[key])

    def source(self, key):
        return self._sources[key]

    def rollback_value(self, key):
        return copy.deepcopy(self._defaults[key])

    def to_dict(self):
        return copy.deepcopy(self._values)

    def to_sources(self):
        return dict(self._sources)


def _coerce(raw, default_value):
    if isinstance(default_value, bool):
        return str(raw).strip().lower() in {"1", "true", "yes", "on"}
    if isinstance(default_value, int):
        return int(str(raw).strip())
    return str(raw)


def load_defaults():
    with DEFAULT_CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def config_from_dict(values):
    defaults = load_defaults()
    sources = {key: "snapshot" for key in values}
    return Config(values, sources, defaults)


def load_config(config_path=None, environ=None):
    """Load effective configuration.

    Args:
        config_path: optional JSON file path (overrides OF_CONFIG).
        environ: optional mapping; defaults to os.environ.
    """
    env = os.environ if environ is None else environ
    defaults = load_defaults()
    values = copy.deepcopy(defaults)
    sources = {key: DEFAULT_SOURCE for key in defaults}

    path = config_path or env.get("OF_CONFIG")
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            file_values = json.load(fh)
        for key, value in file_values.items():
            if key not in defaults:
                raise KeyError(f"unknown config key in file: {key}")
            values[key] = value
            sources[key] = "file"

    for env_name, key in ENV_MAP.items():
        if env_name in env:
            values[key] = _coerce(env[env_name], defaults[key])
            sources[key] = f"env:{env_name}"

    return Config(values, sources, defaults)
