#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
资本动作月报：近一个月 增减持 / 回购 / 募资(增发) 汇总与分类

用法:
  py capital_actions.py [YYYY-MM-DD] [--days 31]
输出:
  stock_platform/报告/资本动作/资本动作_YYYY-MM-DD.html
  stock_platform/报告/资本动作/index.html
  stock_platform/报告/资本动作/data/YYYY-MM-DD.json
数据:
  增减持  RPT_SHARE_HOLDER_INCREASE（股东增减持，按公告日）
  回购    RPTA_WEB_GPHG（回购实施明细，按公告日）
  募资    RPT_SEO_DETAIL（增发/再融资，按发行日）
  回购用途 巨潮公告标题关键词（searchkey=回购）
  市值    腾讯行情（f45，亿元）
"""
import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\资本动作")
DATA = BASE / "data"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA})
EM = "https://datacenter-web.eastmoney.com/api/data/v1/get"
CN = "http://www.cninfo.com.cn/new/hisAnnouncement/query"


def em(report, filt="", sort="", size=500):
    rows, page = [], 1
    while page <= 20:
        p = {"reportName": report, "columns": "ALL", "filter": filt,
             "pageNumber": str(page), "pageSize": str(size),
             "sortColumns": sort, "sortTypes": "-1", "source": "WEB", "client": "WEB"}
        try:
            d = S.get(EM, params=p, timeout=20).json()
        except Exception as e:  # noqa: BLE001
            print(f"[warn] {report} {e}", file=sys.stderr)
            break
        res = d.get("result") or {}
        data = res.get("data") or []
        pages = res.get("pages") or 0
        rows.extend(data)
        if page >= pages or not data:
            break
        page += 1
        time.sleep(0.06)
    return rows


def board_of(code):
    c = str(code)
    if c.startswith("68"):
        return "科创板"
    if c.startswith("30"):
        return "创业板"
    if c.startswith(("8", "4")):
        return "北交所"
    if c.startswith(("60", "9")):
        return "沪主板"
    return "深主板"


def _seo_date(x):
    for k in ("ISSUE_DATE", "ISSUE_LISTING_DATE", "ISSUE_ON_DATE", "LOT_DATE"):
        v = x.get(k)
        if v:
            return str(v)[:10]
    return ""


def cap_tier(m):
    if m is None:
        return "未知"
    if m >= 500:
        return "大盘(≥500亿)"
    if m >= 100:
        return "中盘(100–500亿)"
    return "小盘(<100亿)"


def sym_of(code):
    c = str(code)
    if c.startswith(("68", "60", "90")):
        return "sh" + c
    if c.startswith(("8", "4")):
        return "bj" + c
    return "sz" + c


def tencent_mktcap(codes):
    out = {}
    codes = list(dict.fromkeys([str(c) for c in codes if c]))
    for i in range(0, len(codes), 50):
        chunk = codes[i:i + 50]
        try:
            r = S.get("https://qt.gtimg.cn/q=" + ",".join(sym_of(c) for c in chunk), timeout=15)
            for line in r.content.decode("gbk", "ignore").split(";"):
                if "=" not in line:
                    continue
                p = line.split("=", 1)[1].strip().strip('"').split("~")
                if len(p) > 45:
                    try:
                        out[str(p[2])] = float(p[45])
                    except Exception:  # noqa: BLE001
                        pass
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.05)
    return out


def cninfo_buyback_titles(start, end):
    """巨潮分别按深/沪市检索“回购”公告，返回 {code: [titles]}（仅 A 股 6 位代码）。
    按 exchange 分列检索可避免港美股稀释，显著提升 A 股覆盖。"""
    got = {}
    for col in ("szse", "sse"):
        page = 1
        while page <= 40:
            try:
                r = S.post(CN, data={"pageNum": str(page), "pageSize": "100", "column": col,
                                     "tabName": "fulltext", "plate": "", "stock": "",
                                     "searchkey": "回购", "secDate": "", "tdate": "", "type": "",
                                     "isHLtitle": "true", "seDate": f"{start}~{end}"},
                           headers={"User-Agent": UA, "Referer": "http://www.cninfo.com.cn/",
                                    "Content-Type": "application/x-www-form-urlencoded"}, timeout=20)
                j = r.json()
            except Exception:  # noqa: BLE001
                break
            anns = j.get("announcements") or []
            if not anns:
                break
            for a in anns:
                code = str(a.get("secCode") or "")
                if not re.fullmatch(r"\d{6}", code):
                    continue
                title = re.sub(r"<[^>]+>", "", a.get("announcementTitle") or "")
                if any(b in title for b in ("前十大股东", "前十名股东", "持股情况", "海外监管")):
                    continue
                got.setdefault(code, []).append(title)
            total = j.get("totalAnnouncement") or 0
            if page * 100 >= total:
                break
            page += 1
            time.sleep(0.05)
    return got


def cninfo_stock_titles(code, start, end):
    code = str(code)
    if code.startswith("6"):
        org = f"gssh0{code}"
    elif code.startswith(("8", "4")):
        org = f"gsbj0{code}"
    else:
        org = f"gssz0{code}"
    try:
        r = S.post(CN, data={"pageNum": "1", "pageSize": "30", "column": "", "tabName": "fulltext",
                             "plate": "", "stock": f"{code},{org}", "searchkey": "回购", "secDate": "",
                             "tdate": "", "type": "", "isHLtitle": "true", "seDate": f"{start}~{end}"},
                   headers={"User-Agent": UA, "Referer": "http://www.cninfo.com.cn/",
                            "Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
        anns = r.json().get("announcements") or []
        out = []
        for a in anns:
            t = re.sub(r"<[^>]+>", "", a.get("announcementTitle") or "")
            if "回购" in t and not any(b in t for b in ("前十大股东", "前十名股东", "持股情况", "海外监管")):
                out.append(t)
        return out
    except Exception:  # noqa: BLE001
        return []


def purpose_of(titles):
    t = " ".join(titles or [])
    if any(k in t for k in ("注销", "减少注册资本", "减资")):
        return "注销/减资"
    if "员工持股" in t:
        return "员工持股"
    if any(k in t for k in ("股权激励", "限制性股票", "激励计划")):
        return "股权激励"
    if any(k in t for k in ("可转换公司债", "可转债", "转股")):
        return "可转债转股"
    if any(k in t for k in ("市值管理", "维护公司价值", "提振", "稳定股价")):
        return "市值管理"
    return "未披露"


def fetch(days, end_iso):
    end = datetime.strptime(end_iso, "%Y-%m-%d").date()
    start_iso = (end - timedelta(days=days)).isoformat()
    print(f"[资本动作] 区间 {start_iso} ~ {end_iso}", file=sys.stderr)

    # 增减持（股东）
    inc = em("RPT_SHARE_HOLDER_INCREASE", f"(NOTICE_DATE>='{start_iso}')", "NOTICE_DATE")
    print(f"[资本动作] 增减持 {len(inc)}", file=sys.stderr)
    # 回购（实施）
    bb = em("RPTA_WEB_GPHG", f"(GGRQ>='{start_iso}')", "GGRQ")
    print(f"[资本动作] 回购实施 {len(bb)}", file=sys.stderr)
    # 募资（增发）：按发行日排序，客户端再筛
    seo = em("RPT_SEO_DETAIL", "", "ISSUE_DATE")
    seo = [x for x in seo if (_seo_date(x) and _seo_date(x) >= start_iso)]
    print(f"[资本动作] 增发(近一月) {len(seo)}", file=sys.stderr)

    # 回购用途（巨潮标题）
    bb_titles = cninfo_buyback_titles(start_iso, end_iso)
    print(f"[资本动作] 回购公告公司(全市场) {len(bb_titles)}", file=sys.stderr)
    bb_codes = list({str(x.get("SCODE")) for x in bb if x.get("SCODE")})
    pur_start = (datetime.strptime(end_iso, "%Y-%m-%d").date() - timedelta(days=365)).isoformat()
    for code in bb_codes:
        ts = cninfo_stock_titles(code, pur_start, end_iso)  # 用途看近一年“回购方案”公告
        if ts:
            bb_titles[code] = list(dict.fromkeys((bb_titles.get(code) or []) + ts))
        time.sleep(0.03)
    covered = sum(1 for c in bb_codes if bb_titles.get(c))
    print(f"[资本动作] 回购用途覆盖 {covered}/{len(bb_codes)}", file=sys.stderr)

    # 市值
    codes = [x.get("SECURITY_CODE") for x in inc] + [x.get("SCODE") for x in bb] + [x.get("SECURITY_CODE") for x in seo]
    mc = tencent_mktcap(codes)
    print(f"[资本动作] 市值 {len(mc)}", file=sys.stderr)
    return start_iso, inc, bb, seo, bb_titles, mc


def build(days, end_iso):
    start_iso, inc, bb, seo, bb_titles, mc = fetch(days, end_iso)

    # ---- 增减持 ----
    inc_rows = []
    for x in inc:
        code = str(x.get("SECURITY_CODE") or "")
        rate = x.get("CHANGE_RATE")
        try:
            rate = float(rate)
        except Exception:  # noqa: BLE001
            rate = None
        direction = "增持" if (rate is not None and rate > 0) else "减持"
        inc_rows.append({"code": code, "name": x.get("SECURITY_NAME_ABBR"),
                         "holder": x.get("HOLDER_NAME"), "dir": direction,
                         "num": x.get("CHANGE_NUM"), "rate": rate,
                         "date": str(x.get("NOTICE_DATE") or "")[:10],
                         "board": board_of(code), "cap": cap_tier(mc.get(code))})
    # 按公告日倒序（最新在前）
    inc_rows.sort(key=lambda z: z["date"], reverse=True)

    # ---- 回购（按公司聚合）----
    bbagg = {}
    for x in bb:
        code = str(x.get("SCODE") or "")
        amt = x.get("HGJE") or 0
        d = bbagg.setdefault(code, {"code": code, "name": x.get("SNAME"), "amt": 0.0,
                                    "num": 0.0, "times": 0, "last": ""})
        try:
            d["amt"] += float(amt) / 1e8
            d["num"] += float(x.get("HGSL") or 0)
        except Exception:  # noqa: BLE001
            pass
        d["times"] += 1
        d["last"] = max(d["last"], str(x.get("GGRQ") or "")[:10])
    bb_rows = []
    for code, d in bbagg.items():
        d["purpose"] = purpose_of(bb_titles.get(code))
        d["board"] = board_of(code)
        d["cap"] = cap_tier(mc.get(code))
        bb_rows.append(d)
    # 按最新公告日倒序（最新在前），同日按金额
    bb_rows.sort(key=lambda z: (z["last"], z["amt"]), reverse=True)

    # ---- 募资（增发，客户端按发行日筛）----
    def dfield(x):
        for k in ("ISSUE_DATE", "ISSUE_LISTING_DATE", "ISSUE_ON_DATE", "LOT_DATE"):
            v = x.get(k)
            if v:
                return str(v)[:10]
        return ""
    seo_rows = []
    for x in seo:
        dt = dfield(x)
        if dt and dt < start_iso:
            continue
        if not dt:
            continue
        code = str(x.get("SECURITY_CODE") or "")
        way = x.get("ISSUE_WAY") or ""
        typ = "配股" if "配股" in way else ("定增" if any(k in way for k in ("询价", "定价", "网下")) else "增发/再融资")
        try:
            amt = float(x.get("TOTAL_RAISE_FUNDS") or 0) / 1e8
        except Exception:  # noqa: BLE001
            amt = 0.0
        seo_rows.append({"code": code, "name": x.get("SECURITY_NAME_ABBR"), "type": typ,
                         "way": way, "amount": round(amt, 2), "obj": x.get("ISSUE_OBJECT"),
                         "date": dt, "board": board_of(code), "cap": cap_tier(mc.get(code))})
    # 按发行日倒序（最新在前）
    seo_rows.sort(key=lambda z: z["date"], reverse=True)

    # ---- 分类统计 ----
    def dist(rows, key):
        d = {}
        for r in rows:
            d[r.get(key) or "—"] = d.get(r.get(key) or "—", 0) + 1
        return dict(sorted(d.items(), key=lambda kv: -kv[1]))

    inc_dir = dist(inc_rows, "dir")
    inc_board = dist(inc_rows, "board")
    bb_purpose = dist(bb_rows, "purpose")
    bb_board = dist(bb_rows, "board")
    seo_type = dist(seo_rows, "type")
    seo_board = dist(seo_rows, "board")
    bb_total = round(sum(r["amt"] for r in bb_rows), 1)
    seo_total = round(sum(r["amount"] for r in seo_rows), 1)

    data = {
        "date": end_iso, "start": start_iso, "days": days,
        "inc": {"n": len(inc_rows), "rows": inc_rows[:120], "dir": inc_dir, "board": inc_board},
        "buyback": {"n": len(bb_rows), "total_amt_yi": bb_total, "rows": bb_rows[:120],
                    "purpose": bb_purpose, "board": bb_board},
        "seo": {"n": len(seo_rows), "total_amt_yi": seo_total, "rows": seo_rows[:120],
                "type": seo_type, "board": seo_board},
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f"{end_iso}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


CSS = r"""
:root{--bg:#f5f3ee;--bg2:#ece9df;--panel:#fff;--ink:#22303a;--ink2:#41505b;--muted:#74808c;--line:#e3dfd4;--grid:#eae6db;--red:#d4553f;--green:#2f9e6f;--blue:#3b7fb0;--gold:#c99a2e;--purple:#7b6fb0;--chip:#f3f1ea;--shadow:0 1px 2px rgba(30,40,50,.05),0 10px 28px rgba(30,40,50,.07)}
[data-theme="dark"]{--bg:#0f1318;--bg2:#0b0e12;--panel:#171d24;--ink:#e6e9ee;--ink2:#c2c9d3;--muted:#8b95a3;--line:#252d36;--grid:#212832;--red:#e0705c;--green:#3ddc97;--blue:#6ea8fe;--gold:#e0b44a;--purple:#a99be0;--chip:#1d242c}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(180deg,var(--bg),var(--bg2));color:var(--ink);font-family:-apple-system,"Segoe UI","Microsoft YaHei",system-ui,sans-serif;line-height:1.6;font-size:14px}
header{position:sticky;top:0;z-index:20;background:var(--panel);border-bottom:1px solid var(--line);box-shadow:var(--shadow)}
.wrap{max-width:1080px;margin:0 auto;padding:0 18px}.htop{display:flex;justify-content:space-between;align-items:center;padding:14px 0}
.brand h1{font-size:19px;margin:0}.brand .d{color:var(--muted);font-size:13px}
#tb{background:var(--chip);border:1px solid var(--line);color:var(--ink);border-radius:999px;padding:6px 12px;cursor:pointer}
section{margin:20px 0}h2{font-size:16px;margin:0 0 10px;display:flex;gap:8px;align-items:center}h2 .bar{width:4px;height:16px;background:var(--red);border-radius:2px;display:inline-block}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);padding:14px 16px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}
.kpi{background:var(--chip);border:1px solid var(--line);border-radius:10px;padding:10px 12px}.kpi .l{font-size:11.5px;color:var(--muted)}.kpi .v{font-size:20px;font-weight:700}
.bars{display:flex;flex-wrap:wrap;gap:10px}.baritem{flex:1;min-width:160px}.baritem .t{font-size:12px;color:var(--muted);margin-bottom:3px}.baritem .r{height:8px;background:var(--grid);border-radius:5px;overflow:hidden}.baritem .r>i{display:block;height:100%;border-radius:5px}.baritem .n{font-size:12px;margin-top:2px}
table{width:100%;border-collapse:collapse;font-size:13px;display:block;overflow-x:auto}th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}thead th{color:var(--muted);font-size:12px;background:var(--panel);position:sticky;top:0}td.num{text-align:right;font-variant-numeric:tabular-nums}
.up{color:var(--red)}.down{color:var(--green)}.tag{font-size:11px;border:1px solid var(--line);border-radius:6px;padding:1px 6px;background:var(--chip);color:var(--ink2)}
.note{color:var(--muted);font-size:12px}footer{color:var(--muted);font-size:12px;text-align:center;padding:24px 0 40px}
"""

JS = r"""
(function(){var b=document.getElementById('tb');function set(t){document.documentElement.dataset.theme=t;b.textContent=t==='dark'?'☀️ 白天':'🌙 夜间';localStorage.setItem('capact-theme',t);}b.addEventListener('click',function(){set(document.documentElement.dataset.theme==='dark'?'light':'dark');});set(localStorage.getItem('capact-theme')||'light');})();
"""


def bar_block(title, dist, total, color):
    if not dist:
        return ""
    items = []
    for k, v in dist.items():
        pct = v / total * 100 if total else 0
        items.append(f'<div class="baritem"><div class="t">{k}</div><div class="r"><i style="width:{pct:.1f}%;background:{color}"></i></div><div class="n">{v} 家 · {pct:.0f}%</div></div>')
    return f'<div class="note" style="margin:10px 0 4px">{title}</div><div class="bars">{"".join(items)}</div>'


def kpi(l, v, s=""):
    return f'<div class="kpi"><div class="l">{l}</div><div class="v">{v}</div><div class="note">{s}</div></div>'


def render(data):
    d = data
    inc, bb, seo = d["inc"], d["buyback"], d["seo"]
    inc_dir = inc["dir"]
    up = inc_dir.get("增持", 0)
    dn = inc_dir.get("减持", 0)

    inc_rows = "".join(
        f'<tr><td>{r["name"]} <span class="note">{r["code"]}</span></td>'
        f'<td><span class="tag">{r["board"]}</span></td>'
        f'<td><b class="{"up" if r["dir"]=="增持" else "down"}">{r["dir"]}</b></td>'
        f'<td>{r["holder"] or "—"}</td>'
        f'<td class="num">{r["num"] if r["num"] is not None else "—"}</td>'
        f'<td class="num">{("%+.2f%%" % r["rate"]) if r["rate"] is not None else "—"}</td>'
        f'<td class="note">{r["date"]}</td><td class="note">{r["cap"]}</td></tr>'
        for r in inc["rows"])

    bb_rows = "".join(
        f'<tr><td>{r["name"]} <span class="note">{r["code"]}</span></td>'
        f'<td><span class="tag">{r["board"]}</span></td>'
        f'<td class="num">{r["amt"]:.2f}</td><td class="num">{r["times"]}</td>'
        f'<td>{r["purpose"]}</td><td class="note">{r["last"]}</td><td class="note">{r["cap"]}</td></tr>'
        for r in bb["rows"])

    seo_rows = "".join(
        f'<tr><td>{r["name"]} <span class="note">{r["code"]}</span></td>'
        f'<td><span class="tag">{r["board"]}</span></td>'
        f'<td>{r["type"]}</td><td class="num">{r["amount"]:.2f}</td>'
        f'<td class="note">{r["way"]}</td><td class="note">{r["date"]}</td><td class="note">{r["cap"]}</td></tr>'
        for r in seo["rows"])

    body = f"""
