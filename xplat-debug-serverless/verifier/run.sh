#!/usr/bin/env bash
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERIFIER_DIR="$SCRIPT_DIR"
REPO_ROOT="$(cd "$VERIFIER_DIR/.." && pwd)"

WORKSPACE="${WORKSPACE:-$REPO_ROOT/workspace}"
PORT="${XPLAT_PORT:-8081}"
API_PORT="${XPLAT_API_PORT:-3001}"
THRESHOLD_MS="${THRESHOLD_MS:-2500}"
REGRESSION_PORT="${XPLAT_REGRESSION_PORT:-18081}"
REGRESSION_API_PORT="${XPLAT_REGRESSION_API_PORT:-13001}"
RUN_REGRESSION=1
BROWSER=""
LOCAL=0
FORCE_OFFLINE=0

usage() {
  cat <<'EOF'
Usage: bash run.sh [options]
  --local                 run against the local workspace (default; kept for compatibility)
  --workspace PATH        workspace directory to verify (default: ../workspace)
  --port PORT             nginx web port (default: 8081, env XPLAT_PORT)
  --api-port PORT         serverless dev-server port (default: 3001, env XPLAT_API_PORT)
  --threshold MS          recovery P95 threshold in ms (default: 2500, env THRESHOLD_MS)
  --skip-regression       skip fixture regression self-checks
  --browser PATH          chromium executable path (default: playwright-core bundled headless shell)
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --local)
      LOCAL=1
      shift
      ;;
    --workspace)
      WORKSPACE="$2"
      shift 2
      ;;
    --port)
      PORT="$2"
      shift 2
      ;;
    --api-port)
      API_PORT="$2"
      shift 2
      ;;
    --threshold)
      THRESHOLD_MS="$2"
      shift 2
      ;;
    --skip-regression)
      RUN_REGRESSION=0
      shift
      ;;
    --offline)
      FORCE_OFFLINE=1
      shift
      ;;
    --browser)
      BROWSER="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

