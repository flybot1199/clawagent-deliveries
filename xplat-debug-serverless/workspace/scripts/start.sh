#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_PORT="${WEB_PORT:-8081}"
API_PORT="${API_PORT:-3001}"
RUN_DIR="${RUN_DIR:-$ROOT/.run}"

mkdir -p "$RUN_DIR" "$RUN_DIR/body" "$RUN_DIR/proxy" "$RUN_DIR/fastcgi" "$RUN_DIR/uwsgi" "$RUN_DIR/scgi"

sed \
  -e "s|__RUN_DIR__|$RUN_DIR|g" \
  -e "s|__APP_ROOT__|$ROOT/app|g" \
  -e "s|__WEB_PORT__|$WEB_PORT|g" \
  -e "s|__API_PORT__|$API_PORT|g" \
  "$ROOT/nginx/nginx.conf.template" > "$RUN_DIR/nginx.conf"

PORT="$API_PORT" node "$ROOT/dev-server.mjs" > "$RUN_DIR/api.log" 2>&1 &
echo $! > "$RUN_DIR/api.pid"

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${API_PORT}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.1
done

nginx -p "$RUN_DIR" -c "$RUN_DIR/nginx.conf" -g "daemon off;" > "$RUN_DIR/nginx.stdout.log" 2>&1 &
echo $! > "$RUN_DIR/nginx.pid"

for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${WEB_PORT}/api/health" >/dev/null 2>&1; then
    echo "stack ready: http://127.0.0.1:${WEB_PORT} (api: http://127.0.0.1:${API_PORT})"
    exit 0
  fi
  sleep 0.1
done

echo "stack failed to become ready; see $RUN_DIR/error.log and $RUN_DIR/api.log" >&2
exit 1
