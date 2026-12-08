#!/usr/bin/env python3
"""daily-cards: 结构化 JSON -> HTML -> headless Chrome -> 竖图 PNG 序列。

零第三方依赖(仅 Python 3.8+ 标准库 + 本机 Chrome/Chromium/Edge)。
用法: python3 -I daily_cards.py issue.json -o out/ [--theme theme.json] [--chrome PATH]
"""
import argparse, html, json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, zlib

W = 430  # CSS 宽度,@2x 输出 => 860px 宽 PNG

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge",
]

DEFAULT_THEME = {
    "bg": "#FBFAF7", "ink": "#1F2328", "text": "#454B55", "muted": "#7A808C",
    "line": "#ECEAE3", "line_strong": "#DAD7CE", "ok": "#2E7D32", "warn": "#B26A00",
    "banner_bg": "#FFF3C4", "banner_fg": "#7A5B00",
    "font": '-apple-system,"PingFang SC","Noto Sans CJK SC","Microsoft YaHei","Helvetica Neue",sans-serif',
    # 板块缺省色标(板块 JSON 里的 color 优先),按顺序循环取用
    "palette": ["#2557D6", "#0B7A75", "#B45309", "#A1264D", "#7A3FB0", "#5B6472"],
}

DEFAULT_LABELS = {
    "highlights": "精选", "highlights_sub": "今天最值得看的 {n} 条", "see": "详见 {ref}",
    "translation": "译：", "issue": "期号", "legend": "● 双源/原帖　○ 单源　编号对应网页版锚点",
    "ok_marks": ["双源", "原帖"],
}


def esc(s):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(str(s)))


def css(t):
    return """
*{box-sizing:border-box;margin:0;padding:0}
body{width:%(w)dpx;background:%(bg)s;color:%(ink)s;font-family:%(font)s;-webkit-font-smoothing:antialiased}
.wrap{padding:0 20px 18px}
.banner{background:%(banner_bg)s;color:%(banner_fg)s;font-size:12px;text-align:center;padding:6px 0;letter-spacing:.5px}
.head{padding:22px 0 14px;display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid %(ink)s}
.head .d{font-size:30px;font-weight:700;letter-spacing:-.5px;line-height:1}
.head .d small{font-size:15px;font-weight:500;color:%(muted)s;margin-left:6px}
.head .s{font-size:13px;color:%(muted)s;text-align:right;line-height:1.5}
.sec{margin-top:26px}
.sh{display:flex;align-items:baseline;gap:8px;margin-bottom:6px;padding-left:10px;border-left:4px solid var(--c)}
.sh b{font-size:18px;color:var(--c);font-weight:700}
.sh span{font-size:12px;color:%(muted)s}
.it{padding:12px 0;border-bottom:1px solid %(line)s;display:flex;gap:10px}
.it:last-child{border-bottom:none}
.code{flex:none;width:26px;font:600 12px/22px ui-monospace,Menlo,monospace;color:var(--c)}
.body{flex:1;min-width:0}
.t{font-size:16px;font-weight:600;line-height:1.4}
.l{font-size:14px;color:%(text)s;line-height:1.55;margin-top:3px}
.l b,.t b{font-weight:700;color:%(ink)s;background:linear-gradient(transparent 62%%,color-mix(in srgb,var(--c) 18%%,transparent) 62%%)}
.cn{font-size:14px;color:%(ink)s;line-height:1.55;margin-top:3px}
.m{font-size:12px;color:%(muted)s;margin-top:5px}
.m i{font-style:normal;font-weight:600}
.ok{color:%(ok)s}.warn{color:%(warn)s}
.who{font-size:13px;font-weight:700;color:var(--c);margin-bottom:2px}
.who em{font-style:normal;font-weight:400;color:%(muted)s;margin-left:6px;font-size:12px}
.hl{padding:11px 0;border-bottom:1px solid %(line)s;display:flex;gap:10px;align-items:flex-start}
.hl:last-child{border-bottom:none}
.n{flex:none;width:22px;height:22px;border-radius:11px;background:var(--c);color:#fff;font-size:12px;font-weight:700;text-align:center;line-height:22px}
.tag{display:inline-block;font-size:11px;font-weight:600;color:var(--c);border:1px solid var(--c);border-radius:3px;padding:0 4px;margin-right:6px;line-height:16px;vertical-align:1px}
.empty{font-size:13px;color:%(muted)s;padding:10px 0 0}
.foot{margin-top:28px;padding-top:12px;border-top:1px solid %(line_strong)s;font-size:12px;color:%(muted)s;line-height:1.6}
""" % dict(t, w=W)


