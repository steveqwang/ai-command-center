#!/usr/bin/env bash
# 示例派单脚本:把派单文件交给执行者,后台运行,并记录到日志。
# 用法: scripts/dispatch.sh tasks/01-hello.md
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
[ -f "$ROOT/scripts/config.local.sh" ] && source "$ROOT/scripts/config.local.sh" \
  || source "$ROOT/scripts/config.example.sh"

TASK_FILE="${1:?用法: dispatch.sh <派单文件>}"
[ -f "$TASK_FILE" ] || { echo "派单文件不存在: $TASK_FILE" >&2; exit 1; }

NUM="$(basename "$TASK_FILE" | grep -oE '^[0-9]+')" \
  || { echo "文件名必须以编号开头,如 01-xxx.md" >&2; exit 1; }

# 1. 验收标准检查:没有验收标准的派单退回
grep -q '^## 验收标准' "$TASK_FILE" \
  || { echo "派单缺少「## 验收标准」,已退回" >&2; exit 2; }

# 2. usage 感知
if [ -n "${USAGE_GUARD_CMD:-}" ] && ! eval "$USAGE_GUARD_CMD"; then
  echo "⚠ usage 守卫提示额度紧张。确需派出请 FORCE=1 重试。" >&2
  [ "${FORCE:-0}" = "1" ] || exit 3
fi

mkdir -p "$ROOT/$REPORTS_DIR" "$ROOT/.watch-state"
LOG="$ROOT/.watch-state/$NUM.log"
CMD="${EXECUTOR_CMD//\{PROMPT_FILE\}/$TASK_FILE}"

# 3. 派出
if [ "$EXECUTOR_MODE" = "ssh" ]; then
  nohup ssh "$EXECUTOR_SSH_HOST" "cd <remote-repo-path> && $CMD" >"$LOG" 2>&1 &
else
  (cd "$ROOT" && nohup bash -c "$CMD" >"$LOG" 2>&1 &)
fi
date +%s >"$ROOT/.watch-state/$NUM.started"
echo "已派出 #$NUM,日志: $LOG"
echo "守望: scripts/watch-dispatch.sh $NUM"
