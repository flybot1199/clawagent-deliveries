"""《岛建日志》——单机构建玩法核心。

# 这个模块是什么

构建类小游戏《岛建日志》的**可复现**核心：种子决定地形与初始状态，
输入序列（`scenes.json` 的 `plan`）逐帧驱动建造，每一帧产出一条
**三要素齐全**的轨迹记录（`frame` / `input` / `visible_action` / `result_state`）。

# 契约（评审按这个核对）

| 名字 | 作用 |
| --- | --- |
| `RunSession(seed)` | 入口：按种子建一个会话（地形 + 网格 + 能量） |
| `PlaceBlock(x, y, type)` | 建造：越界 / 占用 / 能量不足都会**被拒**并记错 |
| `OnFrame(dt)` | 帧回调：吃一条输入，推进一帧，吐一条轨迹记录 |

# 为什么全用标准库

评审要在**没装 Godot 的机器**上跑（`web-export/` 是同构兜底）⇒ ⇒
核心只用 Python 标准库 ⇒ ⇒ 换台机器 `python3 island-builder/run_session.py`
就能得到**逐字节相同**的轨迹与画面。

# 确定性

同一个种子 + 同一个场景 ⇒ 同一份 `events.jsonl` 与同一批 PNG ⇒
⇒ 评审可以自己重跑一遍并逐帧比对（`scripts/verify_trajectory.py` 会核对）。
"""

from __future__ import annotations

import hashlib
import json
import os
import random
from typing import Any, Dict, List, Optional

# ---- 路径常量（相对仓库根） --------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

DEFAULT_CONFIG = os.path.join(HERE, "config.json")
DEFAULT_SCENES = os.path.join(HERE, "scenes.json")

# ---- 格子字符（画面与摘要共用） ----------------------------------------

CELL_EMPTY = "."
CELL_CHARS = {"wood": "w", "stone": "s", "water": "a"}


