// 《岛建日志》——浏览器侧的工程配置。
//
// ⚠️ **本文件是生成的**（`python3 scripts/build_web_config.py`）⇒ ⇒ 别手改
// ⇒ ⇒ 改 `island-builder/config.json`，然后重新生成 ⇒ ⇒
// ⇒ `scripts/verify_config.py` 会核对两份是否一致。

var ISLAND_CONFIG = {
  "_说明": "全部可调参数集中在这里；island-builder/*.py 与 web-export/*.js 里不得出现硬编码数值（scripts/verify_config.py 会扫）。改这个文件即可改行为，无需改代码。",
  "blocks": {
    "expensive_types": [
      "stone"
    ],
    "labels": {
      "stone": "石料",
      "water": "水渠",
      "wood": "原木"
    },
    "types": [
      "wood",
      "stone",
      "water"
    ]
  },
  "engine": {
    "alignment_tolerance_ms": 33.0,
    "energy_per_block": 1,
    "energy_per_expensive_block": 2,
    "energy_start": 36,
    "fps": 25,
    "frame_duration_ms": 40,
    "frames_per_run": 180,
    "grid_size": 16,
    "max_missing_frames": 50
  },
  "paths": {
    "assets_dir": "island-builder/assets",
    "frames_dir": "trajectory/frames",
    "order_doc": "docs/orders/16744.md",
    "scenes_file": "island-builder/scenes.json",
    "trajectory_dir": "trajectory"
  },
  "recorder": {
    "events_file": "events.jsonl",
    "mpc_file": "run-001.mpc",
    "timecode_fps": 25
  },
  "render": {
    "background": [
      10,
      14,
      22
    ],
    "cell_padding": 1,
    "frame_height": 120,
    "frame_width": 160,
    "grid_line": [
      46,
      62,
      58
    ],
    "hud": {
      "ink": [
        214,
        226,
        214
      ],
      "text": "ISLAND LOG"
    },
    "palette": {
      "stone": [
        140,
        146,
        158
      ],
      "water": [
        58,
        118,
        190
      ],
      "wood": [
        176,
        122,
        68
      ]
    },
    "terrain": [
      26,
      42,
      38
    ]
  },
  "supply": {
    "monthly_sets": 5,
    "per_set_days": 1.1,
    "revision_rounds": 2
  },
  "web": {
    "host": "127.0.0.1",
    "port": 8907
  }
};

if (typeof module !== 'undefined' && module.exports) {
  module.exports = ISLAND_CONFIG;
}
