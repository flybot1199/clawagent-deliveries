"""Python reference implementation of the Deep Space Guard game logic.

This module is a line-by-line mirror of deepspace-guard/web-export/game.js and
deepspace-guard/scripts/game_engine.gd.  Tests replay the committed trajectory
sessions through this engine and compare the result with the JSONL traces.

All gameplay tunables come from deepspace-guard/config/game_config.json (or an
override path via env DSG_CONFIG_PATH, or individual DSG_* env overrides).  No
tunable numeric value is hard-coded in this file; scripts/check_no_hardcode.py
proves that with an AST scan.
"""

import copy
import json
import math
import os

try:
    from prng import Mulberry32
except ImportError:  # pragma: no cover - package-style import
    from scripts.prng import Mulberry32


DEFAULT_CONFIG_REL = os.path.join("deepspace-guard", "config", "game_config.json")


def config_path(repo_root=None, env=None):
    env = os.environ if env is None else env
    override = env.get("DSG_CONFIG_PATH")
    if override:
        return override
    if repo_root is None:
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(repo_root, DEFAULT_CONFIG_REL)


def _set_path(cfg, dotted, value):
    parts = dotted.split(".")
    node = cfg
    for key in parts[:-1]:
        node = node[key]
    node[parts[-1]] = value


def _coerce(original, raw):
    if isinstance(original, bool):
        return raw.lower() in ("1", "true", "yes", "on")
    if isinstance(original, int) and not isinstance(original, bool):
        return int(float(raw))
    if isinstance(original, float):
        return float(raw)
    return raw