class Doc:
    def __init__(self, data, theme, labels):
        self.d, self.t, self.L = data, theme, labels
        self.secs = data["sections"]
        pal = theme["palette"]
        for i, s in enumerate(self.secs):
            s.setdefault("color", pal[i % len(pal)])
        # 精选条目按 sec 名/字母前缀找色标
        self.color_of = {}
        for s in self.secs:
            for k in (s.get("name"), s.get("id")):
                if k:
                    self.color_of[k] = s["color"]
                    self.color_of[k[:2]] = s["color"]

    def meta(self, it):
        chk = it.get("chk", "")
        ok = chk in self.L["ok_marks"]
        parts = []
        if chk:
            parts.append(f'<i class="{"ok" if ok else "warn"}">{"●" if ok else "○"} {esc(chk)}</i>')
        for k in ("src", "time"):
            if it.get(k):
                parts.append(esc(it[k]))
        return f'<div class="m">{" · ".join(parts)}</div>' if parts else ""

    def section(self, s):
        out = [f'<div class="sec" data-sec="1" style="--c:{s["color"]}"><div class="sh"><b>{esc(s["name"])}</b>'
               f'<span>{esc(s.get("sub", ""))}</span></div>']
        last_who = None
        for it in s["items"]:
            body = ""
            if it.get("who"):  # 人物条目:同一人连续条目只显示一次名字
                if it["who"] != last_who:
                    body += f'<div class="who">{esc(it["who"])}<em>{esc(it.get("role", ""))}</em></div>'
                last_who = it["who"]
            else:
                last_who = None
            body += f'<div class="t">{esc(it["title"])}</div>'
            if it.get("line"):
                body += f'<div class="l">{esc(it["line"])}</div>'
            if it.get("cn"):
                body += f'<div class="cn">{esc(self.L["translation"])}{esc(it["cn"])}</div>'
            body += self.meta(it)
            out.append(f'<div class="it"><div class="code">{esc(it.get("id", ""))}</div><div class="body">{body}</div></div>')
        if s.get("empty"):
            out.append(f'<div class="empty">{esc(s["empty"])}</div>')
        out.append("</div>")
        return "".join(out)

    def highlights(self):
        hs = self.d.get("highlights") or []
        if not hs:
            return ""
        rows = []
        for i, h in enumerate(hs, 1):
            c = self.color_of.get(h.get("sec", ""), self.color_of.get(h.get("sec", "")[:2], self.t["ink"]))
            line = f'<div class="l">{esc(h["line"])}</div>' if h.get("line") else ""
            ref = f'<div class="m">{esc(self.L["see"].format(ref=h["ref"]))}</div>' if h.get("ref") else ""
            rows.append(f'<div class="hl" style="--c:{c}"><div class="n">{i}</div><div class="body">'
                        f'<div class="t"><span class="tag">{esc(h.get("sec", ""))}</span>{esc(h["title"])}</div>{line}{ref}</div></div>')
        ink = self.t["ink"]
        return (f'<div class="sec" data-sec="1" style="--c:{ink}"><div class="sh"><b style="color:{ink}">{esc(self.L["highlights"])}</b>'
                f'<span>{esc(self.L["highlights_sub"].format(n=len(hs)))}</span></div>{"".join(rows)}</div>')

    def head(self, n, total):
        d = self.d
        wk = esc(d.get("weekday", ""))
        right = " · ".join(x for x in [f'{self.L["issue"]} {esc(d["issue"])}' if d.get("issue") else "", f"{n}/{total}"] if x)
        slot = f'{esc(d["slot"])}<br>' if d.get("slot") else ""
        return (f'<div class="head"><div class="d">{esc(d.get("date", ""))}<small>{wk}</small></div>'
                f'<div class="s">{slot}{right}</div></div>')

    def foot(self):
        f = esc(self.d.get("footer", ""))
        return f'<div class="foot">{f + "<br>" if f else ""}{esc(self.L["legend"])}</div>'

    def page(self, n, total, sections, with_highlights, measure=False):
        banner = self.d.get("banner")
        b = f'<div class="banner">{esc(banner)}</div>' if banner else ""
        body = [b, '<div class="wrap">', self.head(n, total)]
        if with_highlights:
            body.append(self.highlights())
        body += [self.section(s) for s in sections]
        body.append(self.foot() + "</div>")
        js = ("document.title=[...document.querySelectorAll('[data-sec]')].map(e=>e.offsetHeight).join(',')"
              "+'|'+document.documentElement.scrollHeight" if measure else
              "document.title=document.documentElement.scrollHeight")
        return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width={W}">'
                f'<style>{css(self.t)}</style>{"".join(body)}<script>{js}</script>')


def find_chrome(explicit):
    cands = [explicit] if explicit else [os.environ.get("CHROME")] + CHROME_CANDIDATES
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return c
    sys.exit("找不到 Chrome/Chromium。请安装,或用 --chrome PATH / 环境变量 CHROME 指定。")


