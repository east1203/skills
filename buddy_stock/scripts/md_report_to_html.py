#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用 Markdown 研报 → 风格化 HTML（浅色/夜间、目录、表格、持仓影响）。

用法: py md_report_to_html.py IN.md OUT.html [--title "..."]
"""
import argparse
import html
import re
import sys
from datetime import datetime
from pathlib import Path

CSS = r"""
:root{--bg:#f5f3ee;--bg2:#ece9df;--panel:#fff;--ink:#22303a;--ink2:#41505b;--muted:#74808c;
--line:#e3dfd4;--red:#d4553f;--gold:#c99a2e;--green:#2f9e6f;--blue:#3b7fb0;--purple:#7b6fb0;
--chip:#f3f1ea;--shadow:0 1px 2px rgba(30,40,50,.05),0 10px 28px rgba(30,40,50,.07)}
[data-theme="dark"]{--bg:#0f1318;--bg2:#0b0e12;--panel:#171d24;--ink:#e6e9ee;--ink2:#c2c9d3;--muted:#8b95a3;
--line:#252d36;--red:#e0705c;--gold:#e0b44a;--green:#3ddc97;--blue:#6ea8fe;--purple:#a99be0;--chip:#1d242c;
--shadow:0 1px 3px rgba(0,0,0,.4),0 12px 30px rgba(0,0,0,.3)}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(180deg,var(--bg),var(--bg2));color:var(--ink);
font-family:-apple-system,"Segoe UI","Microsoft YaHei",system-ui,sans-serif;line-height:1.7;font-size:15px}
.top{position:sticky;top:0;z-index:20;background:var(--panel);border-bottom:1px solid var(--line);box-shadow:var(--shadow)}
.top .in{max-width:1000px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;padding:12px 18px;gap:10px}
.top h1{font-size:16px;margin:0;font-weight:700}.top .d{color:var(--muted);font-size:12.5px}
#tb{background:var(--chip);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:13px;cursor:pointer}
.wrap{max-width:1000px;margin:18px auto 60px;padding:0 18px}
.toc{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 16px;box-shadow:var(--shadow);margin-bottom:18px}
.toc b{font-size:13px;color:var(--muted)}.toc a{color:var(--ink2);text-decoration:none;margin:0 10px 4px 0;display:inline-block;font-size:13px}
.toc a:hover{color:var(--blue)}
.pane{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px 26px;box-shadow:var(--shadow)}
h1{font-size:24px;margin:.2em 0 .5em;letter-spacing:.3px}
h2{font-size:19px;margin:1.5em 0 .6em;padding-bottom:6px;border-bottom:1px solid var(--line);scroll-margin-top:70px}
h3{font-size:16px;margin:1.2em 0 .4em;color:var(--ink)}
p{margin:.5em 0}
strong{color:var(--ink);font-weight:700}
ul,ol{margin:.4em 0 .8em;padding-left:1.4em}li{margin:.25em 0}
blockquote{margin:.8em 0;padding:10px 14px;background:var(--chip);border-left:3px solid var(--blue);border-radius:8px;color:var(--ink2);font-size:13.5px}
hr{border:none;border-top:1px dashed var(--line);margin:1.4em 0}
code{background:var(--chip);padding:1px 5px;border-radius:5px;font-size:13px}
table{width:100%;border-collapse:collapse;margin:.9em 0;font-size:13.5px;display:block;overflow-x:auto}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap;vertical-align:top}
thead th{background:var(--chip);color:var(--muted);font-weight:600;font-size:12.5px;position:sticky;top:0}
tbody tr:hover{background:var(--chip)}
td.num{text-align:right;font-variant-numeric:tabular-nums}
td.neg{color:var(--green)}td.pos{color:var(--red)}
.foot{color:var(--muted);font-size:12px;text-align:center;padding:20px 0}
@media(max-width:640px){.pane{padding:16px}}
"""

JS = r"""
(function(){var b=document.getElementById('tb');
function set(t){document.documentElement.dataset.theme=t;b.textContent=t==='dark'?'☀️ 白天':'🌙 夜间';localStorage.setItem('report-theme',t);}
b.addEventListener('click',function(){set(document.documentElement.dataset.theme==='dark'?'light':'dark');});
set(localStorage.getItem('report-theme')||'light');})();
"""

NUM_RE = re.compile(r"^[\s\-+≈~]?[-\d.,%+/x×()（）:：~]+\s*$")


def esc(s):
    return html.escape(s, quote=False)


def inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def split_row(line):
    line = line.strip().strip("|")
    return [c.strip() for c in re.split(r"(?<!\\)\|", line)]


def is_sep(cells):
    return cells and all(re.fullmatch(r":?-{3,}:?", c or "-") for c in cells)


def render_table(rows):
    if len(rows) < 2:
        return ""
    header = split_row(rows[0])
    body = rows[1:]
    if body and is_sep(split_row(body[0])):
        body = body[1:]
    th = "".join(f"<th>{inline(c)}</th>" for c in header)
    trs = []
    for r in body:
        cells = split_row(r)
        tds = []
        for c in cells:
            cls = ""
            if NUM_RE.match(c) and any(ch.isdigit() for ch in c):
                cls = ' class="num"'
            tds.append(f"<td{cls}>{inline(c)}</td>")
        trs.append("<tr>" + "".join(tds) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def convert(md):
    lines = md.splitlines()
    out, toc = [], []
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        # table
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i]); i += 1
            out.append(render_table(rows))
            continue
        # headings
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            level = len(m.group(1)); txt = m.group(2)
            if level == 1:
                out.append(f"<h1>{inline(txt)}</h1>")
            elif level == 2:
                hid = f"sec{len(toc)+1}"
                toc.append((hid, txt))
                out.append(f'<h2 id="{hid}">{inline(txt)}</h2>')
            else:
                out.append(f"<h{level}>{inline(txt)}</h{level}>")
            i += 1
            continue
        if s == "---":
            out.append("<hr>"); i += 1; continue
        # blockquote
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip()); i += 1
            out.append("<blockquote>" + "<br>".join(inline(x) for x in buf) + "</blockquote>")
            continue
        # lists
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip())); i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip())); i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
            continue
        # paragraph
        out.append(f"<p>{inline(s)}</p>")
        i += 1
    return "\n".join(out), toc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("out")
    ap.add_argument("--title", default=None)
    a = ap.parse_args()
    md = Path(a.md).read_text(encoding="utf-8")
    body, toc = convert(md)
    title = a.title
    if not title:
        for ln in md.splitlines():
            if ln.startswith("# "):
                title = ln[2:].strip(); break
    title = title or "研报"
    toc_html = "".join(f'<a href="#{hid}">{esc(txt)}</a>' for hid, txt in toc)
    page = f"""<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
<style>{CSS}</style></head><body>
<div class="top"><div class="in"><div><h1>{esc(title)}</h1><div class="d">生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')} · Buddy Stock</div></div>
<button id="tb">🌙 夜间</button></div></div>
<div class="wrap">
  <div class="toc"><b>📑 目录</b><div style="margin-top:6px">{toc_html}</div></div>
  <div class="pane">{body}</div>
  <div class="foot">本报告为研究分析，不构成投资建议。</div>
</div>
<script>{JS}</script></body></html>"""
    Path(a.out).write_text(page, encoding="utf-8")
    print(f"OK {a.out} | sections={len(toc)} | bytes={len(page)}")


if __name__ == "__main__":
    main()
