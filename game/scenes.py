"""Scene catalog and deterministic board generation."""

from __future__ import annotations

import json
import random
from pathlib import Path

SCENES_PATH = Path(__file__).resolve().parent / "scenes.json"
RELEASES_PATH = Path(__file__).resolve().parent / "releases.json"


def load_scenes(path=None):
    with open(path or SCENES_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_releases(path=None):
    with open(path or RELEASES_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def get_scene(scene_id, scenes=None):
    catalog = load_scenes() if scenes is None else scenes
    if scene_id not in catalog:
        raise KeyError(f"unknown scene: {scene_id}")
    scene = dict(catalog[scene_id])
    scene["id"] = scene_id
    return scene


def get_release(version, releases=None):
    catalog = load_releases() if releases is None else releases
    if version not in catalog:
        raise KeyError(f"unknown version: {version}")
    release = dict(catalog[version])
    release["id"] = version
    return release


def initial_grid(scene, cfg):
    """Deterministic initial board from scene seed and configured tile levels."""
    rng = random.Random(scene["seed"])
    size = cfg.get("grid_size")
    levels = cfg.get("tile_levels")
    cells = size * size
    return [1 + rng.randrange(levels) for _ in range(cells)]
