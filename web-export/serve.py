#!/usr/bin/env python3
"""《岛建日志》——HTML5 兜底构建的本地服务器。

# 用法

```bash
python3 web-export/serve.py            # 用 config.json 里写的端口
python3 web-export/serve.py --port 9000
```

# 干什么用的

评审拿到仓库后，只要一条命令就能在浏览器里玩一遍：

```bash
python3 web-export/serve.py
# 然后打开 http://127.0.0.1:8907/web-export/index.html
```

# 为什么自带一个服务器

评审的机器不一定有 Node ⇒ ⇒ 兜底构建必须**只用 Python 标准库**就能跑起来
（`http.server` 就够）⇒ ⇒ 端口写在 `config.json` 的 `web.port`，
`README.md` 里写的是同一个端口 ⇒ ⇒ 「按 README 命令启动」这条验收能过。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="《岛建日志》HTML5 兜底构建的本地服务器")
    p.add_argument("--port", type=int, default=None, help="端口（默认用 config.json 的 web.port）")
    p.add_argument("--host", default=None, help="监听地址（默认用 config.json 的 web.host）")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    config = engine.load_config()
    host = args.host or config["web"]["host"]
    port = args.port or int(config["web"]["port"])
    import http.server

    handler = http.server.SimpleHTTPRequestHandler
    os.chdir(ROOT)

    class Handler(handler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=ROOT, **kw)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, fmt, *args):  # 安静一点
            pass

    # ⚠️ **用 HTTPServer（不是裸 TCPServer）**：它带 `allow_reuse_address`
    # ⇒ ⇒ 上一次刚退出时端口还在 TIME_WAIT 也能马上再绑 ⇒ ⇒ 「连着跑两次
    # 验收测试」不会因为端口占用而假失败。
    with http.server.HTTPServer((host, port), Handler) as httpd:
        print("《岛建日志》HTML5 兜底构建：http://%s:%d/web-export/index.html" % (host, port),
              flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
