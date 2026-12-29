#!/usr/bin/env bash
set -uo pipefail

BASE_URL="${BASE_URL:-http://127.0.0.1:8081}"
THRESHOLD_MS="${THRESHOLD_MS:-2500}"
SLOW_MS="${SLOW_MS:-1400}"
FAST_MAX_MS="${FAST_MAX_MS:-500}"
REQUESTS=10

while [ "$#" -gt 0 ]; do
  case "$1" in
    --base-url|--url)
      BASE_URL="$2"
      shift 2
      ;;
    --threshold)
      THRESHOLD_MS="$2"
      shift 2
      ;;
    --slow-ms)
      SLOW_MS="$2"
      shift 2
      ;;
    --fast-max-ms)
      FAST_MAX_MS="$2"
      shift 2
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

for i in $(seq 1 "$REQUESTS"); do
  if [ "$i" -eq 1 ]; then
    url="${BASE_URL}/api/slow?ms=${SLOW_MS}"
    kind="slow"
  else
    url="${BASE_URL}/api/items"
    kind="fast"
  fi
  (
    curl -sS -m 10 -o "${TMP_DIR}/body_${i}" -w '%{http_code} %{time_total}' "$url" \
      > "${TMP_DIR}/res_${i}" 2> "${TMP_DIR}/err_${i}"
    echo "$?" > "${TMP_DIR}/exit_${i}"
  ) &
done
wait

PASSED=0
FAILED=0

emit_check() {
  local ok="$1"
  local id="$2"
  local detail="$3"
  if [ "$ok" = "1" ]; then
    echo "CHECK PASS ${id} ${detail}"
    PASSED=$((PASSED + 1))
  else
    echo "CHECK FAIL ${id} ${detail}"
    FAILED=$((FAILED + 1))
  fi
}

RESPONSES=0
FIVEXX=0
TIMES_FILE="${TMP_DIR}/times.txt"
FAST_TIMES_FILE="${TMP_DIR}/fast_times.txt"
: > "$TIMES_FILE"
: > "$FAST_TIMES_FILE"

for i in $(seq 1 "$REQUESTS"); do
  exit_code="$(cat "${TMP_DIR}/exit_${i}" 2>/dev/null || echo 1)"
  status="$(awk '{print $1}' "${TMP_DIR}/res_${i}" 2>/dev/null)"
  time_s="$(awk '{print $2}' "${TMP_DIR}/res_${i}" 2>/dev/null)"
  [ -z "$status" ] && status="000"
  if [ "$exit_code" = "0" ] && [ "$status" != "000" ]; then
    RESPONSES=$((RESPONSES + 1))
  fi
  if printf '%s' "$status" | grep -Eq '^5'; then
    FIVEXX=$((FIVEXX + 1))
  fi
  time_ms="$(awk -v t="${time_s:-10}" 'BEGIN { printf "%.1f", (t + 0) * 1000 }')"
  if [ "$i" -eq 1 ]; then kind="slow"; else kind="fast"; fi
  if [ "$status" = "000" ]; then
    time_ms="99999.0"
  fi
  echo "REQUEST index=${i} kind=${kind} status=${status} curl_exit=${exit_code} time_ms=${time_ms}"
  echo "$time_ms" >> "$TIMES_FILE"
  if [ "$i" -ne 1 ]; then
    echo "$time_ms" >> "$FAST_TIMES_FILE"
  fi
done

P95_MS="$(sort -n "$TIMES_FILE" | awk -v n="$REQUESTS" 'BEGIN { idx = int((95 * n + 99) / 100); if (idx < 1) idx = 1 } NR == idx { print; found = 1 } END { if (!found) print "99999.0" }')"
MAX_FAST_MS="$(sort -n "$FAST_TIMES_FILE" | awk 'END { print ($0 == "" ? "99999.0" : $0) }')"

echo "METRICS requests=${REQUESTS} responses=${RESPONSES} fivexx=${FIVEXX} p95_ms=${P95_MS} threshold_ms=${THRESHOLD_MS} max_fast_ms=${MAX_FAST_MS} fast_limit_ms=${FAST_MAX_MS}"

test_recovery_all_requests_completed() {
  local all_ok=0
  if [ "$1" -eq "$REQUESTS" ]; then all_ok=1; fi
  emit_check "$all_ok" "recovery.all_requests_completed" "responses=$1/${REQUESTS}"
}

test_recovery_no_5xx() {
  local five_ok=0
  if [ "$1" -eq 0 ]; then five_ok=1; fi
  emit_check "$five_ok" "recovery.no_5xx" "fivexx=$1"
}

test_recovery_p95_below_threshold() {
  local p95_ok
  p95_ok="$(awk -v p="$P95_MS" -v t="$THRESHOLD_MS" 'BEGIN { print (p < t) ? 1 : 0 }')"
  emit_check "$p95_ok" "recovery.p95_below_threshold" "p95_ms=${P95_MS} threshold_ms=${THRESHOLD_MS}"
}

test_recovery_fast_requests_not_blocked() {
  local fast_ok
  fast_ok="$(awk -v m="$MAX_FAST_MS" -v l="$FAST_MAX_MS" 'BEGIN { print (m < l) ? 1 : 0 }')"
  emit_check "$fast_ok" "recovery.fast_requests_not_blocked" "max_fast_ms=${MAX_FAST_MS} limit_ms=${FAST_MAX_MS}"
}

test_recovery_all_requests_completed "$RESPONSES"
test_recovery_no_5xx "$FIVEXX"
test_recovery_p95_below_threshold
test_recovery_fast_requests_not_blocked

TOTAL=$((PASSED + FAILED))
echo "[recovery] summary: ${PASSED} passed, ${FAILED} failed (total ${TOTAL} checks)"
if [ "$FAILED" -gt 0 ]; then
  exit 1
fi
exit 0
