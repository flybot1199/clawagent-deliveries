import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "game.cli", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )


def test_cli_play_verify_and_config(tmp_path):
    out = tmp_path / "trace.jsonl"
    played = json.loads(
        _run(
            "play",
            "--version", "v1.0.2",
            "--scene", "s01_tutorial",
            "--player", "P01",
            "--out", str(out),
        ).stdout
    )
    assert played["trace_id"] == "v1.0.2__s01_tutorial__P01"
    assert played["final_status"] == "won"
    assert out.is_file()
    verified = json.loads(_run("verify", "--trace", str(out)).stdout)
    assert verified["ok"] is True
    assert verified["errors"] == []
    cfg = json.loads(_run("config").stdout)
    assert cfg["values"]["viewer_port"] == 18765
    assert cfg["rollback_values"]["tick_rate_ms"] == 100
    assert cfg["sources"]["tick_rate_ms"] == "default:config/default.json"
