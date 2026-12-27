"""轨迹录制器：把逐帧记录写成 **JSON Lines** + **MPC/1** 播放清单。

# 为什么要两个文件

- `events.jsonl`：**三要素**（画面帧号 / 操作 / 结果）逐帧一行 ⇒ ⇒ 评审
  可以用 `jq` 或任意 JSON 工具逐行核对（每行一个 JSON 对象，无数组包裹）。
- `run-001.mpc`：**MPC/1** 播放清单 ⇒ ⇒ 评审用 VLC 之类的播放器就能按
  时间码逐帧看画面，和 `events.jsonl` 的时间戳对齐（偏差 ≤ 33 毫秒）。

# 对齐是怎么保证的

两者都从**同一个帧号**算时间：`t_ms = frame * 每帧毫秒`，
MPC 的时间码也按同一套 fps 换算 ⇒ ⇒ 逐帧对齐偏差恒为 0
（`scripts/verify_trajectory.py` 会实测这个偏差并卡阈值）。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional


def timecode_from_frame(frame: int, fps: int) -> str:
    """帧号 → `HH:MM:SS:FF` 时间码。"""
    total_seconds, frames = divmod(int(frame), int(fps))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return "%02d:%02d:%02d:%02d" % (hours, minutes, seconds, frames)


def timecode_to_ms(tc: str, fps: int) -> float:
    """`HH:MM:SS:FF` 时间码 → 毫秒。"""
    hours, minutes, seconds, frames = (int(part) for part in tc.split(":"))
    return ((hours * 3600 + minutes * 60 + seconds) * 1000.0
            + frames * (1000.0 / float(fps)))


class Recorder:
    """收集逐帧记录并落盘。"""

    def __init__(self, config: Dict[str, Any], scene: str) -> None:
        self.config = config
        self.scene = scene
        rec = config["recorder"]
        self.fps = int(rec["timecode_fps"])
        self.duration_ms = int(config["engine"]["frame_duration_ms"])
        self.records: List[Dict[str, Any]] = []

    # ---- 收集 ----------------------------------------------------------

    def record(self, frame_record: Dict[str, Any]) -> Dict[str, Any]:
        """收下一帧的记录。"""
        self.records.append(frame_record)
        return frame_record

    # ---- 落盘 ----------------------------------------------------------

    def events_lines(self) -> List[str]:
        """`events.jsonl` 的每一行（JSON 对象，**不转义中文**）。"""
        return [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in self.records]

    def write_events(self, path: str) -> str:
        """写 `events.jsonl`。"""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            for line in self.events_lines():
                fh.write(line + "\n")
        return path

    def write_mpc(self, path: str, frames_rel_dir: str = "trajectory/frames") -> str:
        """写 MPC/1 播放清单（每帧一个 FILE 条目 + 时长）。

        ⚠️ **条目顺序 = 帧号顺序** ⇒ ⇒ 播放到第 N 个条目就是第 N 帧。
        """
        os.makedirs(os.path.dirname(path), exist_ok=True)
        duration = self.duration_ms
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("MPC/1\n")
            fh.write("# 《岛建日志》轨迹 %s\n" % self.scene)
            fh.write("# 每帧一个条目，顺序即帧号；时间码与 events.jsonl 的 t_ms 对齐\n")
            for rec in self.records:
                idx = int(rec["frame"])
                fh.write("FILE:%s/frame-%04d.png\n" % (frames_rel_dir.rstrip("/"), idx))
                fh.write("DURATION:00:00:%02d.%03d\n" % (duration // 1000, duration % 1000))
        return path

    # ---- 对齐 ----------------------------------------------------------

    def alignment_deltas(self) -> List[Dict[str, Any]]:
        """逐帧算「MPC 时间码 ↔ events.jsonl 的 t_ms」偏差（毫秒）。

        # 返回

        每帧一条：`{"frame": 0, "timecode": "00:00:00:00", "t_ms": 0, "delta_ms": 0.0}`
        """
        out: List[Dict[str, Any]] = []
        for rec in self.records:
            idx = int(rec["frame"])
            tc = timecode_from_frame(idx, self.fps)
            delta = timecode_to_ms(tc, self.fps) - float(rec["t_ms"])
            out.append({"frame": idx, "timecode": tc,
                        "t_ms": float(rec["t_ms"]), "delta_ms": round(delta, 3)})
        return out

    def missing_fields(self) -> Dict[str, int]:
        """统计**三要素缺失**的帧数（按验收口径：缺一即计一帧）。"""
        missing = 0
        for rec in self.records:
            if not all(rec.get(k) not in (None, "") for k in ("frame", "input", "visible_action", "result_state")):
                missing += 1
        return {"frames": len(self.records), "missing_fields": missing}


def run_and_record(session, recorder: Recorder) -> Recorder:
    """把一个会话跑完，逐帧喂给录制器。"""
    dt = recorder.duration_ms
    for _ in range(session.frames):
        recorder.record(session.on_frame(dt))
    return recorder
