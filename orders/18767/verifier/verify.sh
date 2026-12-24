#!/usr/bin/env bash
# 订单 18767 验收脚本
#
# 默认模式：复制 workspace 到临时目录 -> 应用 reference-solution/solution.patch -> 运行工作区测试与隐藏验收测试。
# --workspace DIR：对指定工作区副本运行隐藏验收测试（不应用补丁，用于自检/评测）。
#
# 可配置环境变量：
#   PORT / DATA_DIR  由验收测试通过子进程注入（测试代码内部使用 PORT=0 与临时 DATA_DIR）
#   TZ               固定为 Asia/Shanghai，用于验证前端“本地日期”行为
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ITEM_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PATCH_FILE="$ITEM_ROOT/reference-solution/solution.patch"
WORKSPACE_ARG=""
APPLY_PATCH=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --workspace)
      [[ $# -ge 2 ]] || { echo "--workspace 需要一个目录参数" >&2; exit 2; }
      WORKSPACE_ARG="$2"
      APPLY_PATCH=0
      shift 2
      ;;
    --no-patch)
      APPLY_PATCH=0
      shift
      ;;
    -h|--help)
      echo "usage: verify.sh [--workspace DIR] [--no-patch]"
      exit 0
      ;;
    *)
      echo "unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

if [[ -n "$WORKSPACE_ARG" ]]; then
  SOURCE_DIR="$(cd "$WORKSPACE_ARG" && pwd)"
else
  SOURCE_DIR="$ITEM_ROOT/workspace"
fi

if [[ ! -f "$SOURCE_DIR/package.json" ]]; then
  echo "[verify] 不是有效的工作区（缺少 package.json）：$SOURCE_DIR" >&2
  exit 2
fi

# 依赖准备：优先使用被测工作区自带的 node_modules，其次交付 workspace 的，两者都没有则执行 npm ci。
if [[ -d "$SOURCE_DIR/node_modules" ]]; then
  NM_DIR="$SOURCE_DIR/node_modules"
elif [[ -d "$ITEM_ROOT/workspace/node_modules" ]]; then
  NM_DIR="$ITEM_ROOT/workspace/node_modules"
else
  echo "[verify] 未找到 node_modules，执行 npm ci（workspace/）"
  (cd "$ITEM_ROOT/workspace" && npm ci --no-audit --no-fund)
  NM_DIR="$ITEM_ROOT/workspace/node_modules"
fi

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/order18767-verify-XXXXXX")"
cleanup() {
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

# 复制工作区（不复制 node_modules / 构建产物 / .git），保持被测工作区不被修改。
tar -C "$SOURCE_DIR" \
  --exclude=node_modules --exclude=dist --exclude=.git --exclude=__verifier__ \
  -cf - . | tar -C "$WORK_DIR" -xf -
ln -s "$NM_DIR" "$WORK_DIR/node_modules"

if [[ "$APPLY_PATCH" == "1" ]]; then
  echo "[verify] 应用参考解：reference-solution/solution.patch"
  (cd "$WORK_DIR" && patch -p1 --batch --forward --silent -i "$PATCH_FILE")
fi

mkdir -p "$WORK_DIR/__verifier__"
cp -R "$SCRIPT_DIR/support" "$WORK_DIR/__verifier__/support"
cp -R "$SCRIPT_DIR/tests" "$WORK_DIR/__verifier__/tests"
cp "$SCRIPT_DIR/vitest.verifier.config.js" "$WORK_DIR/__verifier__/vitest.verifier.config.js"

export ITEM_ROOT
export TZ="Asia/Shanghai"

echo "[verify] 1/2 工作区自带测试（server/test + web/test）"
(cd "$WORK_DIR" && "$WORK_DIR/node_modules/.bin/vitest" run --config vitest.config.js)

echo "[verify] 2/2 隐藏验收测试（verifier/tests）"
(cd "$WORK_DIR" && "$WORK_DIR/node_modules/.bin/vitest" run --config __verifier__/vitest.verifier.config.js)

echo "[verify] PASS"
