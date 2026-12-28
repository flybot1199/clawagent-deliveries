"""Minimal stdlib HTTP viewer for traces, reviews and SVG screen frames."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from game.config import config_from_dict, load_config
from game.recorder import parse_trace_text
from game.render import render_svg

REPO_ROOT = Path(__file__).resolve().parent.parent
ORDER_ID = "16753"


class DeliveryHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _load_trace_index(delivery_dir):
    manifest = json.loads((delivery_dir / "manifest.json").read_text(encoding="utf-8"))
    traces = []
    for item in manifest["traces"]:
        traces.append(
            {
                "trace_id": item["trace_id"],
                "version": item["version"],
                "scene_id": item["scene_id"],
                "player_id": item["player_id"],
                "final_status": item["final_status"],
                "final_score": item["final_score"],
                "turns": item["turns"],
                "api": f"/api/traces/{item['trace_id']}",
            }
        )
    return manifest, traces


def make_handler():
    class Handler(BaseHTTPRequestHandler):
        server_version = "Order16753Viewer/1.0"

        def log_message(self, fmt, *args):
            if getattr(self.server, "verbose", False):
                super().log_message(fmt, *args)

        def _send(self, status, body, content_type):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status, obj):
            self._send(status, json.dumps(obj, ensure_ascii=False, sort_keys=True), "application/json; charset=utf-8")

        def _trace_path(self, trace_id):
            if "/" in trace_id or ".." in trace_id:
                return None
            path = self.server.delivery_dir / "traces" / f"{trace_id}.jsonl"
            return path if path.is_file() else None

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            if path == "/health":
                self._json(
                    200,
                    {
                        "status": "ok",
                        "service": "order-16753-delivery",
                        "order_id": self.server.manifest["order_id"],
                        "host": self.server.server_address[0],
                        "port": self.server.server_address[1],
                    },
                )
                return
            if path == "/manifest":
                self._send(
                    200,
                    json.dumps(self.server.manifest, ensure_ascii=False, sort_keys=True, indent=2),
                    "application/json; charset=utf-8",
                )
                return
            if path == "/api/traces":
                self._json(200, {"count": len(self.server.traces), "traces": self.server.traces})
                return
            if path.startswith("/api/traces/"):
                trace_id = path[len("/api/traces/"):]
                trace_file = self._trace_path(trace_id)
                if trace_file is None:
                    self._json(404, {"error": "trace_not_found", "trace_id": trace_id})
                    return
                meta, events = parse_trace_text(trace_file.read_text(encoding="utf-8"))
                self._json(200, {"meta": meta, "events": events})
                return
            if path.startswith("/frame/"):
                parts = path[len("/frame/"):].split("/")
                if len(parts) != 2 or not parts[1].endswith(".svg"):
                    self._json(404, {"error": "bad_frame_path"})
                    return
                trace_id = parts[0]
                try:
                    tick = int(parts[1][:-4])
                except ValueError:
                    self._json(404, {"error": "bad_tick"})
                    return
                trace_file = self._trace_path(trace_id)
                if trace_file is None:
                    self._json(404, {"error": "trace_not_found"})
                    return
                meta, events = parse_trace_text(trace_file.read_text(encoding="utf-8"))
                frame = None
                for event in events:
                    if event["kind"] == "screen" and event["tick"] == tick:
                        frame = event["payload"]["frame"]
                        break
                if frame is None:
                    self._json(404, {"error": "frame_not_found"})
                    return
                cfg = config_from_dict(meta["config"])
                self._send(200, render_svg(frame, cfg), "image/svg+xml; charset=utf-8")
                return
            if path == "/":
                items = "".join(
                    f'<li><a href="/api/traces/{t["trace_id"]}">{t["trace_id"]}</a> '
                    f'- {t["version"]} / {t["scene_id"]} / {t["player_id"]} '
                    f'- {t["final_status"]} ({t["final_score"]}) '
                    f'<a href="/frame/{t["trace_id"]}/1.svg">frame@t1</a></li>'
                    for t in self.server.traces
                )
                html = (
                    "<!doctype html><html><head><meta charset='utf-8'>"
                    "<title>Order 16753 Delivery</title></head><body>"
                    f"<h1>Order {self.server.manifest['order_id']} · {self.server.manifest['dataset_title']}</h1>"
                    f"<p>versions={len(self.server.manifest['versions'])} "
                    f"scenes={len(self.server.manifest['scenes'])} "
                    f"traces={len(self.server.traces)} "
                    f"reviews={self.server.manifest['counts']['reviews']} "
                    f"bug_repros={self.server.manifest['counts']['bug_repros']}</p>"
                    f"<ul>{items}</ul>"
                    "<p><a href='/health'>/health</a> · <a href='/manifest'>/manifest</a> · "
                    "<a href='/api/traces'>/api/traces</a></p>"
                    "</body></html>"
                )
                self._send(200, html, "text/html; charset=utf-8")
                return
            self._json(404, {"error": "not_found", "path": path})

    return Handler


def create_server(host=None, port=None, delivery_dir=None, cfg=None, verbose=False):
    cfg = load_config() if cfg is None else cfg
    host = cfg.get("viewer_host") if host is None else host
    port = cfg.get("viewer_port") if port is None else port
    delivery_dir = Path(delivery_dir) if delivery_dir else REPO_ROOT / "delivery" / ORDER_ID
    manifest, traces = _load_trace_index(delivery_dir)
    server = DeliveryHTTPServer((host, port), make_handler())
    server.delivery_dir = delivery_dir
    server.manifest = manifest
    server.traces = traces
    server.cfg = cfg
    server.verbose = verbose
    return server


def serve(host=None, port=None):
    cfg = load_config()
    server = create_server(host=host, port=port, cfg=cfg)
    host, port = server.server_address[0], server.server_address[1]
    print(f"Order 16753 viewer listening on http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m viewer.server")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args(argv)
    serve(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
