#!/usr/bin/env bash
# 通用守望:每 WATCH_INTERVAL 秒检查一次任务是否完成/停滞/超时。
# 用法: scripts/watch-dispatch.sh <编号> [报告文件路径]
# 退出码: 0 完成  1 停滞  2 超时  64 用法错误
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
[ -f "$ROOT/scripts/config.local.sh" ] && source "$ROOT/scripts/config.local.sh" \
  || source "$ROOT/scripts/config.example.sh"

NUM="${1:-}"
[ -n "$NUM" ] || { echo "用法: $0 <编号> [报告文件]" >&2; exit 64; }

STATE="$ROOT/.watch-state"; mkdir -p "$STATE"
LOG="$STATE/$NUM.log"
# 报告:显式指定,否则匹配 reports/NN-*.md
REPORT_ARG="${2:-}"

notify() {
  echo "[$(date '+%F %T')] $*"
  [ -n "${NOTIFY_CMD:-}" ] && eval "$NOTIFY_CMD" "'$*'" >/dev/null 2>&1 || true
}

find_report() {
  if [ -n "$REPORT_ARG" ]; then [ -s "$REPORT_ARG" ] && echo "$REPORT_ARG"
  else ls "$ROOT/$REPORTS_DIR/$NUM"-*.md 2>/dev/null | head -1; fi
}

# 变化指纹:日志大小 + 报告目录修改时间
fingerprint() {
  { stat -f '%z %m' "$LOG" 2>/dev/null || stat -c '%s %Y' "$LOG" 2>/dev/null || true
    ls -l "$ROOT/$REPORTS_DIR" 2>/dev/null; } | cksum
}

start=$(date +%s); last_change=$start; last_fp="$(fingerprint)"
notify "开始守望 #$NUM (每 ${WATCH_INTERVAL}s)"

while :; do
  if r="$(find_report)" && [ -n "$r" ]; then
    notify "✅ #$NUM 报告已出现: $r"; exit 0
  fi
  now=$(date +%s)
  fp="$(fingerprint)"
  if [ "$fp" != "$last_fp" ]; then last_fp="$fp"; last_change=$now; fi
  if [ $((now - last_change)) -ge "$WATCH_STALL_LIMIT" ]; then
    notify "⚠ #$NUM 已 $((WATCH_STALL_LIMIT/60)) 分钟无变化,疑似停滞"; exit 1
  fi
  if [ $((now - start)) -ge "$WATCH_TIMEOUT" ]; then
    notify "⏱ #$NUM 总超时"; exit 2
  fi
  sleep "$WATCH_INTERVAL"
done