<header><div class="wrap"><div class="htop"><div class="brand"><h1>资本动作月报 · 增减持 / 回购 / 募资</h1><div class="d">{d['start']} ~ {d['date']}（近 {d['days']} 天）</div></div><button id="tb">🌙 夜间</button></div></div></header>
<div class="wrap">
  <section class="card"><div class="kpis">
    {kpi("股东增减持", f'{inc["n"]} 条', f'增持 {up} / 减持 {dn}')}
    {kpi("回购（实施）", f'{bb["n"]} 家', f'合计 {bb["total_amt_yi"]:.1f} 亿')}
    {kpi("募资（增发）", f'{seo["n"]} 家', f'合计 {seo["total_amt_yi"]:.1f} 亿')}
  </div></section>

  <section><h2><span class="bar"></span>一、股东增减持（近一月 · 按公告日倒序）</h2>
    <div class="card">{bar_block("增持 / 减持 分布", inc_dir, inc["n"], "#3b7fb0")}
      {bar_block("公司板块分布", inc["board"], inc["n"], "#7b6fb0")}
      <div class="note" style="margin-top:6px">方向按持股比例变动（CHANGE_RATE）符号判定：正=增持、负=减持。</div></div>
    <div class="card"><table><thead><tr><th>公司</th><th>板块</th><th>方向</th><th>股东</th><th>变动数量</th><th>变动比例</th><th>公告日</th><th>市值档</th></tr></thead><tbody>{inc_rows}</tbody></table></div>
  </section>

  <section><h2><span class="bar"></span>二、回购（近一月实施 · 按最新公告日倒序）</h2>
    <div class="card">{bar_block("回购用途（按公司数）", bb["purpose"], bb["n"], "#c99a2e")}
      {bar_block("公司板块分布", bb["board"], bb["n"], "#7b6fb0")}
      <div class="note" style="margin-top:6px">用途：巨潮“回购”公告标题关键词分类（注销/减资、股权激励、员工持股、可转债、市值管理），未命中记“未披露”；回购金额为区间内实施金额合计。</div></div>
    <div class="card"><table><thead><tr><th>公司</th><th>板块</th><th>回购金额(亿)</th><th>次数</th><th>用途</th><th>最新公告</th><th>市值档</th></tr></thead><tbody>{bb_rows}</tbody></table></div>
  </section>

  <section><h2><span class="bar"></span>三、募资（近一月增发/再融资 · 按发行日倒序）</h2>
    <div class="card">{bar_block("募资类型", seo["type"], seo["n"], "#3b7fb0")}
      {bar_block("公司板块分布", seo["board"], seo["n"], "#7b6fb0")}
      <div class="note" style="margin-top:6px">来源：东财增发明细（SEO），按发行日（ISSUE_DATE/LISTING_DATE）筛近一月；金额为募资总额。</div></div>
    <div class="card"><table><thead><tr><th>公司</th><th>板块</th><th>类型</th><th>募资额(亿)</th><th>发行方式</th><th>发行日</th><th>市值档</th></tr></thead><tbody>{seo_rows}</tbody></table></div>
  </section>

  <section><h2><span class="bar"></span>口径与说明</h2><div class="card note">
    • 增减持：东财“股东增减持”（RPT_SHARE_HOLDER_INCREASE），按公告日近一月；方向取持股比例变动符号。<br>
    • 回购：东财“回购实施”（RPTA_WEB_GPHG）近一月明细按公司汇总；用途字段缺失，用巨潮“回购”公告标题关键词做尽力分类。<br>
    • 募资：东财增发明细（RPT_SEO_DETAIL）按发行日近一月；类型按发行方式粗分（定增/配股/增发）。<br>
    • 公司类型：板块（沪/深主板、创业板、科创板、北交所）+ 市值档（大盘≥500亿/中盘100–500/小盘&lt;100）；行业与国企/民企性质未纳入。<br>
    • 数据为公开信息整理，金额/数量口径以公告为准；不构成投资建议。
  </div></section>
  <footer>生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')} · Buddy Stock 资本动作月报</footer>