def load_config(path=None, env=None):
    """Load config JSON, then apply DSG_* overrides declared in env_overrides."""
    env = os.environ if env is None else env
    if path is None:
        path = config_path(env=env)
    with open(path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    for env_name, dotted in cfg.get("env_overrides", {}).items():
        if env_name in env and env[env_name] != "":
            parts = dotted.split(".")
            node = cfg
            for key in parts[:-1]:
                node = node[key]
            node[parts[-1]] = _coerce(node[parts[-1]], env[env_name])
    return cfg


def _clamp(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


class Bullet:
    __slots__ = ("id", "x", "y", "vx", "vy", "kind")

    def __init__(self, bullet_id, x, y, vx, vy, kind):
        self.id = bullet_id
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.kind = kind


class Engine:
    """Deterministic, render-free game core.

    Public API used by runners mirrors the Godot script names:
    OnTouch(pos), SpawnWave(n), OnFrame(dt), EndSession(reason).
    """

    def __init__(self, config, seed=None, expected_results=None):
        self.cfg = copy.deepcopy(config)
        if seed is None:
            seed = self.cfg["rng"]["seed_default"]
        self.seed = int(seed)
        self.expected_results = list(expected_results or ["victory"])
        self.last_input = {"type": "none", "x": 0, "y": 0}
        self.scene = "menu"
        self.result_state = "menu"
        self.result_reason = ""
        self.session_index = 0
        self.game_frame = 0
        self.wave = 0
        self.score = 0
        self.hp = self.cfg["player"]["max_hp"]
        self.invuln_frames = 0
        self.bullets = []
        self.next_bullet_id = 0
        self.rng = Mulberry32(self.seed)
        self.player_x = float(self.cfg["player"]["start_x"])
        self.player_y = float(self.cfg["player"]["start_y"])
        self.touch_x = self.player_x
        self.touch_y = self.player_y
        self.frame_index = 0

    # -- configuration shortcuts -------------------------------------------
    def _p(self, key):
        return self.cfg["player"][key]

    def _bullet(self, key):
        return self.cfg["bullet"][key]

    # -- scene / session control -------------------------------------------
    def _reset_session_state(self):
        self.game_frame = 0
        self.wave = 0
        self.score = 0
        self.hp = self._p("max_hp")
        self.invuln_frames = 0
        self.bullets = []
        self.next_bullet_id = 0
        self.rng = Mulberry32(self.seed)
        self.player_x = float(self._p("start_x"))
        self.player_y = float(self._p("start_y"))
        self.touch_x = self.player_x
        self.touch_y = self.player_y

    def start_session(self):
        self._reset_session_state()
        self.scene = "main"
        self.result_state = "running"
        self.result_reason = ""

    def retry_session(self):
        self.session_index += 1
        self.start_session()

    def _button_hit(self, button_key, x, y):
        btn = self.cfg["touch"][button_key]
        return btn["x"] <= x <= btn["x"] + btn["w"] and btn["y"] <= y <= btn["y"] + btn["h"]

    def apply_input(self, event):
        self.last_input = {"type": "none", "x": 0, "y": 0}
        if not event:
            return
        kind = event.get("type", "none")
        x = float(event.get("x", 0))
        y = float(event.get("y", 0))
        if kind == "tap":
            self.last_input = {"type": "tap", "x": x, "y": y}
            if self.scene == "menu" and self._button_hit("start_button", x, y):
                self.start_session()
            elif self.scene == "end" and self._button_hit("retry_button", x, y):
                self.retry_session()
        elif kind == "touch":
            self.last_input = {"type": "touch", "x": x, "y": y}
            if self.scene in ("main", "boss"):
                self.OnTouch(x, y)

    def OnTouch(self, x, y):
        margin = self.cfg["touch"]["margin"]
        width = self.cfg["playfield"]["width"]
        height = self.cfg["playfield"]["height"]
        self.touch_x = _clamp(float(x), margin, width - margin)
        self.touch_y = _clamp(float(y), margin, height - margin)

    # -- wave spawning ------------------------------------------------------
    def SpawnWave(self, wave):
        waves = self.cfg["waves"]
        count = waves["base_count"] + (wave - 1) * waves["count_step"]
        boss_phase = wave >= self.cfg["session"]["boss_start_wave"]
        speed = self._bullet("speed")
        if boss_phase:
            speed = speed * self._bullet("boss_speed_multiplier")
        width = self.cfg["playfield"]["width"]
        radius = self._bullet("radius")
        aimed_modulo = waves["aimed_modulo"]
        for i in range(count):
            r_aim = self.rng.next_float()
            r_x = self.rng.next_float()
            if aimed_modulo > 0 and i % aimed_modulo == 0:
                x = self.player_x + (r_aim * 2 - 1) * waves["aim_jitter"]
            else:
                x = r_x * width
            x = _clamp(x, radius, width - radius)
            y = -(radius + i * waves["spawn_spacing"])
            vx = self._bullet("drift") * (r_aim * 2 - 1)
            kind = "boss" if boss_phase else "normal"
            self.bullets.append(Bullet(self.next_bullet_id, x, y, vx, speed, kind))
            self.next_bullet_id += 1

    # -- settlement ---------------------------------------------------------
    def EndSession(self, reason):
        self.result_reason = reason
        if reason == "time_survived":
            self.result_state = "victory"
            self.score += self.cfg["score"]["clear_bonus"]
        else:
            self.result_state = "defeat"
        self.scene = "end"

    # -- frame loop ---------------------------------------------------------
    def OnFrame(self, dt):
        if self.scene not in ("main", "boss"):
            return
        player = self.cfg["player"]
        playfield = self.cfg["playfield"]
        bullet_cfg = self.cfg["bullet"]
        session = self.cfg["session"]
        score_cfg = self.cfg["score"]
        waves = self.cfg["waves"]

        self.game_frame += 1

        dx = self.touch_x - self.player_x
        dy = self.touch_y - self.player_y
        dist = math.sqrt(dx * dx + dy * dy)
        max_step = player["speed"] * dt
        if dist <= max_step:
            self.player_x = self.touch_x
            self.player_y = self.touch_y
        elif dist > 0:
            self.player_x += dx / dist * max_step
            self.player_y += dy / dist * max_step
        self.player_x = _clamp(self.player_x, player["radius"], playfield["width"] - player["radius"])
        self.player_y = _clamp(self.player_y, player["radius"], playfield["height"] - player["radius"])

        self.wave = (self.game_frame - 1) // session["wave_frames"] + 1
        if (self.game_frame - 1) % session["wave_frames"] == 0:
            self.SpawnWave(self.wave)

        radius = bullet_cfg["radius"]
        moving = []
        for b in self.bullets:
            b.x += b.vx * dt
            b.y += b.vy * dt
            if b.y - radius <= playfield["height"] and -radius <= b.x <= playfield["width"] + radius:
                moving.append(b)
        self.bullets = moving

        if self.invuln_frames > 0:
            self.invuln_frames -= 1

        kept = []
        hit_r = player["hit_radius"] + radius
        for b in self.bullets:
            bx = b.x - self.player_x
            by = b.y - self.player_y
            if self.invuln_frames <= 0 and bx * bx + by * by <= hit_r * hit_r:
                self.hp -= bullet_cfg["damage"]
                self.score -= score_cfg["hit_penalty"]
                if self.score < 0:
                    self.score = 0
                self.invuln_frames = player["hit_invuln_frames"]
            else:
                kept.append(b)
        self.bullets = kept

        self.score += score_cfg["survive_per_frame"]
        self.scene = "boss" if self.wave >= session["boss_start_wave"] else "main"

        if self.game_frame >= session["clear_frames"]:
            self.EndSession("time_survived")
        elif self.hp <= 0:
            self.EndSession("hp_depleted")

    # -- stepping + record emission ----------------------------------------
    def _ts_ms(self, frame):
        fps = self.cfg["timing"]["fps"]
        return (frame * 1000 + fps // 2) // fps

    def _expected(self):
        if self.scene == "menu":
            return "menu"
        if self.scene in ("main", "boss"):
            return "running"
        idx = self.session_index
        if idx >= len(self.expected_results):
            idx = len(self.expected_results) - 1
        return self.expected_results[idx]

    def step(self, frame, event=None):
        self.frame_index = frame
        self.apply_input(event)
        fps = self.cfg["timing"]["fps"]
        dt = 1.0 / fps
        self.OnFrame(dt)
        return self.record(frame)

    def record(self, frame):
        decimals = self.cfg["trajectory"]["float_decimals"]
        bullets = [
            {"id": b.id, "x": round(b.x, decimals), "y": round(b.y, decimals), "kind": b.kind}
            for b in self.bullets
        ]
        return {
            "frame": frame,
            "ts_ms": self._ts_ms(frame),
            "scene_name": self.scene,
            "input": {
                "type": self.last_input["type"],
                "x": round(self.last_input["x"], decimals),
                "y": round(self.last_input["y"], decimals),
            },
            "visible_action": {
                "scene": self.scene,
                "player": {"x": round(self.player_x, decimals), "y": round(self.player_y, decimals)},
                "bullets": bullets,
                "wave": self.wave,
                "hp": self.hp,
                "score": self.score,
            },
            "result_state": self.result_state,
            "result_reason": self.result_reason,
            "expected": self._expected(),
        }


def run_session(config, session):
    """Replay a session spec {run_id, seed, expected_results, events} to records.

    Frames are emitted for every global frame index.  After the final session
    reaches the end scene, timing.end_hold_frames further frames are emitted so
    the result screen is visible in the trajectory; a retry tap counts as a
    future event and keeps the run alive past the hold window.
    """
    events = {}
    for ev in session.get("events", []):
        events[int(ev["frame"])] = ev
    engine = Engine(config, seed=session.get("seed"), expected_results=session.get("expected_results"))
    max_frames = config["timing"]["max_frames"]
    hold = config["timing"]["end_hold_frames"]
    records = []
    end_start = None
    for f in range(max_frames):
        rec = engine.step(f, events.get(f))
        records.append(rec)
        if rec["scene_name"] == "end":
            if end_start is None:
                end_start = f
            future = any(e > f for e in events)
            if not future and f - end_start >= hold:
                break
        else:
            end_start = None
    return records
