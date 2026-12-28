"""Command line entry points for the Orbit Forge delivery."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .recorder import record_trace, trace_to_text
from .repro import run_repro


def _print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2))


def cmd_play(args):
    cfg = load_config(args.config)
    trace = record_trace(args.version, args.scene, args.player, cfg=cfg)
    text = trace_to_text(trace)
    out_path = Path(args.out) if args.out else None
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    meta = trace["meta"]
    _print_json(
        {
            "trace_id": meta["trace_id"],
            "version": meta["version"],
            "scene_id": meta["scene_id"],
            "player_id": meta["player_id"],
            "ticks": meta["ticks"],
            "event_count": meta["event_count"],
            "final_status": meta["final_status"],
            "final_score": meta["final_score"],
            "final_turn": meta["final_turn"],
            "out": args.out or None,
        }
    )
    return 0


def cmd_verify(args):
    from delivery.validate import verify_trace_file

    result = verify_trace_file(args.trace)
    _print_json(result)
    return 0 if result["ok"] else 1


def cmd_repro(args):
    cfg = load_config(args.config)
    version = args.version
    result = run_repro(args.repro_func, cfg=cfg, version=version) if version else run_repro(args.repro_func, cfg=cfg)
    _print_json(result)
    return 0


def cmd_config(args):
    cfg = load_config(args.config)
    payload = {
        "values": cfg.to_dict(),
        "sources": cfg.to_sources(),
        "rollback_values": {key: cfg.rollback_value(key) for key in cfg.to_dict()},
    }
    _print_json(payload)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m game.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p_play = sub.add_parser("play", help="record a playtrace")
    p_play.add_argument("--version", required=True)
    p_play.add_argument("--scene", required=True)
    p_play.add_argument("--player", required=True)
    p_play.add_argument("--out", default=None)
    p_play.add_argument("--config", default=None)
    p_play.set_defaults(func=cmd_play)

    p_verify = sub.add_parser("verify", help="verify a trace file")
    p_verify.add_argument("--trace", required=True)
    p_verify.set_defaults(func=cmd_verify)

    p_repro = sub.add_parser("repro", help="run a bug reproduction")
    p_repro.add_argument("--func", dest="repro_func", required=True)
    p_repro.add_argument("--version", default=None)
    p_repro.add_argument("--config", default=None)
    p_repro.set_defaults(func=cmd_repro)

    p_cfg = sub.add_parser("config", help="show effective config and rollback values")
    p_cfg.add_argument("--config", default=None)
    p_cfg.set_defaults(func=cmd_config)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
