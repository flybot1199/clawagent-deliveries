#!/usr/bin/env python3
"""serve_web.py — serve tower-defense/ over HTTP for the web-export build.

Default port is 8137 (documented in tower-defense/README.md); override with
--port or the PORT environment variable.

URL: http://127.0.0.1:8137/web-export/index.html
Run: python3 scripts/serve_web.py
"""

from __future__ import annotations

import argparse
import functools
import http.server
import os
import socketserver
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PORT = 8137
DEFAULT_BIND = "127.0.0.1"


def make_handler(directory: Path):
    return functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve tower-defense web-export")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", DEFAULT_PORT)))
    parser.add_argument("--bind", default=DEFAULT_BIND)
    parser.add_argument("--directory", default=str(ROOT / "tower-defense"))
    args = parser.parse_args()
    directory = Path(args.directory)

    class ReusableTCPServer(socketserver.TCPServer):
        allow_reuse_address = True

    with ReusableTCPServer((args.bind, args.port), make_handler(directory)) as httpd:
        print(f"Serving {directory} at http://{args.bind}:{args.port}/web-export/index.html (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
