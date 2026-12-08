#!/usr/bin/env python3
"""usage-board: 读取 Claude Code stream-json 日志里最新的 rate_limit_event,
输出 5 小时 / 7 天用量。零依赖(仅标准库)。找不到数据就报错,不编造。"""
import argparse, json, os, sys, time
from datetime import datetime, timezone

WINDOWS = (("five_hour", "5 小时"), ("seven_day", "7 天"))
NEAR = 0.85
EXTS = (".log", ".jsonl", ".json", ".ndjson")


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def iter_files(root):
    if os.path.isfile(root):
        yield root
        return
    for d, _, fs in os.walk(root):
        for f in fs:
            if f.endswith(EXTS):
                yield os.path.join(d, f)


def scan(root):
    """返回 {window: {util, resets_at, status, seen_at}},每个窗口取最新一条。"""
    best = {}
    for path in iter_files(root):
        try:
            mtime = os.path.getmtime(path)
            with open(path, encoding="utf-8", errors="replace") as fh:
                for n, line in enumerate(fh):
                    if "rate_limit_event" not in line:
                        continue
                    try:
                        ev = json.loads(line)
                    except ValueError:
                        continue
                    if ev.get("type") != "rate_limit_event":
                        continue
                    info = ev.get("rate_limit_info") or {}
                    seen = parse_ts(ev.get("written_at", "")) or mtime
                    wins = dict(info.get("unifiedWindows") or {})
                    t = info.get("rateLimitType")
                    if t and t not in wins and "utilization" in info:
                        wins[t] = info
                    for name, w in wins.items():
                        if not isinstance(w, dict) or "utilization" not in w:
                            continue
                        key = (seen, n)
                        if name not in best or key >= best[name]["key"]:
                            best[name] = {
                                "key": key, "util": float(w["utilization"]),
                                "resets_at": w.get("resetsAt"),
                                "status": w.get("status", info.get("status")),
                                "seen_at": seen, "file": path,
                            }
        except OSError:
            continue
    return best


def classify(util, status):
    if status not in (None, "allowed", "allowed_warning") or util >= 1.0:
        return "blocked", "已触顶"
    if util > NEAR:
        return "near", "接近上限"
    return "ok", "正常"


def fmt_dur(sec):
    sec = int(sec)
    if sec <= 0:
        return "已过期"
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m = r // 60
    return (f"{d}天" if d else "") + (f"{h}小时" if h or d else "") + f"{m}分"


def build(best, now):
    out = {"generated_at": datetime.fromtimestamp(now, timezone.utc).isoformat(), "windows": {}}
    worst = "ok"
    rank = {"ok": 0, "near": 1, "blocked": 2}
    for key, _ in WINDOWS:
        w = best.get(key)
        if not w:
            out["windows"][key] = None
            continue
        code, label = classify(w["util"], w["status"])
        ra = w["resets_at"]
        stale = bool(ra) and ra < now
        if stale:  # 窗口已重置,旧读数不再代表当前
            code, label = "stale", "数据已过期(窗口已重置,需新事件)"
        else:
            worst = max(worst, code, key=rank.get)
        out["windows"][key] = {
            "utilization_pct": round(w["util"] * 100, 1),
            "status": code, "status_label": label, "api_status": w["status"],
            "resets_at": datetime.fromtimestamp(ra, timezone.utc).isoformat() if ra else None,
            "resets_in_sec": int(ra - now) if ra else None,
            "observed_at": datetime.fromtimestamp(w["seen_at"], timezone.utc).isoformat(),
            "source_file": os.path.basename(w["file"]),
        }
    out["overall"] = worst
    return out


def bar(pct, code, color, width=30):
    n = min(width, round(pct / 100 * width))
    s = "█" * n + "░" * (width - n)
    if not color:
        return s
    c = {"ok": "32", "near": "33", "blocked": "31"}.get(code, "90")
    return f"\033[{c}m{s}\033[0m"


def render(rep, color, tz):
    lines = []
    for key, name in WINDOWS:
        w = rep["windows"][key]
        if not w:
            lines.append(f"{name:<5} 无数据(日志中没有该窗口的记录)")
            continue
        reset = datetime.fromisoformat(w["resets_at"]).astimezone(tz).strftime("%m-%d %H:%M") if w["resets_at"] else "未知"
        left = fmt_dur(w["resets_in_sec"]) if w["resets_in_sec"] is not None else "未知"
        lines.append(f"{name:<5} {bar(w['utilization_pct'], w['status'], color)} {w['utilization_pct']:5.1f}%  {w['status_label']}")
        lines.append(f"      重置 {reset}  剩余 {left}  (读数时间 {datetime.fromisoformat(w['observed_at']).astimezone(tz).strftime('%m-%d %H:%M')})")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Claude 用量看板:读取日志里最新的 rate_limit_event")
    ap.add_argument("logdir", nargs="?", default=os.path.expanduser("~/claude-tasks"), help="日志目录或文件,默认 ~/claude-tasks")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--no-color", action="store_true", help="关闭彩色")
    ap.add_argument("--color", action="store_true", help="强制彩色(管道/截图时用)")
    ap.add_argument("--now", type=float, help=argparse.SUPPRESS)  # 自测用:固定当前时间(epoch 秒)
    a = ap.parse_args(argv)
    if not os.path.exists(a.logdir):
        print(f"错误:路径不存在:{a.logdir}", file=sys.stderr)
        return 2
    best = scan(a.logdir)
    if not best:
        print(f"错误:在 {a.logdir} 中没有找到 rate_limit_event,无法给出用量(不做估算)。", file=sys.stderr)
        return 3
    now = a.now if a.now is not None else time.time()
    rep = build(best, now)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        color = a.color or (sys.stdout.isatty() and not a.no_color and "NO_COLOR" not in os.environ)
        print(render(rep, color, datetime.now().astimezone().tzinfo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
