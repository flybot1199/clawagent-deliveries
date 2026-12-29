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