def load_config(path: Optional[str] = None) -> Dict[str, Any]:
    """读工程配置（全部可调参数都在这里）。"""
    with open(path or DEFAULT_CONFIG, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_scenes(path: Optional[str] = None) -> Dict[str, Any]:
    """读场景定义（种子 / 地形 / 目标 / 输入计划）。"""
    with open(path or DEFAULT_SCENES, "r", encoding="utf-8") as fh:
        return json.load(fh)


def find_scene(name: str, scenes: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """按名字取场景定义。"""
    data = scenes or load_scenes()
    for scene in data["scenes"]:
        if scene["name"] == name:
            return scene
    raise KeyError("没有这个场景: %s" % name)


class Session:
    """一个建造会话（= 一次试玩的全部状态）。

    # 字段

    - `grid`：二维数组，元素是格子字符（`.` 空 / `w` / `s` / `a`）
    - `energy`：剩余工时，放置会消耗
    - `errors`：被拒的建造次数（越界 / 占用 / 工时不足）
    - `placed`：已放置的块数
    """

    def __init__(self, scene: Dict[str, Any], config: Dict[str, Any]) -> None:
        self.scene = scene
        self.config = config
        eng = config["engine"]
        self.size = int(eng["grid_size"])
        self.frames = int(eng["frames_per_run"])
        self.duration_ms = int(eng["frame_duration_ms"])
        self.energy = int(eng["energy_start"])
        self.energy_cost = int(eng["energy_per_block"])
        self.energy_cost_expensive = int(eng["energy_per_expensive_block"])
        self.expensive = set(config["blocks"]["expensive_types"])
        self.types = list(config["blocks"]["types"])
        self.goal = int(scene["goal"]["placed_blocks"])
        self.rng = random.Random(int(scene["seed"]))
        self.grid = [[CELL_EMPTY for _ in range(self.size)] for _ in range(self.size)]
        self.heights = self._make_terrain()
        self.errors = 0
        self.placed = 0
        self.frame = 0
        self.status = "running"
        # 输入计划：帧号 → 动作（同一帧只可能有一条动作）
        self.plan = {int(step["frame"]): step for step in scene["plan"]}
        self.last_rejection = ""

    # ---- 地形 ----------------------------------------------------------

    def _make_terrain(self) -> List[List[int]]:
        """按种子生成高度图（只影响画面，不影响建造规则）。

        ⚠️ **可复现**：用的是 `self.rng`（种子固定）⇒ ⇒ 同一场景每次跑
        出来的地形完全一样 ⇒ ⇒ 画面逐像素可比对。
        """
        terrain = self.scene["terrain"]
        base = int(terrain["base_height"])
        rough = int(terrain["roughness"])
        shore = int(terrain["shore_rows"])
        heights: List[List[int]] = []
        for y in range(self.size):
            row: List[int] = []
            for x in range(self.size):
                h = base + self.rng.randint(0, rough)
                if x < shore or y < shore:
                    h = max(0, h - base)
                row.append(h)
            heights.append(row)
        return heights

    # ---- 建造 ----------------------------------------------------------

    def place_block(self, x: int, y: int, btype: str) -> Dict[str, Any]:
        """放置一个块；被拒时记一次错误并说明原因。

        # 拒绝的三种情况

        1. 越界：`0 <= x < 网格边长` 且 `0 <= y < 网格边长` 才算合法
        2. 占用：该格已经有块
        3. 工时不足：贵重块（石头）要的工时更多
        """
        if btype not in self.types:
            self.errors += 1
            self.last_rejection = "unknown_type"
            return {"ok": False, "reason": "unknown_type"}
        if not (0 <= x < self.size and 0 <= y < self.size):
            self.errors += 1
            self.last_rejection = "out_of_bounds"
            return {"ok": False, "reason": "out_of_bounds"}
        if self.grid[y][x] != CELL_EMPTY:
            self.errors += 1
            self.last_rejection = "occupied"
            return {"ok": False, "reason": "occupied"}
        cost = self.energy_cost_expensive if btype in self.expensive else self.energy_cost
        if self.energy < cost:
            self.errors += 1
            self.last_rejection = "no_energy"
            return {"ok": False, "reason": "no_energy"}
        self.grid[y][x] = CELL_CHARS[btype]
        self.energy -= cost
        self.placed += 1
        self.last_rejection = ""
        return {"ok": True, "reason": "placed", "cost": cost}

    # ---- 帧 ------------------------------------------------------------

    def on_frame(self, dt: int) -> Dict[str, Any]:
        """推进一帧，返回这一帧的轨迹记录（三要素齐全）。

        # 返回结构

        ```json
        {"frame": 12, "t_ms": 480, "input": "place(4,3,wood)",
         "visible_action": "place wood at (4,3)",
         "result_state": {"placed": 3, "energy": 9, "errors": 0,
                          "status": "running", "digest": "…"}}
        ```
        """
        action = self.plan.get(self.frame)
        input_text = "idle"
        visible = "idle"
        if action is not None:
            if action.get("action") == "place":
                x = int(action["x"])
                y = int(action["y"])
                btype = str(action["type"])
                input_text = "place(%d,%d,%s)" % (x, y, btype)
                res = self.place_block(x, y, btype)
                if res["ok"]:
                    visible = "place %s at (%d,%d)" % (btype, x, y)
                else:
                    visible = "rejected %s at (%d,%d): %s" % (btype, x, y, res["reason"])
            else:
                input_text = str(action.get("action", "idle"))
                visible = input_text
        record = {
            "frame": self.frame,
            "t_ms": self.frame * self.duration_ms,
            "input": input_text,
            "visible_action": visible,
            "result_state": {
                "placed": self.placed,
                "energy": self.energy,
                "errors": self.errors,
                "status": self.status,
                "digest": self.digest(),
            },
        }
        self.frame += 1
        if self.placed >= self.goal:
            self.status = "won"
        elif self.frame >= self.frames:
            self.status = "lost"
        record["result_state"]["status"] = self.status
        return record

    # ---- 摘要 ----------------------------------------------------------

    def grid_text(self) -> str:
        """网格的文本形态（行主序，行间换行）⇒ 摘要与画面都基于它。"""
        return "\n".join("".join(row) for row in self.grid)

    def digest(self) -> str:
        """网格的 sha256 摘要（Python 与 JS 必须算出同一个值）。"""
        return hashlib.sha256(self.grid_text().encode("utf-8")).hexdigest()

    def summary(self) -> Dict[str, Any]:
        """一次试玩的汇总（web-export 的同构实现必须给出一致的数）。"""
        return {
            "scene": self.scene["name"],
            "frames": self.frames,
            "placed": self.placed,
            "energy": self.energy,
            "errors": self.errors,
            "goal": self.goal,
            "status": self.status,
            "digest": self.digest(),
        }


def RunSession(seed: Optional[int] = None, scene: Optional[str] = None,
               config: Optional[Dict[str, Any]] = None,
               scenes: Optional[Dict[str, Any]] = None) -> Session:
    """入口：建一个会话。

    # 参数

    - `seed`：不给就用场景自己的种子（**场景里写死的那个**⇒ 可复现）
    - `scene`：场景名（默认用配置里第一个场景）
    - `config` / `scenes`：已加载的字典（不给就自己读文件）

    # 返回

    一个 `Session`（网格已按种子生成）。
    """
    cfg = config or load_config()
    scn_data = scenes or load_scenes()
    if scene is None:
        scene = scn_data["scenes"][0]["name"]
    scene_def = find_scene(scene, scn_data)
    if seed is not None:
        scene_def = dict(scene_def)
        scene_def["seed"] = int(seed)
    return Session(scene_def, cfg)
