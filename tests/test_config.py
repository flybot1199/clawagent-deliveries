import ast
import json
from pathlib import Path

from game.config import ENV_MAP, load_config

ROOT = Path(__file__).resolve().parent.parent
SCANNED_GAME_MODULES = [
    "game/engine.py",
    "game/render.py",
    "game/recorder.py",
    "game/scenes.py",
    "game/scripts.py",
    "game/repro.py",
]
ALLOWED_NUMERIC_LITERALS = {0, 1}


def numeric_literal_violations(source):
    tree = ast.parse(source)
    violations = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool)
            and node.value not in ALLOWED_NUMERIC_LITERALS
        ):
            violations.append((node.lineno, node.value))
    return violations


def test_env_override_and_precedence(tmp_path):
    default = load_config(environ={})
    assert default.get("tick_rate_ms") == 100
    assert default.source("tick_rate_ms") == "default:config/default.json"

    cfg_file = tmp_path / "override.json"
    cfg_file.write_text(
        json.dumps({"tick_rate_ms": 200, "score_unit": 77, "max_turns": 12}),
        encoding="utf-8",
    )
    env = {
        "OF_CONFIG": str(cfg_file),
        "OF_TICK_RATE_MS": "250",
        "OF_SCORE_UNIT": "88",
        "OF_VIEWER_PORT": "19999",
    }
    cfg = load_config(environ=env)
    assert cfg.get("tick_rate_ms") == 250
    assert cfg.source("tick_rate_ms") == "env:OF_TICK_RATE_MS"
    assert cfg.get("score_unit") == 88
    assert cfg.get("max_turns") == 12
    assert cfg.source("max_turns") == "file"
    assert cfg.get("viewer_port") == 19999
    assert default.get("tick_rate_ms") == 100


def test_rollback_values_match_defaults():
    defaults = json.loads((ROOT / "config" / "default.json").read_text(encoding="utf-8"))
    cfg = load_config(environ={})
    order_doc = (ROOT / "docs" / "orders" / "16753.md").read_text(encoding="utf-8")
    for env_name, key in ENV_MAP.items():
        assert cfg.rollback_value(key) == defaults[key]
        assert f"`{env_name}`" in order_doc, env_name
        assert str(defaults[key]) in order_doc, key
    assert "回滚" in order_doc
    assert "重启" in order_doc


def test_ast_no_hardcoded_tunables():
    for rel in SCANNED_GAME_MODULES:
        source = (ROOT / rel).read_text(encoding="utf-8")
        assert numeric_literal_violations(source) == [], rel
    engine_src = (ROOT / "game" / "engine.py").read_text(encoding="utf-8")
    assert 'cfg.get("energy_cap")' in engine_src
    assert 'cfg.get("score_unit")' in engine_src
    recorder_src = (ROOT / "game" / "recorder.py").read_text(encoding="utf-8")
    assert 'cfg.get("tick_rate_ms")' in recorder_src
    order_doc = (ROOT / "docs" / "orders" / "16753.md").read_text(encoding="utf-8")
    assert "AST" in order_doc


def test_ast_scanner_detects_planted_literal():
    assert numeric_literal_violations("def f():\n    return 12\n") == [(2, 12)]
    assert numeric_literal_violations("def f():\n    return 0\n") == []
    assert numeric_literal_violations("def f():\n    return True\n") == []
