#!/usr/bin/env bash
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERIFIER_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd "$VERIFIER_DIR/.." && pwd)"
BASELINE="${BASELINE:-$REPO_ROOT/workspace}"
PORT=18081
API_PORT=13001
BROWSER=""
ONLY=""
ENGINE="browser"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --baseline|--workspace)
      BASELINE="$2"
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
    --browser)
      BROWSER="$2"
      shift 2
      ;;
    --engine)
      ENGINE="$2"
      shift 2
      ;;
    --only)
      ONLY="$2"
      shift 2
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

VARIANT_PASSED=0
VARIANT_FAILED=0

json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

# run_variant <variant-name> <expected: pass|fail> <patch-file>...
run_variant() {
  local variant="$1"
  local expected="$2"
  shift 2
  local patches=("$@")

  if [ -n "$ONLY" ] && [[ "$variant" != *"$ONLY"* ]]; then
    return 0
  fi

  local slug
  slug="$(printf '%s' "$variant" | tr '/ ' '__')"
  local variant_dir="${TMP_ROOT}/${slug}"
  local ws="${variant_dir}/ws"
  mkdir -p "$variant_dir"
  cp -a "$BASELINE" "$ws"
  rm -rf "${ws}/.run" "${ws}/node_modules"

  local apply_error=""
  for patch_file in "${patches[@]}"; do
    if ! patch -p1 --batch --forward -d "$ws" < "$patch_file" > "${variant_dir}/patch.log" 2>&1; then
      apply_error="patch_failed:${patch_file}"
      break
    fi
  done

  local out_file="${variant_dir}/functional.out"
  local exit_code=0
  if [ -z "$apply_error" ]; then
    if [ "$ENGINE" = "offline" ]; then
      node "$SCRIPT_DIR/offline.mjs" --workspace "$ws" > "$out_file" 2>&1 || exit_code=$?
    else
      node "$SCRIPT_DIR/functional.mjs" \
        --workspace "$ws" --port "$PORT" --api-port "$API_PORT" \
        ${BROWSER:+--browser "$BROWSER"} > "$out_file" 2>&1 || exit_code=$?
    fi
  else
    echo "apply_error=${apply_error}" > "$out_file"
  fi

  local passed failed detected ok
  passed="$(grep -c '^CHECK PASS ' "$out_file" || true)"
  failed="$(grep -c '^CHECK FAIL ' "$out_file" || true)"
  local total=$((passed + failed))

  if [ "$expected" = "fail" ]; then
    if [ "$total" -eq 10 ] && [ "$failed" -gt 0 ]; then detected=true; else detected=false; fi
    if [ "$detected" = "true" ]; then ok=true; else ok=false; fi
  else
    detected=false
    if [ "$total" -eq 10 ] && [ "$failed" -eq 0 ]; then ok=true; else ok=false; fi
  fi

  local failed_ids
  failed_ids="$(grep '^CHECK FAIL ' "$out_file" | awk '{print $3}' | paste -sd ',' - || true)"
  local failed_json=""
  if [ -n "$failed_ids" ]; then
    failed_json=",\"failed_checks\":["
    local first=1
    IFS=',' read -r -a id_array <<< "$failed_ids"
    for id in "${id_array[@]}"; do
      if [ "$first" -eq 0 ]; then failed_json+=","; fi
      failed_json+="\"$(json_escape "$id")\""
      first=0
    done
    failed_json+="]"
  fi

  local error_json=""
  if [ -n "$apply_error" ]; then
    error_json=",\"error\":\"$(json_escape "$apply_error")\""
  fi

  echo "VARIANT {\"variant\":\"$(json_escape "$variant")\",\"expected\":\"${expected}\",\"passed\":${passed},\"failed\":${failed},\"detected\":${detected},\"ok\":${ok}${failed_json}${error_json}}"

  if [ "$ok" = "true" ]; then
    VARIANT_PASSED=$((VARIANT_PASSED + 1))
  else
    VARIANT_FAILED=$((VARIANT_FAILED + 1))
    echo "--- functional output for failed variant: ${variant} ---"
    tail -n 20 "$out_file" | sed 's/^/    /'
  fi
}

test_correct_implementations_pass() {
  run_variant "canonical-reference" "pass" \
    "$REPO_ROOT/reference-solution/css.patch" \
    "$REPO_ROOT/reference-solution/menu.patch" \
    "$REPO_ROOT/reference-solution/clipboard.patch"
  run_variant "correct/alt" "pass" \
    "$VERIFIER_DIR/fixtures/correct/alt.patch"
}

test_bypass_variants_detected() {
  local patch_file
  for patch_file in "$VERIFIER_DIR"/fixtures/bypass/*.patch; do
    [ -e "$patch_file" ] || continue
    case "$(basename "$patch_file")" in
      ._*) continue ;;
    esac
    local name
    name="$(basename "$patch_file" .patch)"
    run_variant "bypass/${name}" "fail" "$patch_file"
  done
}

test_correct_implementations_pass
test_bypass_variants_detected

TOTAL_VARIANTS=$((VARIANT_PASSED + VARIANT_FAILED))
echo "[regression] summary: ${VARIANT_PASSED} passed, ${VARIANT_FAILED} failed (total ${TOTAL_VARIANTS} variants)"
if [ "$VARIANT_FAILED" -gt 0 ]; then
  exit 1
fi
exit 0
