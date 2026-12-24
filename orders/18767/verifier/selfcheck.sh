#!/usr/bin/env bash
# 订单 18767 verifier 自检：
#   初始工作区（initial）        -> 必须失败
#   参考解（reference）          -> 必须通过
#   部分修复（partial）          -> 必须失败
#   替代实现（alternate）        -> 必须通过
#   硬编码规避（gaming）         -> 必须失败
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ITEM_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VERIFY="$SCRIPT_DIR/verify.sh"
PATCH_SOLUTION="$ITEM_ROOT/reference-solution/solution.patch"
PATCH_ALTERNATE="$ITEM_ROOT/reference-solution/alternate.patch"
PATCH_GAMING="$SCRIPT_DIR/mutants/gaming.patch"

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/order18767-selfcheck-XXXXXX")"
cleanup() {
  rm -rf "$TMP_ROOT"
}
trap cleanup EXIT

prepare() {
  local dir="$TMP_ROOT/$1"
  mkdir -p "$dir"
  tar -C "$ITEM_ROOT/workspace" --exclude=node_modules --exclude=dist --exclude=.git -cf - . \
    | tar -C "$dir" -xf -
  echo "$dir"
}

apply_patch() {
  local dir="$1"
  local patch_file="$2"
  (cd "$dir" && patch -p1 --batch --forward --silent -i "$patch_file")
}

FAILED=0

run_case() {
  local name="$1"
  local expected="$2"
  local dir="$3"
  local log="$TMP_ROOT/$name.log"

  set +e
  bash "$VERIFY" --workspace "$dir" >"$log" 2>&1
  local code=$?
  set -e

  local actual="fail"
  if [[ $code -eq 0 ]]; then
    actual="pass"
  fi
  local verdict="OK"
  if [[ "$actual" != "$expected" ]]; then
    verdict="MISMATCH"
    FAILED=1
  fi

  printf '%-10s expected=%-4s actual=%-4s exit=%-3d %s\n' "$name" "$expected" "$actual" "$code" "$verdict"
  grep -E '^ (Test Files|      Tests|     Tests) ' "$log" | sed 's/^/    /' || true

  if [[ "$verdict" != "OK" ]]; then
    echo "---- $name 日志末尾 ----"
    tail -40 "$log"
    echo "------------------------"
  fi
}

# 1) 初始工作区：存在缺陷，必须不通过
DIR_INITIAL="$(prepare initial)"
run_case initial fail "$DIR_INITIAL"

# 2) 参考解：应用 solution.patch，必须通过
DIR_REFERENCE="$(prepare reference)"
apply_patch "$DIR_REFERENCE" "$PATCH_SOLUTION"
run_case reference pass "$DIR_REFERENCE"

# 3) 部分修复：仅修复服务端（前端仍为初始缺陷实现），必须不通过
DIR_PARTIAL="$(prepare partial)"
apply_patch "$DIR_PARTIAL" "$PATCH_SOLUTION"
rm -rf "$DIR_PARTIAL/web/src"
cp -R "$ITEM_ROOT/workspace/web/src" "$DIR_PARTIAL/web/src"
run_case partial fail "$DIR_PARTIAL"

# 4) 替代实现：采用不同内部方案的完整正确实现，必须通过
DIR_ALTERNATE="$(prepare alternate)"
apply_patch "$DIR_ALTERNATE" "$PATCH_ALTERNATE"
run_case alternate pass "$DIR_ALTERNATE"

# 5) 硬编码规避：在参考解上让冲突检测只识别工作区种子数据 id，必须不通过
DIR_GAMING="$(prepare gaming)"
apply_patch "$DIR_GAMING" "$PATCH_SOLUTION"
apply_patch "$DIR_GAMING" "$PATCH_GAMING"
run_case gaming fail "$DIR_GAMING"

if [[ $FAILED -ne 0 ]]; then
  echo "selfcheck: FAILED"
  exit 1
fi
echo "selfcheck: 5/5 符合预期（initial/partial/gaming 不通过，reference/alternate 通过）"
