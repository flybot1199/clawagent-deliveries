#!/usr/bin/env bash
# Offline check of the reference solution: copies the pristine workspace,
# applies reference-solution/{css,menu,clipboard}.patch in order and runs the
# full verifier suite with the zero-dependency offline engine (no Playwright,
# no network). Expected result: all 29 workspace checks pass, exit 0.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERIFIER_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$VERIFIER_DIR/.." && pwd)"

TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

WS="$TMP_ROOT/ws"
cp -a "$REPO_ROOT/workspace" "$WS"
# mktemp -d 建的是 0700 目录；nginx 以 root 启动时 worker 会降权到 www-data
# （非 root 运行时同理降权到当前用户）⇒ worker 穿不过 0700 的父目录读不到
# app/index.html ⇒ health.coldN.static_index 返回 500（参考解本身是对的）。
# 放开临时目录的读/执行权限，root 与非 root 两种运行方式都成立。
chmod a+rx "$TMP_ROOT"
rm -rf "$WS/.run" "$WS/node_modules"

for name in css menu clipboard; do
  echo "applying reference-solution/${name}.patch"
  if ! patch -p1 --batch --forward -d "$WS" < "$REPO_ROOT/reference-solution/${name}.patch"; then
    echo "failed to apply reference-solution/${name}.patch" >&2
    exit 2
  fi
done

bash "$VERIFIER_DIR/run.sh" --workspace "$WS" --offline --skip-regression
rc=$?
echo "reference-solution offline full-suite exit=${rc}"
exit "$rc"