def crop_png_height(path, rows):
    """只保留 PNG 前 rows 行(纯标准库)。逐行滤波只依赖上一行,截尾安全。"""
    b = pathlib.Path(path).read_bytes()
    pos, chunks, idat = 8, [], b""
    while pos < len(b):
        n, typ = struct.unpack(">I4s", b[pos:pos + 8])
        data = b[pos + 8:pos + 8 + n]
        if typ == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", data)
            ihdr = data
        elif typ == b"IDAT":
            idat += data
        elif typ != b"IEND":
            chunks.append((typ, data))
        pos += 12 + n
    if interlace or depth != 8 or ctype not in (2, 6) or h <= rows:
        return  # 不支持的格式或无需裁剪:保持原样
    stride = 1 + w * (3 if ctype == 2 else 4)
    raw = zlib.decompress(idat)[: stride * rows]
    def ck(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    new_ihdr = struct.pack(">IIBBBBB", w, rows, depth, ctype, 0, 0, 0)
    out = b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", new_ihdr)
    out += b"".join(ck(t, d) for t, d in chunks) + ck(b"IDAT", zlib.compress(raw, 9)) + ck(b"IEND", b"")
    pathlib.Path(path).write_bytes(out)


class Shot:
    def __init__(self, chrome, tmp):
        self.chrome, self.tmp = chrome, tmp

    def run(self, *args):
        prof = tempfile.mkdtemp(dir=self.tmp)
        return subprocess.run([self.chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
                               f"--user-data-dir={prof}", *args], capture_output=True, text=True, timeout=90)

    def measure(self, html_text, name):
        p = self.tmp / name
        p.write_text(html_text, encoding="utf-8")
        dom = self.run("--dump-dom", f"--window-size={W},800", "--virtual-time-budget=2000", p.as_uri()).stdout
        m = re.search(r"<title>([\d,|]+)</title>", dom)
        if not m:
            sys.exit("Chrome 没有返回页面高度(渲染失败)。")
        return p, m.group(1)

    def shoot(self, p, height, png):
        # headless 视口会比 window-size 略小,恰好等高会在底部回绕出重复内容:多留余量再裁剪
        self.run(f"--screenshot={png}", f"--window-size={W},{height + 200}", "--force-device-scale-factor=2", p.as_uri())
        if not png.exists():
            sys.exit(f"截图失败: {png}")
        crop_png_height(png, height * 2)


def paginate(doc, shot, budget):
    """板块带 card 字段则按其分组;否则按实测高度贪心装箱(highlights 永远在第 1 张)。"""
    secs = doc.secs
    if all("card" in s for s in secs):
        total = max(s["card"] for s in secs)
        return [[s for s in secs if s["card"] == n] for n in range(1, total + 1)]
    _, res = shot.measure(doc.page(1, 1, secs, True, measure=True), "measure.html")
    hs, _ = res.split("|")
    hs = [int(x) for x in hs.split(",")]
    has_hl = bool(doc.d.get("highlights"))
    hl_h = hs[0] if has_hl else 0
    sec_h = hs[1 if has_hl else 0:]
    cards, cur, used = [], [], hl_h
    for s, h in zip(secs, sec_h):
        if cur and used + h > budget:
            cards.append(cur); cur, used = [], 0
        cur.append(s); used += h
    cards.append(cur)
    return cards


def main():
    ap = argparse.ArgumentParser(description="JSON -> 竖图 PNG 序列(headless Chrome)")
    ap.add_argument("issue", help="输入 JSON")
    ap.add_argument("-o", "--out", default=".", help="输出目录(默认当前目录)")
    ap.add_argument("--theme", help="主题 JSON,覆盖默认配色/字体")
    ap.add_argument("--chrome", help="Chrome/Chromium 路径(也可用环境变量 CHROME)")
    ap.add_argument("--prefix", help="输出文件名前缀(默认 cards)")
    ap.add_argument("--page-height", type=int, default=1100, help="自动分页时每张的内容高度预算(CSS px,默认 1100)")
    ap.add_argument("--keep-html", action="store_true", help="同时在输出目录保留 HTML")
    a = ap.parse_args()

    data = json.loads(pathlib.Path(a.issue).read_text(encoding="utf-8"))
    theme = dict(DEFAULT_THEME)
    labels = dict(DEFAULT_LABELS)
    if a.theme:
        tj = json.loads(pathlib.Path(a.theme).read_text(encoding="utf-8"))
        labels.update(tj.pop("labels", {}))
        theme.update(tj)
    labels.update(data.get("labels", {}))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    prefix = a.prefix or "cards"

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        shot = Shot(find_chrome(a.chrome), tmp)
        doc = Doc(data, theme, labels)
        cards = paginate(doc, shot, a.page_height)
        total = len(cards)
        for n, secs in enumerate(cards, 1):
            h_text = doc.page(n, total, secs, n == 1)
            p, height = shot.measure(h_text, f"card{n}.html")
            height = int(height.split("|")[0])
            png = out / f"{prefix}-{n}.png"
            shot.shoot(p, height, png)
            if a.keep_html:
                shutil.copy(p, out / f"{prefix}-{n}.html")
            print(png, f"{W*2}x{height*2}")


if __name__ == "__main__":
    main()
