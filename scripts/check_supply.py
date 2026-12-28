#!/usr/bin/env python3
"""check_supply.py — validate tower-defense/supply-capacity.md (acceptance #3).

Required numeric fields:
  月可供量 (monthly_units) > 0
  单套交付周期 (lead_time_days) > 0
  当前单交付 (current_order_units) == 1
  交付后免费修订 (revision_rounds) >= 0
  最大并行订单 (max_parallel_orders) >= 1

Run: python3 scripts/check_supply.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "tower-defense" / "supply-capacity.md"

FIELD_MAP = {
    "月可供量": "monthly_units",
    "单套交付周期": "lead_time_days",
    "当前单交付": "current_order_units",
    "交付后免费修订": "revision_rounds",
    "最大并行订单": "max_parallel_orders",
    "单套轨迹帧数": "trajectory_frames",
}


def parse_supply_table(path: Path = DEFAULT_PATH) -> dict[str, float]:
    data: dict[str, float] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 3:
            continue
        key = cells[0]
        if key in FIELD_MAP:
            raw = cells[1].replace(",", "")
            try:
                data[FIELD_MAP[key]] = float(raw)
            except ValueError:
                data[FIELD_MAP[key]] = float("nan")
    return data


def check_supply(path: Path = DEFAULT_PATH) -> tuple[dict[str, float], list[str]]:
    errors: list[str] = []
    if not path.exists():
        return {}, [f"missing file: {path}"]
    data = parse_supply_table(path)
    for field, key in FIELD_MAP.items():
        if key not in data:
            errors.append(f"missing field: {field}")
            continue
        value = data[key]
        if value != value:  # NaN
            errors.append(f"non-numeric value for {field}")
    if not errors:
        if data["monthly_units"] <= 0:
            errors.append("月可供量 must be > 0")
        if data["lead_time_days"] <= 0:
            errors.append("单套交付周期 must be > 0")
        if data["current_order_units"] != 1:
            errors.append("当前单交付 must be 1")
        if data["revision_rounds"] < 0:
            errors.append("交付后免费修订 must be >= 0")
        if data["max_parallel_orders"] < 1:
            errors.append("最大并行订单 must be >= 1")
        if int(data["trajectory_frames"]) <= 0:
            errors.append("单套轨迹帧数 must be > 0")
    return data, errors


def main() -> int:
    data, errors = check_supply()
    if errors:
        for err in errors:
            print("ERROR:", err)
        return 1
    print(
        "OK monthly_units=%g lead_time_days=%g current_order_units=%g "
        "revision_rounds=%g max_parallel_orders=%g trajectory_frames=%g"
        % (
            data["monthly_units"],
            data["lead_time_days"],
            data["current_order_units"],
            data["revision_rounds"],
            data["max_parallel_orders"],
            data["trajectory_frames"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