</div>
<script>{JS}</script>"""
    head = ('<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>资本动作月报 {d["date"]}</title><style>{CSS}</style></head><body>')
    return head + body + "</body></html>"


def build_index(dates):
    rows = "".join(f'<tr><td><a href="资本动作_{x}.html"><b>{x}</b></a></td></tr>' for x in sorted(dates, reverse=True))
    body = ('<header><div class="wrap"><div class="htop"><div class="brand"><h1>资本动作月报 · 日期索引</h1></div></div></div></header>'
            f'<div class="wrap"><section class="card"><table><thead><tr><th>日期</th></tr></thead><tbody>{rows}</tbody></table></section></div>'
            f'<script>{JS}</script>')
    head = ('<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>资本动作 · 索引</title><style>{CSS}</style></head><body>')
    return head + body + "</body></html>"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default=None)
    ap.add_argument("--days", type=int, default=31)
    a = ap.parse_args()
    end_iso = a.date or datetime.now().strftime("%Y-%m-%d")
    BASE.mkdir(parents=True, exist_ok=True)
    data = build(a.days, end_iso)
    (BASE / f"资本动作_{end_iso}.html").write_text(render(data), encoding="utf-8")
    dates = sorted(p.stem for p in BASE.glob("资本动作_20*.html"))
    dates = [x.replace("资本动作_", "") for x in dates]
    (BASE / "index.html").write_text(build_index(dates), encoding="utf-8")
    (DATA / "latest.json").write_text(json.dumps({"date": end_iso, "inc_n": data["inc"]["n"],
                                                  "bb_n": data["buyback"]["n"], "bb_amt": data["buyback"]["total_amt_yi"],
                                                  "seo_n": data["seo"]["n"], "seo_amt": data["seo"]["total_amt_yi"]},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"date": end_iso, "inc": data["inc"]["n"], "buyback": data["buyback"]["n"],
                      "buyback_amt": data["buyback"]["total_amt_yi"], "seo": data["seo"]["n"],
                      "seo_amt": data["seo"]["total_amt_yi"],
                      "report": str(BASE / f"资本动作_{end_iso}.html")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
