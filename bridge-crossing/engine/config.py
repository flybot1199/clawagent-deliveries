"""Configuration carrier for the bridge-crossing game (order 16644).

Resolution order (highest wins):

1. ``BRIDGE_<FIELD>`` environment variables, e.g. ``BRIDGE_TIME_LIMIT_MS=8000``.
2. JSON file selected by ``BRIDGE_CONFIG`` (absolute or repo-relative path).
3. ``bridge-crossing/config/game.json``.

``load_config()`` is called on every ``RunLevel`` construction, so an override
takes effect on the next run with no process restart.  Rollback is a file swap
(``config/game.rollback.json``) or a per-run ``BRIDGE_CONFIG`` override; see
``config/parameters.md``.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Mapping

ENV_PREFIX = "BRIDGE_"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "game.json"

INT_OVERRIDE_FIELDS = (
    "seed",
    "fps",
    "time_limit_ms",
    "gap_count",
    "plank_options",
    "walk_ms",
    "wrong_pick_penalty_ms",
    "invalid_pick_penalty_ms",
    "tide_period_ms",
    "canvas_width",
    "canvas_height",
)

KNOWN_ENV_KEYS = frozenset(
    {ENV_PREFIX + name.upper() for name in INT_OVERRIDE_FIELDS} | {ENV_PREFIX + "CONFIG"}
)


class ConfigError(ValueError):
    """Raised when a config file or environment override is invalid."""


@dataclass(frozen=True)
class GameConfig:
    schema_version: int
    project: str
    difficulty: str
    scene: str
    seed: int
    fps: int
    time_limit_ms: int
    gap_count: int
    plank_options: int
    walk_ms: int
    wrong_pick_penalty_ms: int
    invalid_pick_penalty_ms: int
    tide_period_ms: int
    canvas_width: int
    canvas_height: int

    def to_dict(self) -> dict[str, Any]:
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        data["canvas"] = {"width": data.pop("canvas_width"), "height": data.pop("canvas_height")}
        return data

    def fingerprint(self) -> str:
        """Stable sha256 of the effective (post-override) parameters."""
        canonical = json.dumps(
            {f.name: getattr(self, f.name) for f in fields(self)},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _resolve_path(path: str | Path | None, environ: Mapping[str, str]) -> Path:
    raw = path if path is not None else environ.get(ENV_PREFIX + "CONFIG")
    if raw is None:
        return DEFAULT_CONFIG_PATH
    candidate = Path(raw)
    if candidate.is_absolute():
        return candidate
    for base in (Path.cwd(), PROJECT_ROOT, PROJECT_ROOT.parent):
        resolved = base / candidate
        if resolved.is_file():
            return resolved
    return PROJECT_ROOT / candidate


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file is not valid JSON: {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"config root must be an object: {path.name}")
    return data


def _flatten_raw(raw: dict[str, Any]) -> dict[str, Any]:
    flat = dict(raw)
    canvas = flat.pop("canvas", None)
    if canvas is not None:
        if not isinstance(canvas, dict):
            raise ConfigError("config.canvas must be an object")
        flat["canvas_width"] = canvas.get("width")
        flat["canvas_height"] = canvas.get("height")
    return flat


def validate_config(flat: dict[str, Any]) -> dict[str, Any]:
    """Validate a flattened config mapping and return a normalised copy."""
    expected = [f.name for f in fields(GameConfig)]
    missing = [name for name in expected if name not in flat]
    if missing:
        raise ConfigError("missing config keys: " + ", ".join(missing))
    extra = sorted(set(flat) - set(expected))
    if extra:
        raise ConfigError("unknown config keys: " + ", ".join(extra))

    int_fields = [name for name in expected if name not in ("project", "difficulty", "scene")]
    for name in int_fields:
        value = flat[name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(f"config.{name} must be an integer")
    for name in ("project", "difficulty", "scene"):
        if not isinstance(flat[name], str) or not flat[name]:
            raise ConfigError(f"config.{name} must be a non-empty string")

    def _range(name: str, low: int, high: int) -> None:
        if not low <= flat[name] <= high:
            raise ConfigError(f"config.{name}={flat[name]} outside [{low}, {high}]")

    if flat["schema_version"] != 1:
        raise ConfigError("config.schema_version must be 1")
    _range("fps", 10, 60)
    _range("time_limit_ms", 3000, 30000)
    _range("gap_count", 3, 7)
    _range("plank_options", 4, 4)
    _range("walk_ms", 100, 1000)
    _range("wrong_pick_penalty_ms", 0, 3000)
    _range("invalid_pick_penalty_ms", 0, 3000)
    _range("tide_period_ms", 500, 30000)
    _range("seed", 0, 2**63 - 1)
    _range("canvas_width", 64, 1280)
    _range("canvas_height", 48, 720)
    if flat["canvas_width"] % 2 or flat["canvas_height"] % 2:
        raise ConfigError("config.canvas width/height must be even for H.264 yuv420p")
    return {name: flat[name] for name in expected}


def load_config(
    path: str | Path | None = None, environ: Mapping[str, str] | None = None
) -> GameConfig:
    """Load, override from env and validate the effective configuration."""
    env = os.environ if environ is None else environ
    unknown = sorted(key for key in env if key.startswith(ENV_PREFIX) and key not in KNOWN_ENV_KEYS)
    if unknown:
        raise ConfigError("unknown environment overrides: " + ", ".join(unknown))

    resolved = _resolve_path(path, env)
    flat = _flatten_raw(_read_json(resolved))

    for name in INT_OVERRIDE_FIELDS:
        env_key = ENV_PREFIX + name.upper()
        if env_key in env:
            try:
                flat[name] = int(env[env_key])
            except ValueError as exc:
                raise ConfigError(f"{env_key} must be an integer, got {env[env_key]!r}") from exc

    normalised = validate_config(flat)
    return GameConfig(**normalised)


def load_scenes(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    scene_path = Path(path) if path is not None else PROJECT_ROOT / "scenes.json"
    try:
        with scene_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"scenes file not found: {scene_path.name}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"scenes file is not valid JSON: {exc}") from exc
    scenes = raw.get("scenes") if isinstance(raw, dict) else None
    if not isinstance(scenes, dict) or not scenes:
        raise ConfigError("scenes.json must contain a non-empty 'scenes' object")
    for name, meta in scenes.items():
        if not isinstance(meta, dict):
            raise ConfigError(f"scene {name!r} must be an object")
        for key in ("description", "config", "seed"):
            if key not in meta:
                raise ConfigError(f"scene {name!r} missing key {key!r}")
        config_path = PROJECT_ROOT / meta["config"]
        if not config_path.is_file():
            raise ConfigError(f"scene {name!r} points to missing config {meta['config']}")
        if isinstance(meta["seed"], bool) or not isinstance(meta["seed"], int):
            raise ConfigError(f"scene {name!r} seed must be an integer")
    return scenes


def load_planks(path: str | Path | None = None) -> dict[str, Any]:
    """Load plank table and gap requirements, verifying unique solvability."""
    plank_path = Path(path) if path is not None else PROJECT_ROOT / "config" / "planks.json"
    try:
        with plank_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError as exc:
        raise ConfigError(f"plank table not found: {plank_path.name}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"plank table is not valid JSON: {exc}") from exc

    planks = raw.get("planks")
    requirements = raw.get("gap_requirements")
    if not isinstance(planks, list) or len(planks) != 4:
        raise ConfigError("planks.json must define exactly 4 planks")
    if not isinstance(requirements, dict):
        raise ConfigError("planks.json must define gap_requirements")

    for expected_id, plank in enumerate(planks):
        if not isinstance(plank, dict) or plank.get("id") != expected_id:
            raise ConfigError(f"plank id mismatch at index {expected_id}")
        for key in ("key", "name", "texture"):
            if not isinstance(plank.get(key), str) or not plank[key]:
                raise ConfigError(f"plank {expected_id} missing string key {key!r}")
        for key in ("span_m", "load_kg"):
            if isinstance(plank.get(key), bool) or not isinstance(plank.get(key), (int, float)):
                raise ConfigError(f"plank {expected_id} key {key!r} must be numeric")

    by_id = {plank["id"]: plank for plank in planks}
    for key, req in requirements.items():
        if key not in {plank["key"] for plank in planks}:
            raise ConfigError(f"gap requirement refers to unknown plank key {key!r}")
        for field in ("span_min_m", "span_max_m", "load_min_kg"):
            if not isinstance(req.get(field), (int, float)) or isinstance(req.get(field), bool):
                raise ConfigError(f"gap_requirements.{key}.{field} must be numeric")
        fit = [
            plank["id"]
            for plank in planks
            if req["span_min_m"] <= plank["span_m"] <= req["span_max_m"]
            and plank["load_kg"] >= req["load_min_kg"]
        ]
        if len(fit) != 1:
            raise ConfigError(
                f"gap_requirements.{key} must match exactly one plank, got {fit}"
            )
    return {
        "schema_version": raw.get("schema_version", 1),
        "planks": [by_id[i] for i in range(len(by_id))],
        "gap_requirements": requirements,
        "assets": raw.get("assets", {}),
    }


def requirement_for_plank(planks_data: dict[str, Any], plank_key: str) -> dict[str, Any]:
    req = dict(planks_data["gap_requirements"][plank_key])
    req["required"] = plank_key
    return req