WORKSPACE="$(cd "$WORKSPACE" 2>/dev/null && pwd || echo "$WORKSPACE")"
WORKSPACE_DISPLAY="$WORKSPACE"
case "$WORKSPACE" in
  "$REPO_ROOT"/*)
    WORKSPACE_DISPLAY="xplat-debug-serverless/${WORKSPACE#"$REPO_ROOT"/}"
    ;;
esac

for tool in node nginx curl patch; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "missing required tool: $tool" >&2
    exit 2
  fi
done

cd "$VERIFIER_DIR"
ENGINE="browser"
if [ "$FORCE_OFFLINE" -eq 1 ]; then
  ENGINE="offline"
elif ! node --input-type=module -e "import { chromium } from 'playwright-core'; import { existsSync } from 'node:fs'; process.exit(existsSync(chromium.executablePath()) ? 0 : 3);" >/dev/null 2>&1; then
  ENGINE="offline"
  echo "[verifier] Playwright/Chromium not installed; falling back to the zero-dependency offline engine (node-vm)." >&2
  echo "[verifier] For real-browser checks: cd verifier && npm ci && npx playwright-core install chromium" >&2
fi
echo "[verifier] functional engine=${ENGINE}"

TMP_DIR="$(mktemp -d)"
STACK_PID=""
cleanup() {
  if [ -n "$STACK_PID" ] && kill -0 "$STACK_PID" 2>/dev/null; then
    kill -TERM "$STACK_PID" 2>/dev/null || true
    wait "$STACK_PID" 2>/dev/null || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

EXIT_CODE=0

echo "=== packaging checks ==="
node "$SCRIPT_DIR/checks/complete.mjs" --repo-root "$REPO_ROOT" > "$TMP_DIR/packaging.out" 2>&1
PACKAGING_EXIT=$?
cat "$TMP_DIR/packaging.out"
[ "$PACKAGING_EXIT" -ne 0 ] && EXIT_CODE=1

echo
echo "=== health checks (5 cold starts) ==="
node "$SCRIPT_DIR/checks/health.mjs" --workspace "$WORKSPACE" --port "$PORT" --api-port "$API_PORT" --runs 5 > "$TMP_DIR/health.out" 2>&1
HEALTH_EXIT=$?
cat "$TMP_DIR/health.out"
[ "$HEALTH_EXIT" -ne 0 ] && EXIT_CODE=1

echo
echo "=== functional + recovery checks (workspace: ${WORKSPACE_DISPLAY}) ==="
node "$SCRIPT_DIR/lib/serve.mjs" --workspace "$WORKSPACE" --port "$PORT" --api-port "$API_PORT" > "$TMP_DIR/stack.out" 2> "$TMP_DIR/stack.err" &
STACK_PID=$!

BASE_URL=""
for _ in $(seq 1 200); do
  if grep -q '^READY ' "$TMP_DIR/stack.out" 2>/dev/null; then
    BASE_URL="$(grep '^READY ' "$TMP_DIR/stack.out" | head -1 | awk '{print $2}')"
    break
  fi
  if ! kill -0 "$STACK_PID" 2>/dev/null; then
    break
  fi
  sleep 0.1
done

if [ -z "$BASE_URL" ]; then
  echo "failed to start nginx/api stack:" >&2
  cat "$TMP_DIR/stack.out" "$TMP_DIR/stack.err" >&2
  exit 2
fi
echo "stack base_url=${BASE_URL}"

if [ "$ENGINE" = "offline" ]; then
  node "$SCRIPT_DIR/checks/offline.mjs" --workspace "$WORKSPACE" > "$TMP_DIR/functional.out" 2>&1
else
  node "$SCRIPT_DIR/checks/functional.mjs" --url "$BASE_URL" ${BROWSER:+--browser "$BROWSER"} > "$TMP_DIR/functional.out" 2>&1
fi
FUNCTIONAL_EXIT=$?
cat "$TMP_DIR/functional.out"
[ "$FUNCTIONAL_EXIT" -ne 0 ] && EXIT_CODE=1

bash "$SCRIPT_DIR/checks/recovery.sh" --base-url "$BASE_URL" --threshold "$THRESHOLD_MS" > "$TMP_DIR/recovery.out" 2>&1
RECOVERY_EXIT=$?
cat "$TMP_DIR/recovery.out"
[ "$RECOVERY_EXIT" -ne 0 ] && EXIT_CODE=1

kill -TERM "$STACK_PID" 2>/dev/null || true
wait "$STACK_PID" 2>/dev/null || true
STACK_PID=""

if [ "$RUN_REGRESSION" -eq 1 ]; then
  echo
  echo "=== regression + correct-alternative fixture checks ==="
  REG_ARGS=(--baseline "$REPO_ROOT/workspace" --port "$REGRESSION_PORT" --api-port "$REGRESSION_API_PORT" --engine "$ENGINE")
  if [ -n "$BROWSER" ]; then
    REG_ARGS+=(--browser "$BROWSER")
  fi
  bash "$SCRIPT_DIR/checks/regression.sh" "${REG_ARGS[@]}" > "$TMP_DIR/regression.out" 2>&1
  REGRESSION_EXIT=$?
  cat "$TMP_DIR/regression.out"
  [ "$REGRESSION_EXIT" -ne 0 ] && EXIT_CODE=1
fi

TOTAL_PASSED=0
TOTAL_FAILED=0
for f in health functional recovery; do
  p="$(grep -c '^CHECK PASS ' "$TMP_DIR/${f}.out" || true)"
  q="$(grep -c '^CHECK FAIL ' "$TMP_DIR/${f}.out" || true)"
  TOTAL_PASSED=$((TOTAL_PASSED + p))
  TOTAL_FAILED=$((TOTAL_FAILED + q))
done
TOTAL_CHECKS=$((TOTAL_PASSED + TOTAL_FAILED))

echo
echo "summary: ${TOTAL_PASSED} passed, ${TOTAL_FAILED} failed (total ${TOTAL_CHECKS} checks)"
if [ "$TOTAL_CHECKS" -ne 29 ]; then
  echo "warning: expected 29 workspace checks, saw ${TOTAL_CHECKS}; a check script may have crashed" >&2
  EXIT_CODE=1
fi
if [ "$TOTAL_FAILED" -gt 0 ]; then
  EXIT_CODE=1
fi

exit "$EXIT_CODE"
