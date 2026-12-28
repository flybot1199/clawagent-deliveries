import json
import socket
import threading
from pathlib import Path
from urllib.request import urlopen

from game.config import load_config
from viewer.server import create_server

ROOT = Path(__file__).resolve().parent.parent


def _free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def test_viewer_default_port_matches_documented_url():
    cfg = load_config(environ={})
    assert cfg.get("viewer_host") == "127.0.0.1"
    assert cfg.get("viewer_port") == 18765
    doc = (ROOT / "docs" / "orders" / "16753.md").read_text(encoding="utf-8")
    assert "http://127.0.0.1:18765" in doc
    assert "OF_VIEWER_PORT" in doc


def test_viewer_health_and_trace_endpoints():
    cfg = load_config(environ={})
    server = create_server(cfg=cfg)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address
        assert host == "127.0.0.1"
        assert port == 18765
        base = f"http://127.0.0.1:{port}"
        health = json.loads(urlopen(f"{base}/health", timeout=5).read())
        assert health == {
            "status": "ok",
            "service": "order-16753-delivery",
            "order_id": "16753",
            "host": "127.0.0.1",
            "port": 18765,
        }
        traces = json.loads(urlopen(f"{base}/api/traces", timeout=5).read())
        assert traces["count"] == 20
        detail = json.loads(
            urlopen(f"{base}/api/traces/v1.0.2__s04_endgame__P01", timeout=5).read()
        )
        assert detail["meta"]["trace_id"] == "v1.0.2__s04_endgame__P01"
        assert len(detail["events"]) == detail["meta"]["event_count"]
        svg = urlopen(f"{base}/frame/v1.0.2__s04_endgame__P01/1.svg", timeout=5).read().decode()
        assert svg.startswith("<svg")
        assert "s04_endgame" in svg
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_viewer_port_env_override():
    port = _free_port()
    cfg = load_config(environ={"OF_VIEWER_PORT": str(port)})
    server = create_server(cfg=cfg)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert server.server_address[1] == port
        health = json.loads(
            urlopen(f"http://127.0.0.1:{port}/health", timeout=5).read()
        )
        assert health["port"] == port
        assert health["host"] == "127.0.0.1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
