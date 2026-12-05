#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股交易拥挤度日报（可逐日更新）

用法:
  py crowding_daily.py                  # 最近一个交易日
  py crowding_daily.py 2026-11-20       # 指定交易日
  py crowding_daily.py index            # 只重建索引
  py crowding_daily.py --range 40       # 生成最近 N 个交易日的可点开报告
  py crowding_daily.py --sent-days 60   # 情绪(涨停/连板)回补天数
  py crowding_daily.py --margin-days 15 # 两融回补天数（0=不含两融）
  py crowding_daily.py --fast           # 快速模式（缩短回补）

数据源:
  成交额/换手率历史 : 腾讯财经 newfqkline（日K含换手率%与成交额，约800个交易日）
  实时市值/快照     : 东方财富 ulist（可选，用于两融占市值比；失败不影响主流程）
  涨停/连板/炸板    : 东方财富 涨停池 / 炸板池
  两融余额/融资买入 : 东方财富 datacenter RPTA_WEB_RZRQ_GGMX（按日聚合）

口径:
  交易拥挤度 = 换手率相对自身历史的分位（默认近3年）+ 成交额分位 + 风格/板块/情绪/杠杆合成。
  分位越高 = 越拥挤（过热）；越低 = 越冷清。
  腾讯成交额字段单位为万元，脚本内换算为亿元；换手率字段为 %。

输出:
  ai_agent/stock_platform/报告/A股拥挤度/index.html
  ai_agent/stock_platform/报告/A股拥挤度/拥挤度日报_YYYY-MM-DD.html
  ai_agent/stock_platform/报告/A股拥挤度/data/crowding_cache.json
"""
import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股拥挤度")
DATA = BASE / "data"
CACHE_PATH = DATA / "crowding_cache.json"
LATEST_PATH = DATA / "latest.json"
TOP5_PATH = DATA / "top5_cache.json"
HOLD_SNAP = BASE.parent / "持仓追踪" / "持仓快照_latest.json"
# 持仓主题 -> 中证800行业（用于把组合映射到拥挤度板块）
THEME_SECTOR = {"半导体": "信息技术", "算力/服务器": "信息技术", "智能硬件": "信息技术",
                "工业软件": "信息技术", "光模块/光通信": "通信", "汽车零部件": "可选消费"}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
PCT_WINDOW = 750          # 3年交易日
PCT_WINDOW_1Y = 250
RATIO_BASE = 60           # 活跃度=成交额/过去60日均值
TX_COUNT = 800            # 腾讯返回的日K条数（约3.2年）
RANGE_DEFAULT = 40
SENT_BACKFILL = 60
MARGIN_BACKFILL = 15
MARGIN_MIN_STOCKS = 3500   # 两融每日应有约4490只；低于此视为T+1盘后未完整发布，跳过以免失真

# (code, name, tag)
BROAD = [
    ("000985", "中证全指", "全A"),
    ("000300", "沪深300", "大盘"),
    ("000905", "中证500", "中盘"),
    ("000852", "中证1000", "小盘"),
    ("000688", "科创50", "科创"),
    ("399006", "创业板指", "成长"),
    ("000016", "上证50", "大盘价值"),
    ("000001", "上证综指", "沪市"),
]
STYLE = [("000922", "中证红利", "红利"), ("000926", "中证央企", "央企")]
SECTORS = [
    ("000928", "能源"), ("000929", "材料"), ("000930", "工业"),
    ("000931", "可选消费"), ("000932", "主要消费"), ("000933", "医药"),
    ("000934", "金融地产"), ("000935", "信息技术"), ("000936", "通信"),
    ("000937", "公用事业"),
]
ALL_INDEXES = BROAD + STYLE + SECTORS

SESSION = requests.Session()
SESSION.trust_env = True
SESSION.headers.update({"User-Agent": UA})

TOTAL_SENT_DAYS = [SENT_BACKFILL]
TOTAL_MARGIN_DAYS = [MARGIN_BACKFILL]


# ----------------------------- utils -----------------------------
def iso_to_ymd(s):
    return s.replace("-", "")


def ymd_to_iso(y):
    return f"{y[:4]}-{y[4:6]}-{y[6:]}"


def n0(x):
    return "—" if x is None else f"{x:,.0f}"


def n1(x):
    return "—" if x is None else f"{x:,.1f}"


def n2(x):
    return "—" if x is None else f"{x:,.2f}"


def pp(x):
    return "—" if x is None else f"{x:.1f}%"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def http_get(url, params, headers=None, tries=4, timeout=25):
    last = None
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code == 200 and r.text:
                return r
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(0.6 * (i + 1))
    if last:
        raise last
    raise RuntimeError("http failed")


def idx_le(ys, target_ymd):
    idx = None
    for i, y in enumerate(ys):
        if y <= target_ymd:
            idx = i
        else:
            break
    return idx


def pct_last(vals, idx, window):
    if idx is None or idx >= len(vals) or vals[idx] is None:
        return None
    seg = [v for v in vals[max(0, idx - window + 1):idx + 1] if v is not None]
    if not seg:
        return None
    x = vals[idx]
    c = sum(1 for v in seg if v <= x)
    return round(c / len(seg) * 100, 1)


def val_last(vals, idx):
    if idx is None or idx >= len(vals):
        return None
    return vals[idx]


# ----------------------------- cache -----------------------------
def load_cache():
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"cs": {}, "snap": {}, "margin": {}, "zt": {}, "daily": {}, "meta": {}}


def save_cache(c):
    CACHE_PATH.write_text(json.dumps(c, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ----------------------------- fetchers -----------------------------
def sym_of(code):
    return ("sz" + code) if code.startswith("399") else ("sh" + code)


def fetch_tx_history(code):
    sym = sym_of(code)
    param = f"{sym},day,,,{TX_COUNT},qfq"
    r = http_get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                 {"param": param}, tries=4, timeout=25)
    node = (r.json().get("data") or {}).get(sym) or {}
    arr = node.get("day") or node.get("qfqday") or []
    out = {}
    prev = None
    for row in arr:
        try:
            ymd = str(row[0]).replace("-", "")
            c = float(row[2])
            turn = float(row[7]) if row[7] not in (None, "", "0.00") else None
            amt_wan = float(row[8]) if row[8] not in (None, "") else None
            p = round((c / prev - 1) * 100, 2) if prev else None
            out[ymd] = {"c": c, "p": p,
                        "tv": round(amt_wan / 1e4, 2) if amt_wan is not None else None,
                        "turn": turn}
            prev = c
        except Exception:  # noqa: BLE001
            continue
    return out


def ensure_history(cache):
    for code, name, *_ in ALL_INDEXES:
        try:
            got = fetch_tx_history(code)
            if len(got) >= 60:
                cache["cs"][code] = got
                print(f"[info] tx {code} {name} n={len(got)}", file=sys.stderr)
            else:
                print(f"[warn] tx {code} {name} 数据过少 n={len(got)}", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] tx {code} {e}", file=sys.stderr)
        time.sleep(0.05)


def ensure_snapshot(cache, latest_iso, force=False):
    """可选：东方财富实时快照，仅用于两融占市值比。失败不影响主流程。"""
    if not force and cache["snap"].get(latest_iso):
        return cache["snap"][latest_iso]
    res = {}
    try:
        r = http_get("https://push2.eastmoney.com/api/qt/ulist.np/get",
                     {"fltt": "2", "invt": "2", "secids": "1.000985,1.000300,1.000001",
                      "fields": "f2,f3,f6,f8,f12,f14,f20"}, tries=2, timeout=12)
        for x in (((r.json().get("data") or {}).get("diff")) or []):
            res[str(x.get("f12"))] = {"mktcap": x.get("f20"), "turn": x.get("f8"),
                                      "amt": x.get("f6"), "name": x.get("f14")}
    except Exception:  # noqa: BLE001
        pass
    cache["snap"][latest_iso] = res
    return res


def fetch_margin_day(iso):
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    tot = {"rzrqye": 0.0, "rzye": 0.0, "rqye": 0.0, "rzmre": 0.0, "n": 0}
    page = 1
    while True:
        p = {"reportName": "RPTA_WEB_RZRQ_GGMX",
             "columns": "DATE,MARKET,RZRQYE,RZYE,RQYE,RZMRE",
             "filter": f"(DATE='{iso}')", "pageNumber": str(page), "pageSize": "500",
             "sortColumns": "RZRQYE", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
        d = http_get(url, p, tries=3, timeout=30).json()
        res = d.get("result") or {}
        rows = res.get("data") or []
        pages = res.get("pages") or 0
        for x in rows:
            tot["rzrqye"] += float(x.get("RZRQYE") or 0)
            tot["rzye"] += float(x.get("RZYE") or 0)
            tot["rqye"] += float(x.get("RQYE") or 0)
            tot["rzmre"] += float(x.get("RZMRE") or 0)
            tot["n"] += 1
        if page >= pages or not rows:
            break
        page += 1
        time.sleep(0.03)
    if tot["n"] < MARGIN_MIN_STOCKS:
        if tot["n"]:
            print(f"[warn] margin {iso} 数据不完整 n={tot['n']}（<{MARGIN_MIN_STOCKS}），"
                  f"跳过（多为盘后/T+1 部分发布）", file=sys.stderr)
        return None
    for k in ("rzrqye", "rzye", "rqye", "rzmre"):
        tot[k] = round(tot[k] / 1e8, 2)
    return tot


def ensure_margin(cache, dates, days):
    want = dates[-days:] if days > 0 else []
    for i, iso in enumerate(want):
        if cache["margin"].get(iso, {}).get("n"):
            continue
        try:
            m = fetch_margin_day(iso)
            if m:
                cache["margin"][iso] = m
        except Exception as e:  # noqa: BLE001
            print(f"[warn] margin {iso} {e}", file=sys.stderr)
        if i % 4 == 0:
            print(f"[info] margin {iso} ({i + 1}/{len(want)})", file=sys.stderr)
        time.sleep(0.05)


def fetch_zt(iso):
    base = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
            "Pageindex": "0", "pagesize": "600", "sort": "fbt:asc", "date": iso_to_ymd(iso)}
    out = {"n_zt": 0, "max_lbc": 0, "sum_amt": 0.0, "n_zb": 0, "zb_rate": 0.0, "by_hybk": {}}
    try:
        d = http_get("https://push2ex.eastmoney.com/getTopicZTPool", dict(base), tries=3, timeout=20).json()
        pool = ((d.get("data") or {}).get("pool")) or []
        out["n_zt"] = len(pool)
        for x in pool:
            out["max_lbc"] = max(out["max_lbc"], int(x.get("lbc") or 1))
            out["sum_amt"] += float(x.get("amount") or 0)
            hb = x.get("hybk") or "其他"
            out["by_hybk"][hb] = out["by_hybk"].get(hb, 0) + 1
    except Exception as e:  # noqa: BLE001
        print(f"[warn] zt {iso} {e}", file=sys.stderr)
    out["sum_amt"] = round(out["sum_amt"] / 1e8, 2)
    try:
        d = http_get("https://push2ex.eastmoney.com/getTopicZBPool", dict(base), tries=3, timeout=20).json()
        out["n_zb"] = len(((d.get("data") or {}).get("pool")) or [])
    except Exception:  # noqa: BLE001
        out["n_zb"] = 0
    denom = out["n_zt"] + out["n_zb"]
    out["zb_rate"] = round(out["n_zb"] / denom * 100, 1) if denom else 0.0
    return out


def ensure_zt(cache, dates, days):
    want = dates[-days:] if days > 0 else []
    for i, iso in enumerate(want):
        if iso in cache["zt"]:
            continue
        cache["zt"][iso] = fetch_zt(iso)
        if i % 10 == 0:
            print(f"[info] zt {iso} ({i + 1}/{len(want)})", file=sys.stderr)
        time.sleep(0.05)


# ----------------------------- model -----------------------------
def build_model(cache):
    M = {"tv": {}, "turn": {}, "p": {}, "c": {}, "ys": {}, "ratio": {}, "style": {}, "sector": {}}
    for code, store in cache["cs"].items():
        ys = sorted(store)
        if not ys:
            continue
        M["ys"][code] = ys
        M["tv"][code] = [store[y].get("tv") for y in ys]
        M["turn"][code] = [store[y].get("turn") for y in ys]
        M["p"][code] = [store[y].get("p") for y in ys]
        M["c"][code] = [store[y].get("c") for y in ys]
        tv = M["tv"][code]
        r = []
        for i, v in enumerate(tv):
            if i < RATIO_BASE or v is None:
                r.append(None)
                continue
            base = mean([x for x in tv[i - RATIO_BASE:i] if x])
            r.append(v / base if base else None)
        M["ratio"][code] = r

    def art(a, b):
        ya, yb = M["ys"].get(a, []), M["ys"].get(b, [])
        common = sorted(set(ya) & set(yb))
        va = dict(zip(ya, M["tv"][a]))
        vb = dict(zip(yb, M["tv"][b]))
        return common, [va[y] / vb[y] if va.get(y) and vb.get(y) else None for y in common]

    for key, (a, b) in {"small_large": ("000852", "000300"),
                        "growth_large": ("000688", "000300")}.items():
        M["style"][key] = art(a, b)

    codes = [c for c, _ in SECTORS]
    dd = {}
    for c in codes:
        for y, v in zip(M["ys"].get(c, []), M["tv"].get(c, [])):
            if v:
                dd.setdefault(y, {})[c] = v
    ys = [y for y in sorted(dd) if len(dd[y]) == len(codes)]
    top3, hhi, tot = [], [], []
    for y in ys:
        d = dd[y]
        T = sum(d.values())
        sh = [d[c] / T for c in codes]
        s = sorted(sh, reverse=True)
        top3.append(sum(s[:3]) * 100)
        hhi.append(sum(x * x for x in sh))
        tot.append(T)
    M["sector"] = {"codes": codes, "dd": dd, "ys": ys, "top3": top3, "hhi": hhi, "tot": tot}
    return M


def tier_of(score):
    if score is None:
        return ("—", "#8a8f98")
    if score >= 82:
        return ("过热", "#d4553f")
    if score >= 68:
        return ("拥挤", "#d4883f")
    if score >= 55:
        return ("偏热", "#c99a2e")
    if score >= 42:
        return ("中性", "#2f9e6f")
    if score >= 28:
        return ("偏冷", "#3b7fb0")
    return ("冷清", "#4a6fa5")


def composite(comps):
    W = {"turn": 0.22, "amt": 0.12, "ratio": 0.08, "small": 0.15,
         "growth": 0.14, "conc": 0.11, "senti": 0.10, "lev": 0.08}
    s = 0.0
    tw = 0.0
    for k, w in W.items():
        v = comps.get(k)
        if v is not None:
            s += w * v
            tw += w
    return round(s / tw, 1) if tw else None


# ----------------------------- sentiment / margin -----------------------------
def senti_stats(cache, M, dates, iso):
    iso_list = [d for d in dates if d <= iso and cache["zt"].get(d) is not None]
    if iso not in iso_list:
        return None
    zt = [cache["zt"][d]["n_zt"] for d in iso_list]
    lb = [cache["zt"][d]["max_lbc"] for d in iso_list]
    share = []
    for d in iso_list:
        tv = val_last(M["tv"].get("000985", []), idx_le(M["ys"].get("000985", []), iso_to_ymd(d)))
        share.append((cache["zt"][d].get("sum_amt", 0.0) / tv * 100) if tv else None)

    def last_pct(arr):
        seg = [v for v in arr[-60:] if v is not None]
        x = arr[-1]
        if x is None or not seg:
            return None
        return round(sum(1 for v in seg if v <= x) / len(seg) * 100, 1)

    zt_p, lb_p, sh_p = last_pct(zt), last_pct(lb), last_pct(share)
    today = cache["zt"][iso]
    if sh_p is not None:
        score = round(0.55 * (zt_p or 0) + 0.30 * (lb_p or 0) + 0.15 * sh_p, 1)
    else:
        score = round(0.65 * (zt_p or 0) + 0.35 * (lb_p or 0), 1)
    return {"n_zt": today["n_zt"], "max_lbc": today["max_lbc"], "n_zb": today["n_zb"],
            "zb_rate": today["zb_rate"], "sum_amt": today["sum_amt"],
            "share": (share[-1] or 0.0), "zt_p": zt_p, "lb_p": lb_p, "sh_p": sh_p,
            "score": score, "window": len(iso_list[-60:]), "by_hybk": today.get("by_hybk", {})}


def margin_stats(cache, M, dates, iso, mktcap_yi):
    iso_list = [d for d in dates if d <= iso and cache["margin"].get(d, {}).get("n")]
    if iso not in iso_list:
        return None
    tot = [cache["margin"][d]["rzrqye"] for d in iso_list]
    buy_share = []
    for d in iso_list:
        tv = val_last(M["tv"].get("000985", []), idx_le(M["ys"].get("000985", []), iso_to_ymd(d)))
        buy_share.append(cache["margin"][d]["rzmre"] / tv * 100 if tv else None)

    def last_pct(arr):
        seg = [v for v in arr[-60:] if v is not None]
        x = arr[-1]
        if x is None or not seg:
            return None
        return round(sum(1 for v in seg if v <= x) / len(seg) * 100, 1)

    tot_p, buy_p = last_pct(tot), last_pct(buy_share)
    today = cache["margin"][iso]
    float_pct = (today["rzrqye"] / mktcap_yi * 100) if mktcap_yi else None
    score = None
    if len([v for v in buy_share if v is not None]) >= 8 and tot_p is not None and buy_p is not None:
        score = round(0.5 * buy_p + 0.5 * tot_p, 1)
    return {"rzrqye": today["rzrqye"], "rzye": today["rzye"], "rzmre": today["rzmre"],
            "buy_share": (buy_share[-1] or 0.0), "float_pct": float_pct,
            "tot_p": tot_p, "buy_p": buy_p, "score": score, "window": len(iso_list[-60:])}


# ----------------------------- SVG -----------------------------
def svg_line(labels, series, names, colors, width=790, height=250, pct=False, fill=True):
    W, H, pL, pR, pT, pB = width, height, 50, 16, 16, 30
    n = len(labels)
    allv = [v for s in series for v in s if v is not None]
    if not allv:
        return '<div class="empty">暂无数据</div>'
    if pct:
        ymin, ymax = 0, 100
    else:
        ymin, ymax = min(allv), max(allv)
        if ymax == ymin:
            ymax = ymin + 1
        pad = (ymax - ymin) * 0.08
        ymin = max(0, ymin - pad) if min(allv) >= 0 else ymin - pad
        ymax += pad

    def X(i):
        return pL + (i / (n - 1)) * (W - pL - pR) if n > 1 else pL + (W - pL - pR) / 2

    def Y(v):
        return pT + (1 - (v - ymin) / (ymax - ymin)) * (H - pT - pB)

    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" preserveAspectRatio="xMidYMid meet">']
    for g in range(5):
        val = ymin + (ymax - ymin) * g / 4
        y = Y(val)
        out.append(f'<line x1="{pL}" y1="{y:.1f}" x2="{W - pR}" y2="{y:.1f}" stroke="var(--grid)"/>')
        lab = f"{val:.0f}%" if pct else (f"{val:,.0f}" if abs(val) >= 10 else f"{val:.2f}")
        out.append(f'<text x="{pL - 6}" y="{y + 3:.1f}" text-anchor="end" class="axis">{lab}</text>')
    if n > 1:
        step = max(1, (n - 1) // 5)
        for i in range(0, n, step):
            out.append(f'<text x="{X(i):.1f}" y="{H - 8}" text-anchor="middle" class="axis">{labels[i]}</text>')
    for si, (s, col) in enumerate(zip(series, colors)):
        pts, paths = [], []
        for i, v in enumerate(s):
            if v is None:
                if pts:
                    paths.append("M " + " L ".join(pts))
                    pts = []
                continue
            pts.append(f"{X(i):.1f},{Y(v):.1f}")
        if pts:
            paths.append("M " + " L ".join(pts))
        if fill and si == 0:
            fidx = [i for i, v in enumerate(s) if v is not None]
            if len(fidx) > 1:
                a, b = fidx[0], fidx[-1]
                area = (f"M {X(a):.1f},{Y(ymin):.1f} L " +
                        " L ".join(f"{X(i):.1f},{Y(s[i]):.1f}" for i in fidx) +
                        f" L {X(b):.1f},{Y(ymin):.1f} Z")
                out.append(f'<path d="{area}" fill="{col}" opacity="0.10"/>')
        for p in paths:
            out.append(f'<path d="{p}" fill="none" stroke="{col}" stroke-width="2"/>')
        fidx = [i for i, v in enumerate(s) if v is not None]
        if fidx:
            i = fidx[-1]
            v = s[i]
            txt = f"{v:.0f}%" if pct else (f"{v:,.0f}" if abs(v) >= 10 else f"{v:.2f}")
            out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3.2" fill="{col}"/>')
            out.append(f'<text x="{X(i) - 4:.1f}" y="{Y(v) - 7:.1f}" text-anchor="end" '
                       f'class="lastlbl" fill="{col}">{txt}</text>')
    lx = W - pR
    for nm, col in reversed(list(zip(names, colors))):
        tw = len(nm) * 13 + 22
        out.append(f'<rect x="{lx - tw + 4}" y="{pT - 4}" width="10" height="10" rx="2" fill="{col}"/>')
        out.append(f'<text x="{lx - tw + 18}" y="{pT + 5}" class="axis">{nm}</text>')
        lx -= tw
    out.append("</svg>")
    return "".join(out)


def svg_bar_line(labels, bars, line, bar_name, line_name, bar_color, line_color,
                 width=790, height=250):
    W, H, pL, pR, pT, pB = width, height, 46, 46, 16, 30
    n = len(labels)
    if n == 0:
        return '<div class="empty">暂无数据</div>'
    bmax = max([b for b in bars if b is not None] or [1]) or 1
    bmax *= 1.2
    lvals = [v for v in line if v is not None] or [1]
    lmax = max(lvals) or 1
    lmax *= 1.2
    bw = (W - pL - pR) / n * 0.6

    def X(i):
        return pL + (i + 0.5) * (W - pL - pR) / n

    def YB(v):
        return pT + (1 - (v / bmax)) * (H - pT - pB)

    def YL(v):
        return pT + (1 - (v / lmax)) * (H - pT - pB)

    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" preserveAspectRatio="xMidYMid meet">']
    for g in range(5):
        y = pT + (H - pT - pB) * g / 4
        out.append(f'<line x1="{pL}" y1="{y:.1f}" x2="{W - pR}" y2="{y:.1f}" stroke="var(--grid)"/>')
    for i, b in enumerate(bars):
        if b is None:
            continue
        x = X(i) - bw / 2
        y = YB(b)
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{H - pB - y:.1f}" '
                   f'fill="{bar_color}" opacity="0.75" rx="1.5"/>')
    pts = [f"{X(i):.1f},{YL(v):.1f}" for i, v in enumerate(line) if v is not None]
    if len(pts) > 1:
        out.append(f'<path d="M {" L ".join(pts)}" fill="none" stroke="{line_color}" stroke-width="2"/>')
    for i, v in enumerate(line):
        if v is not None:
            out.append(f'<circle cx="{X(i):.1f}" cy="{YL(v):.1f}" r="2.4" fill="{line_color}"/>')
    step = max(1, (n - 1) // 6)
    for i in range(0, n, step):
        out.append(f'<text x="{X(i):.1f}" y="{H - 8}" text-anchor="middle" class="axis">{labels[i]}</text>')
    out.append(f'<text x="{pL - 6}" y="{pT + 6}" text-anchor="end" class="axis">{bar_name}</text>')
    out.append(f'<text x="{W - pR + 6}" y="{pT + 6}" text-anchor="start" class="axis">{line_name}</text>')
    out.append("</svg>")
    return "".join(out)


def svg_dual_line(labels, s1, s2, name1, name2, c1, c2, width=790, height=250, markers=None):
    W, H, pL, pR, pT, pB = width, height, 54, 56, 18, 30
    n = len(labels)
    v1 = [v for v in s1 if v is not None]
    v2 = [v for v in s2 if v is not None]
    if not v1 or n < 2:
        return '<div class="empty">数据不足</div>'

    def auto(vals):
        lo, hi = min(vals), max(vals)
        if hi == lo:
            hi = lo + 1
        pad = (hi - lo) * 0.10
        return lo - pad, hi + pad

    y1lo, y1hi = auto(v1)
    y2lo, y2hi = auto(v2)

    def X(i):
        return pL + (i / (n - 1)) * (W - pL - pR)

    def Y1(v):
        return pT + (1 - (v - y1lo) / (y1hi - y1lo)) * (H - pT - pB)

    def Y2(v):
        return pT + (1 - (v - y2lo) / (y2hi - y2lo)) * (H - pT - pB)

    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" preserveAspectRatio="xMidYMid meet">']
    for g in range(5):
        y = pT + (H - pT - pB) * g / 4
        out.append(f'<line x1="{pL}" y1="{y:.1f}" x2="{W - pR}" y2="{y:.1f}" stroke="var(--grid)"/>')
        l1 = y1hi - (y1hi - y1lo) * g / 4
        l2 = y2hi - (y2hi - y2lo) * g / 4
        out.append(f'<text x="{pL - 6}" y="{y + 3:.1f}" text-anchor="end" class="axis">{l1:.0f}%</text>')
        out.append(f'<text x="{W - pR + 6}" y="{y + 3:.1f}" text-anchor="start" class="axis">{l2:.0f}</text>')
    step = max(1, (n - 1) // 5)
    for i in range(0, n, step):
        out.append(f'<text x="{X(i):.1f}" y="{H - 8}" text-anchor="middle" class="axis">{labels[i]}</text>')

    def poly(vals, Yfn, col):
        pts = [f"{X(i):.1f},{Yfn(v):.1f}" for i, v in enumerate(vals) if v is not None]
        if len(pts) > 1:
            out.append(f'<path d="M {" L ".join(pts)}" fill="none" stroke="{col}" stroke-width="2"/>')

    poly(s1, Y1, c1)
    poly(s2, Y2, c2)
    li1 = [i for i, v in enumerate(s1) if v is not None]
    if li1:
        i = li1[-1]
        out.append(f'<circle cx="{X(i):.1f}" cy="{Y1(s1[i]):.1f}" r="3" fill="{c1}"/>')
        out.append(f'<text x="{X(i):.1f}" y="{Y1(s1[i]) - 6:.1f}" text-anchor="middle" class="lastlbl" fill="{c1}">{s1[i]:.1f}%</text>')
    li2 = [i for i, v in enumerate(s2) if v is not None]
    if li2:
        i = li2[-1]
        out.append(f'<circle cx="{X(i):.1f}" cy="{Y2(s2[i]):.1f}" r="3" fill="{c2}"/>')
        out.append(f'<text x="{X(i):.1f}" y="{Y2(s2[i]) + 14:.1f}" text-anchor="middle" class="lastlbl" fill="{c2}">{s2[i]:.0f}</text>')
    if markers:
        for mi, kind, lab in markers:
            x = X(mi)
            col = "#d4553f" if kind == "peak" else "#2f9e6f"
            mk = "▲" if kind == "peak" else "▼"
            out.append(f'<line x1="{x:.1f}" y1="{pT + 12}" x2="{x:.1f}" y2="{H - pB}" '
                       f'stroke="{col}" stroke-dasharray="3 3" opacity="0.45"/>')
            out.append(f'<text x="{x:.1f}" y="{pT + 11}" text-anchor="middle" class="lastlbl" '
                       f'fill="{col}">{mk}{lab}</text>')
    out.append(f'<text x="{pL + 4}" y="{pT + 2}" class="axis" fill="{c1}">■ {name1}</text>')
    out.append(f'<text x="{W - pR - 130}" y="{pT + 2}" class="axis" fill="{c2}">■ {name2}</text>')
    out.append("</svg>")
    return "".join(out)


def svg_gauge(score, color):
    v = 0 if score is None else max(0, min(100, score))
    ang = math.radians(180 - v * 1.8)

    def pt(r):
        return (120 + r * math.cos(ang), 120 - r * math.sin(ang))

    x, y = pt(90)
    out = ['<svg viewBox="0 0 240 150" class="gauge" preserveAspectRatio="xMidYMid meet">']
    out.append('<path d="M 30 120 A 90 90 0 0 1 210 120" fill="none" stroke="var(--grid)" stroke-width="16" stroke-linecap="round"/>')
    if v > 0:
        large = 1 if v > 50 else 0
        out.append(f'<path d="M 30 120 A 90 90 0 {large} 1 {x:.1f} {y:.1f}" fill="none" stroke="{color}" '
                   f'stroke-width="16" stroke-linecap="round"/>')
    nx, ny = pt(64)
    out.append(f'<line x1="120" y1="120" x2="{nx:.1f}" y2="{ny:.1f}" stroke="var(--ink)" stroke-width="2.5"/>')
    out.append('<circle cx="120" cy="120" r="5" fill="var(--ink)"/>')
    out.append(f'<text x="120" y="100" text-anchor="middle" class="gscore" fill="{color}">{n1(score)}</text>')
    out.append('<text x="30" y="140" text-anchor="middle" class="axis">冷清</text>')
    out.append('<text x="210" y="140" text-anchor="middle" class="axis">过热</text>')
    out.append("</svg>")
    return "".join(out)


# ----------------------------- compute -----------------------------
def compute_day(cache, M, iso, dates, latest_iso):
    ymd = iso_to_ymd(iso)
    snap = cache["snap"].get(latest_iso, {})
    is_latest = (iso == latest_iso)

    def P(code, field, window):
        return pct_last(M[field].get(code, []), idx_le(M["ys"].get(code, []), ymd), window)

    def V(code, field):
        return val_last(M[field].get(code, []), idx_le(M["ys"].get(code, []), ymd))

    total_tv = V("000985", "tv")
    turn = V("000985", "turn")
    amt_pct3 = P("000985", "tv", PCT_WINDOW)
    amt_pct1 = P("000985", "tv", PCT_WINDOW_1Y)
    turn_pct3 = P("000985", "turn", PCT_WINDOW)
    turn_pct1 = P("000985", "turn", PCT_WINDOW_1Y)
    ratio = V("000985", "ratio")
    ratio_pct3 = P("000985", "ratio", PCT_WINDOW)
    mktcap_yi = ((snap.get("000985") or {}).get("mktcap") or None)
    mktcap_yi = (mktcap_yi / 1e8) if mktcap_yi else None

    indices = []
    for code, name, tag in BROAD:
        ig = idx_le(M["ys"].get(code, []), ymd)
        indices.append({
            "code": code, "name": name, "tag": tag,
            "tv": val_last(M["tv"].get(code, []), ig),
            "turn": val_last(M["turn"].get(code, []), ig),
            "p3": pct_last(M["turn"].get(code, []), ig, PCT_WINDOW),
            "p3_amt": pct_last(M["tv"].get(code, []), ig, PCT_WINDOW),
            "p1": pct_last(M["turn"].get(code, []), ig, PCT_WINDOW_1Y),
            "chg": val_last(M["p"].get(code, []), ig),
        })

    def style_at(key):
        ys, vals = M["style"][key]
        j = idx_le(ys, ymd)
        return val_last(vals, j), pct_last(vals, j, PCT_WINDOW)

    small_ratio, small_ratio_pct = style_at("small_large")
    growth_ratio, growth_ratio_pct = style_at("growth_large")

    small_pct = P("000852", "turn", PCT_WINDOW)
    gp = [x for x in [P("000688", "turn", PCT_WINDOW), P("399006", "turn", PCT_WINDOW)] if x is not None]
    growth_pct = round(sum(gp) / len(gp), 1) if gp else None

    sec = M["sector"]
    si = idx_le(sec["ys"], ymd)
    sector_rows = []
    top3 = top3_pct3 = hhi = hhi_pct3 = sec_total = None
    if si is not None:
        y = sec["ys"][si]
        d = sec["dd"][y]
        sec_total = sec["tot"][si]
        for c, name in SECTORS:
            ig = idx_le(M["ys"].get(c, []), ymd)
            sector_rows.append({
                "code": c, "name": name, "tv": d[c], "share": d[c] / sec_total * 100,
                "turn": val_last(M["turn"].get(c, []), ig),
                "p3": pct_last(M["turn"].get(c, []), ig, PCT_WINDOW),
                "chg": val_last(M["p"].get(c, []), ig),
            })
        sector_rows.sort(key=lambda r: -(r["p3"] or 0))
        top3 = sec["top3"][si]
        hhi = sec["hhi"][si]
        top3_pct3 = pct_last(sec["top3"], si, PCT_WINDOW)
        hhi_pct3 = pct_last(sec["hhi"], si, PCT_WINDOW)

    senti = senti_stats(cache, M, dates, iso) if TOTAL_SENT_DAYS[0] > 0 else None
    margin = margin_stats(cache, M, dates, iso, mktcap_yi) if TOTAL_MARGIN_DAYS[0] > 0 else None

    comps = {"turn": turn_pct3, "amt": amt_pct3, "ratio": ratio_pct3, "small": small_pct,
             "growth": growth_pct, "conc": top3_pct3,
             "senti": (senti or {}).get("score"), "lev": (margin or {}).get("score")}
    score = composite(comps)
    tier, tier_color = tier_of(score)

    t5 = load_top5()
    t5d = [d for d in sorted(t5) if d <= iso]
    top5 = None
    if t5d:
        last = t5d[-1]
        cur = t5[last]
        vals = [t5[d].get("share") for d in t5d if t5[d].get("share") is not None]
        rank = round(sum(1 for v in vals if v <= cur.get("share", 0)) / len(vals) * 100, 1) if vals else None
        top5 = {"date": last, "share": cur.get("share"), "src": cur.get("src"),
                "n": cur.get("n"), "top_n": cur.get("top_n"), "pct": rank, "window": len(vals),
                "min": round(min(vals), 1) if vals else None,
                "max": round(max(vals), 1) if vals else None,
                "avg": round(sum(vals) / len(vals), 1) if vals else None}

    top5_series = None
    if t5d:
        t5d2 = t5d[-500:]
        _ys = M["ys"].get("000001", [])
        _cs = M["c"].get("000001", [])
        _cmap = {ymd_to_iso(y): c for y, c in zip(_ys, _cs)}
        _shares = [t5[d].get("share") for d in t5d2]
        _marks = detect_turns(t5d2, _shares) if len(t5d2) >= 60 else []
        top5_series = {"labels": t5d2, "shares": _shares,
                       "index": [_cmap.get(d) for d in t5d2],
                       "turns": [{"i": i, "kind": k, "label": lab} for i, k, lab in _marks]}

    ctx = {
        "iso": iso, "ymd": ymd, "is_latest": is_latest, "latest_iso": latest_iso,
        "total_tv": total_tv, "turn": turn, "amt_pct3": amt_pct3, "amt_pct1": amt_pct1,
        "turn_pct3": turn_pct3, "turn_pct1": turn_pct1, "ratio": ratio, "ratio_pct3": ratio_pct3,
        "mktcap_yi": mktcap_yi, "indices": indices,
        "small_ratio": small_ratio, "small_ratio_pct": small_ratio_pct,
        "growth_ratio": growth_ratio, "growth_ratio_pct": growth_ratio_pct,
        "sector_rows": sector_rows, "sec_total": sec_total, "top3": top3,
        "top3_pct3": top3_pct3, "hhi": hhi, "hhi_pct3": hhi_pct3,
        "senti": senti, "margin": margin, "comps": comps, "score": score,
        "tier": tier, "tier_color": tier_color, "top5": top5, "top5_series": top5_series,
        "charts": build_charts(cache, M, iso, ymd, dates),
    }
    ctx["insights"] = make_insights(ctx)
    ctx["analog"] = find_analog(M, ymd, turn_pct3)
    return ctx


def detect_turns(dates, vals, win=10, min_prom=1.2, min_gap=25, topk=8):
    """在 TOP5%占比序列上找关键峰/谷（局部极值+最小显著性+最小间隔）。"""
    n = len(vals)
    if n < win * 2 + 1:
        return []
    cand = []
    for i in range(win, n - win):
        v = vals[i]
        if v is None:
            continue
        seg = [x for x in vals[i - win:i + win + 1] if x is not None]
        if not seg:
            continue
        if v >= max(seg):
            prom = v - min(seg)
            if prom >= min_prom:
                cand.append((prom, i, "peak", v))
        elif v <= min(seg):
            prom = max(seg) - v
            if prom >= min_prom:
                cand.append((prom, i, "trough", v))
    cand.sort(key=lambda z: -z[0])
    chosen = []
    for prom, i, kind, v in cand:
        if all(abs(i - j) >= min_gap for _, j, _, _ in chosen):
            chosen.append((prom, i, kind, v))
        if len(chosen) >= topk:
            break
    chosen.sort(key=lambda z: z[1])
    return [(i, kind, f"{dates[i][5:]} {v:.0f}%") for _, i, kind, v in chosen]


def build_charts(cache, M, iso, ymd, dates):
    charts = {}
    ys = M["ys"].get("000985", [])
    if not ys:
        return charts
    idxs = list(range(len(ys)))
    last_n = idxs[-120:]
    labels = [ymd_to_iso(ys[i])[5:] for i in last_n]
    tv = [M["tv"]["000985"][i] for i in last_n]
    full = M["tv"]["000985"]
    ma = []
    for i in last_n:
        seg = [x for x in full[max(0, i - 59):i + 1] if x is not None]
        ma.append(sum(seg) / len(seg) if seg else None)
    charts["amt"] = svg_line(labels, [tv, ma], ["成交额(亿)", "60日均"], ["#3b7fb0", "#d4883f"])
    turn = [M["turn"]["000985"][i] for i in last_n]
    charts["turnl"] = svg_line(labels, [turn], ["换手率%"], ["#7b6fb0"])
    pctv = [pct_last(M["turn"]["000985"], i, PCT_WINDOW) for i in last_n]
    charts["pctp"] = svg_line(labels, [pctv], ["换手率3年分位"], ["#d4553f"], pct=True)
    zt_dates = [d for d in dates if d <= iso and cache["zt"].get(d)][-60:]
    if zt_dates:
        charts["senti"] = svg_bar_line([d[5:] for d in zt_dates],
                                       [cache["zt"][d]["n_zt"] for d in zt_dates],
                                       [cache["zt"][d]["max_lbc"] for d in zt_dates],
                                       "涨停数", "连板", "#d4553f", "#c99a2e")
    m_dates = [d for d in dates if d <= iso and cache["margin"].get(d, {}).get("n")][-45:]
    if len(m_dates) >= 2:
        bs = []
        for d in m_dates:
            tvv = val_last(M["tv"].get("000985", []), idx_le(M["ys"].get("000985", []), iso_to_ymd(d)))
            bs.append(cache["margin"][d]["rzmre"] / tvv * 100 if tvv else None)
        charts["margin"] = svg_line([d[5:] for d in m_dates], [bs], ["融资买入/成交额%"], ["#7b6fb0"])
    # TOP5% 成交拥挤度 vs 上证（近2年，约500交易日，标注关键峰/谷）
    t5 = load_top5()
    t5d = [d for d in sorted(t5) if d <= iso][-500:]
    if len(t5d) >= 2:
        ys1 = M["ys"].get("000001", [])
        cs1 = M["c"].get("000001", [])
        cmap = {ymd_to_iso(y): c for y, c in zip(ys1, cs1)}
        shares = [t5[d].get("share") for d in t5d]
        marks = detect_turns(t5d, shares) if len(t5d) >= 60 else []
        charts["top5"] = svg_dual_line([d[5:] for d in t5d], shares,
                                       [cmap.get(d) for d in t5d], "TOP5%成交占比", "上证指数",
                                       "#d4553f", "#3b7fb0", markers=marks)
    return charts


def find_analog(M, ymd, today_pct):
    if today_pct is None:
        return None
    ys = M["ys"].get("000985", [])
    turn = M["turn"].get("000985", [])
    cl = M["c"].get("000985", [])
    n = len(ys)
    end = idx_le(ys, ymd)
    if end is None or n < 60:
        return None
    for i in range(end - 21, max(0, n - 520), -1):
        p = pct_last(turn, i, PCT_WINDOW)
        if p is not None and abs(p - today_pct) <= 3:
            j = min(i + 20, n - 1)
            if cl[i] and cl[j]:
                ret = (cl[j] / cl[i] - 1) * 100
                return (f"历史类比：上次全A换手率3年分位接近（±3pct）为 "
                        f"<b>{ymd_to_iso(ys[i])}</b>（分位 {p:.0f}%），其后20个交易日全A "
                        f"<b>{ret:+.1f}%</b>。")
    return None


def make_insights(ctx):
    out = []
    if ctx["turn"] is not None:
        out.append(f"全A换手率 <b>{ctx['turn']:.2f}%</b>，处于近3年 <b>{pp(ctx['turn_pct3'])}</b> 分位；"
                   f"成交额 <b>{n0(ctx['total_tv'])}亿</b>（3年分位 {pp(ctx['amt_pct3'])}），"
                   f"量能 <b>{n1(ctx['ratio'])}倍</b>于60日均值（分位 {pp(ctx['ratio_pct3'])}）。")
    rows = ctx["sector_rows"]
    if rows:
        hot, cold = rows[0], rows[-1]
        chg_h = f"{hot['chg']:+.2f}%" if hot["chg"] is not None else "—"
        out.append(f"板块最拥挤：<b>{hot['name']}</b>（换手率3年分位 {pp(hot['p3'])}，今日 {chg_h}）；"
                   f"最冷清：<b>{cold['name']}</b>（{pp(cold['p3'])}）。"
                   f"前3行业成交占比 <b>{ctx['top3']:.1f}%</b>（3年分位 {pp(ctx['top3_pct3'])}）。")
    if ctx["small_ratio"] is not None:
        if ctx["small_ratio_pct"] is None:
            st = "—"
        elif ctx["small_ratio_pct"] >= 60:
            st = "偏向小盘（小盘更拥挤）"
        elif ctx["small_ratio_pct"] <= 40:
            st = "偏向大盘"
        else:
            st = "风格均衡"
        out.append(f"中证1000/沪深300 成交额比 <b>{ctx['small_ratio']:.2f}</b>"
                   f"（3年分位 {pp(ctx['small_ratio_pct'])}）→ {st}。")
    s = ctx["senti"]
    if s:
        hot_hy = ""
        if s.get("by_hybk"):
            top = sorted(s["by_hybk"].items(), key=lambda kv: -kv[1])[:3]
            hot_hy = "；涨停集中：" + "、".join(f"{k}({v})" for k, v in top)
        out.append(f"情绪：涨停 <b>{s['n_zt']}</b> 家、最高连板 <b>{s['max_lbc']}</b> 板、"
                   f"炸板率 <b>{s['zb_rate']:.1f}%</b>；涨停成交占全A <b>{s['share']:.1f}%</b>"
                   f"（60日分位 {pp(s['zt_p'])}）{hot_hy}。")
    m = ctx["margin"]
    if m:
        out.append(f"杠杆：融资买入 <b>{n0(m['rzmre'])}亿</b>，占成交额 <b>{m['buy_share']:.2f}%</b>；"
                   f"两融余额 <b>{n0(m['rzrqye'])}亿</b>（占全A总市值 {pp(m['float_pct'])}，窗口分位 {pp(m['tot_p'])}）。")
    if ctx.get("analog"):
        out.append(ctx["analog"])
    sc = ctx["score"]
    if sc is not None:
        if sc >= 72:
            out.append("⚠️ 综合拥挤度处于高位，历史上高分位后常见波动放大/短期回调，注意控制仓位、勿盲目追高。")
        elif sc <= 30:
            out.append("💡 综合拥挤度处于低位，情绪偏冷，若量能企稳往往对应中期机会，可关注超跌与左侧布局。")
        else:
            out.append("整体处于中性区间，关注成交额/换手率能否持续放大以及板块轮动方向。")
    return out


# ----------------------------- HTML -----------------------------
CSS = r"""
:root{--bg:#f4f2ec;--bg2:#ece9df;--panel:#ffffff;--ink:#243038;--ink2:#41505b;--muted:#74808c;
--line:#e3dfd4;--grid:#eae6db;--red:#d4553f;--gold:#c99a2e;--orange:#d4883f;--green:#2f9e6f;
--blue:#3b7fb0;--purple:#7b6fb0;--chip:#f3f1ea;--shadow:0 1px 2px rgba(30,40,50,.05),0 8px 24px rgba(30,40,50,.06)}
[data-theme="dark"]{--bg:#0f1318;--bg2:#0b0e12;--panel:#171d24;--ink:#e6e9ee;--ink2:#c2c9d3;--muted:#8b95a3;
--line:#252d36;--grid:#212832;--red:#e0705c;--gold:#e0b44a;--orange:#e09a5a;--green:#3ddc97;--blue:#6ea8fe;
--purple:#a99be0;--chip:#1d242c;--shadow:0 1px 3px rgba(0,0,0,.4),0 12px 30px rgba(0,0,0,.3)}
*{box-sizing:border-box}body{margin:0;background:linear-gradient(180deg,var(--bg),var(--bg2));color:var(--ink);
font-family:-apple-system,"Segoe UI","Microsoft YaHei",system-ui,sans-serif;line-height:1.55;font-size:14px}
.wrap{max-width:1080px;margin:0 auto;padding:0 18px}
header{background:var(--panel);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20;box-shadow:var(--shadow)}
.htop{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:14px 0}
.brand{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.brand h1{font-size:19px;margin:0;letter-spacing:.5px}
.brand .d{color:var(--muted);font-size:13px}
.brand .live{font-size:11px;color:var(--green);border:1px solid var(--green);border-radius:999px;padding:1px 8px}
#themeBtn{background:var(--chip);color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:7px 13px;font-size:13px;cursor:pointer}
.nav{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding:0 0 12px;font-size:13px}
.nav a{color:var(--ink2);text-decoration:none;border:1px solid var(--line);border-radius:8px;padding:4px 10px;background:var(--panel)}
.nav a:hover{border-color:var(--blue);color:var(--blue)}
.nav .sep{color:var(--muted);margin:0 2px}.nav .dis{opacity:.4;pointer-events:none}
section{margin:22px 0}
h2{font-size:16px;margin:0 0 12px;display:flex;align-items:center;gap:8px}
h2 .bar{width:4px;height:16px;background:var(--red);border-radius:2px;display:inline-block}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.hero{display:grid;grid-template-columns:260px 1fr;gap:18px;padding:20px}
@media(max-width:720px){.hero{grid-template-columns:1fr}}
.gauge{width:100%;max-width:260px}.gscore{font-size:30px;font-weight:700}
.hero .tier{font-size:22px;font-weight:700;margin:2px 0 4px}
.hero .sum{color:var(--ink2);font-size:13.5px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:12px}
.kpi{background:var(--chip);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.k-label{font-size:11.5px;color:var(--muted)}.k-val{font-size:20px;font-weight:700;margin:2px 0}
.k-sub{font-size:11.5px;color:var(--muted)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:820px){.grid2{grid-template-columns:1fr}}
.chartbox{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:12px 10px 6px;box-shadow:var(--shadow)}
.chartbox .t{font-size:12.5px;color:var(--muted);margin:0 6px 4px}
.chart{width:100%;height:auto;display:block}.axis{fill:var(--muted);font-size:10px}
.lastlbl{font-size:11px;font-weight:700}.empty{color:var(--muted);text-align:center;padding:24px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 8px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,td:first-child{text-align:left}
thead th{color:var(--muted);font-weight:600;font-size:12px;position:sticky;top:0;background:var(--panel)}
tbody tr:hover{background:var(--chip)}
.bar-cell{display:flex;align-items:center;gap:8px;justify-content:flex-end}
.mini{height:7px;border-radius:4px;background:var(--grid);width:70px;overflow:hidden;display:inline-block;vertical-align:middle}
.mini>i{display:block;height:100%;border-radius:4px}
.tag{font-size:11px;border-radius:6px;padding:1px 7px;border:1px solid var(--line);color:var(--ink2);background:var(--chip)}
.badge{font-size:11.5px;font-weight:700;border-radius:999px;padding:2px 10px;color:#fff}
.up{color:var(--red)}.down{color:var(--green)}
ul.ins{margin:0;padding-left:0;list-style:none}
ul.ins li{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--blue);border-radius:10px;padding:10px 14px;margin-bottom:9px;box-shadow:var(--shadow)}
.mini-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin-bottom:12px}
.note{color:var(--muted);font-size:12px}
footer{color:var(--muted);font-size:12px;text-align:center;padding:26px 0 40px}
.tblwrap{overflow-x:auto}
"""

JS = r"""
(function(){
  var btn=document.getElementById('themeBtn');
  function setT(t){document.documentElement.dataset.theme=t;
    btn.textContent=t==='dark'?'☀️ 白天':'🌙 夜间';localStorage.setItem('crowd-theme',t);}
  btn.addEventListener('click',function(){setT(document.documentElement.dataset.theme==='dark'?'light':'dark');});
  setT(localStorage.getItem('crowd-theme')||'light');
})();
"""

T5_JS = r"""
(function(){
  var d = window.__T5__; if(!d){ return; }
  var el = document.getElementById('top5chart');
  var fb = document.getElementById('top5fallback');
  if(!window.echarts){ if(el){el.style.display='none';} if(fb){fb.style.display='block';} return; }
  if(fb){ fb.style.display='none'; }
  var turns = (d.turns||[]).map(function(t){
    return {coord:[d.labels[t.i], d.shares[t.i]],
            value:(t.kind==='peak'?'▲':'▼')+d.labels[t.i].slice(5),
            itemStyle:{color:(t.kind==='peak'?'#d4553f':'#2f9e6f')}};
  });
  var opt = {
    backgroundColor:'transparent', animation:false,
    grid:{left:58,right:62,top:46,bottom:70},
    tooltip:{trigger:'axis', confine:true, axisPointer:{type:'cross', label:{backgroundColor:'#3b7fb0'}},
      formatter:function(ps){ var o=(d.labels[ps[0].dataIndex]||'');
        ps.forEach(function(p){ o += '<br>' + p.marker + p.seriesName + '：' +
          (p.seriesName.indexOf('占比')>=0 ? (Number(p.data)).toFixed(1)+'%' : (Number(p.data)).toFixed(0)); });
        return o; }},
    legend:{data:['TOP5%成交占比','上证指数'], top:6, textStyle:{color:'#8b95a3'}},
    xAxis:{type:'category', data:d.labels, boundaryGap:false,
      axisLabel:{color:'#8b95a3', hideOverlap:true, formatter:function(v){return v.slice(5);}},
      axisLine:{lineStyle:{color:'#6b7785'}}},
    yAxis:[
      {type:'value', name:'占比%', position:'left', scale:true, axisLabel:{color:'#d4553f', formatter:'{value}%'},
        nameTextStyle:{color:'#d4553f'}, splitLine:{lineStyle:{color:'rgba(120,130,140,.18)'}}},
      {type:'value', name:'上证', position:'right', scale:true, axisLabel:{color:'#3b7fb0'},
        nameTextStyle:{color:'#3b7fb0'}, splitLine:{show:false}}
    ],
    dataZoom:[
      {type:'inside', xAxisIndex:0, start:40, end:100, zoomOnMouseWheel:true, moveOnMouseMove:true, moveOnMouseWheel:true, throttle:50},
      {type:'slider', xAxisIndex:0, start:40, end:100, height:18, bottom:12, borderColor:'#6b7785',
       fillerColor:'rgba(59,127,176,.15)', textStyle:{color:'#8b95a3'}, handleStyle:{color:'#3b7fb0'}}
    ],
    series:[
      {name:'TOP5%成交占比', type:'line', yAxisIndex:0, data:d.shares, showSymbol:false,
       lineStyle:{width:2,color:'#d4553f'}, itemStyle:{color:'#d4553f'},
       markPoint:{data:turns, symbol:'pin', symbolSize:28,
         label:{show:true, fontSize:8, color:'#fff', formatter:function(p){return String(p.value).slice(1);}}}},
      {name:'上证指数', type:'line', yAxisIndex:1, data:d.index, showSymbol:false,
       lineStyle:{width:1.5,color:'#3b7fb0'}, itemStyle:{color:'#3b7fb0'}}
    ]
  };
  var ch = echarts.init(el); ch.setOption(opt);
  window.addEventListener('resize', function(){ ch.resize(); });
})();
"""


def kpi(label, val, sub, color="var(--ink)"):
    return (f'<div class="kpi"><div class="k-label">{label}</div>'
            f'<div class="k-val" style="color:{color}">{val}</div>'
            f'<div class="k-sub">{sub}</div></div>')


def mini_bar(pct, color):
    w = 0 if pct is None else max(2, min(100, pct))
    return (f'<span class="bar-cell"><span class="mini"><i style="width:{w}%;background:{color}"></i></span>'
            f'<span>{pp(pct)}</span></span>')


def load_holdings_snapshot():
    try:
        if HOLD_SNAP.exists():
            return json.loads(HOLD_SNAP.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    return None


def load_top5():
    try:
        if TOP5_PATH.exists():
            d = json.loads(TOP5_PATH.read_text(encoding="utf-8"))
            return d.get("series") or {}
    except Exception:  # noqa: BLE001
        pass
    return {}


def build_holdings_section(ctx):
    """把持仓快照映射到今日板块拥挤度；仅最新交易日展示。"""
    hs = load_holdings_snapshot()
    if not (ctx.get("is_latest") and hs and hs.get("themes")):
        return ""
    srow = {r["name"]: r for r in ctx["sector_rows"]}
    agg = {}
    for t in hs["themes"]:
        sec = THEME_SECTOR.get(t["theme"])
        if not sec:
            continue
        d = agg.setdefault(sec, {"w": 0.0, "themes": [], "cw": 0.0, "wc": 0.0})
        w = t.get("weight") or 0
        d["w"] += w
        d["themes"].append(t["theme"])
        if t.get("chg_w") is not None:
            d["cw"] += w * t["chg_w"]
            d["wc"] += w
    if not agg:
        return ""
    rows = []
    for sec, d in sorted(agg.items(), key=lambda kv: -kv[1]["w"]):
        r = srow.get(sec, {})
        p3, share = r.get("p3"), r.get("share")
        lv, lc = tier_of(p3)
        chgw = (d["cw"] / d["wc"]) if d["wc"] else None
        chg_s = f"{chgw:.2f}%" if chgw is not None else "—"
        sh_s = f"{share:.1f}%" if share is not None else "—"
        rows.append(f"<tr><td><b>{sec}</b></td><td>{d['w']:.1f}%</td><td>{chg_s}</td>"
                    f"<td>{mini_bar(p3, lc)}</td><td>{sh_s}</td>"
                    f"<td class='note'>{'、'.join(d['themes'])}</td></tr>")
    table = ("<div class='tblwrap'><table><thead><tr><th>映射板块</th><th>持仓权重</th><th>持仓今日(加权)</th>"
             "<th>板块换手3年分位</th><th>板块成交占比</th><th>对应主题</th></tr></thead><tbody>"
             + "".join(rows) + "</tbody></table></div>")
    top_sec, top_d = sorted(agg.items(), key=lambda kv: -kv[1]["w"])[0]
    r = srow.get(top_sec, {})
    concl = (f"你的持仓约 <b>{top_d['w']:.0f}%</b> 集中在 <b>{top_sec}</b>"
             f"（该板块今日换手3年分位 {pp(r.get('p3'))}、成交占十行业 "
             f"{('%.1f%%' % r['share']) if r.get('share') is not None else '—'}）。")
    if (r.get("p3") or 0) >= 60:
        concl += "该方向当前偏拥挤，若成交回落相关持仓波动会放大，注意节奏。"
    else:
        concl += "该方向拥挤度尚处中性/偏低，组合与市场热点方向基本一致。"
    tchg = hs.get("today_chg_w")
    mv = (hs.get("total_mv_cny") or 0) / 1e4
    head_kpis = (kpi("组合总市值", f"{mv:.1f}万",
                     f"今日加权 {('%.2f%%' % tchg) if tchg is not None else '—'}", "var(--blue)")
                 + kpi("持仓只数", f"{hs.get('count', '—')}", "来自 holdings.json", "var(--purple)"))
    return (f'<section id="s-hold"><h2><span class="bar"></span>📌 持仓视角（你的组合 vs 今日拥挤）</h2>'
            f'<div class="mini-kpis">{head_kpis}</div>'
            f'<div class="card">{table}</div>'
            f'<div class="note" style="margin-top:8px">{concl} '
            f'持仓快照 {hs.get("generated_at", "")}（holdings.json + 腾讯行情）；仅最新交易日展示，历史页不含。</div></section>')


def build_page(ctx, gen_sorted, latest_iso):
    iso = ctx["iso"]
    tier, tcol = ctx["tier"], ctx["tier_color"]
    idx_pos = gen_sorted.index(iso) if iso in gen_sorted else -1
    prev_iso = gen_sorted[idx_pos - 1] if idx_pos > 0 else None
    next_iso = gen_sorted[idx_pos + 1] if 0 <= idx_pos < len(gen_sorted) - 1 else None

    def dlink(target, label):
        return f'<a href="拥挤度日报_{target}.html">{label}</a>' if target else f'<span class="dis">{label}</span>'

    nav = (f'{dlink(prev_iso, "← 上一日")}<a href="index.html">☰ 日期索引</a>'
           f'{dlink(next_iso, "下一日 →")}<span class="sep">|</span>'
           f'<a href="#s-vol">量能</a><a href="#s-top5">TOP5</a><a href="#s-style">风格</a><a href="#s-sector">板块</a>'
           f'<a href="#s-hold">持仓</a><a href="#s-senti">情绪</a><a href="#s-lev">杠杆</a><a href="#s-concl">结论</a>')
    live = '<span class="live">最新交易日</span>' if ctx["is_latest"] else ""

    kpis = "".join([
        kpi("全A换手率", f'{ctx["turn"]:.2f}%' if ctx["turn"] is not None else "—",
            f'3年分位 {pp(ctx["turn_pct3"])} · 1年 {pp(ctx["turn_pct1"])}', "var(--purple)"),
        kpi("全A成交额", n0(ctx["total_tv"]), f'3年分位 {pp(ctx["amt_pct3"])}', "var(--blue)"),
        kpi("量能倍数", n1(ctx["ratio"]), f'相对60日均 · 分位 {pp(ctx["ratio_pct3"])}', "var(--orange)"),
        kpi("小盘/大盘", n1(ctx["small_ratio"]) if ctx["small_ratio"] is not None else "—",
            f'中证1000/沪深300 · 分位 {pp(ctx["small_ratio_pct"])}', "var(--gold)"),
    ])

    idx_rows = []
    for it in ctx["indices"]:
        lv, lc = tier_of(it["p3"])
        chg = it["chg"]
        chg_s = f'<span class="{"up" if (chg or 0)>=0 else "down"}">{chg:+.2f}%</span>' if chg is not None else "—"
        idx_rows.append(
            f'<tr><td><b>{it["name"]}</b> <span class="tag">{it["tag"]}</span></td>'
            f'<td>{n0(it["tv"])}</td><td>{pp(it["turn"])}</td><td>{mini_bar(it["p3"], lc)}</td>'
            f'<td>{pp(it["p3_amt"])}</td><td>{chg_s}</td>'
            f'<td><span class="badge" style="background:{lc}">{lv}</span></td></tr>')
    idx_table = ("<div class='tblwrap'><table><thead><tr><th>指数</th><th>成交额(亿)</th><th>换手率</th>"
                 "<th>换手3年分位</th><th>成交额3年分位</th><th>今日</th><th>状态</th></tr></thead><tbody>"
                 + "".join(idx_rows) + "</tbody></table></div>")

    sec_rows = []
    for r in ctx["sector_rows"]:
        lv, lc = tier_of(r["p3"])
        chg = r["chg"]
        chg_s = f'<span class="{"up" if (chg or 0)>=0 else "down"}">{chg:+.2f}%</span>' if chg is not None else "—"
        sec_rows.append(
            f'<tr><td><b>{r["name"]}</b></td><td>{n0(r["tv"])}</td><td>{r["share"]:.1f}%</td>'
            f'<td>{pp(r["turn"])}</td><td>{mini_bar(r["p3"], lc)}</td><td>{chg_s}</td>'
            f'<td><span class="badge" style="background:{lc}">{lv}</span></td></tr>')
    sec_table = ("<div class='tblwrap'><table><thead><tr><th>行业</th><th>成交额(亿)</th><th>占板块%</th>"
                 "<th>换手率</th><th>换手3年分位</th><th>今日</th><th>状态</th></tr></thead><tbody>"
                 + "".join(sec_rows) + "</tbody></table></div>")

    conc_cards = "".join([
        kpi("前3行业成交占比", f'{ctx["top3"]:.1f}%' if ctx["top3"] is not None else "—",
            f'3年分位 {pp(ctx["top3_pct3"])}', "var(--orange)"),
        kpi("集中度 HHI", f'{ctx["hhi"]*10000:.0f}' if ctx["hhi"] is not None else "—",
            f'3年分位 {pp(ctx["hhi_pct3"])}', "var(--purple)"),
        kpi("板块成交合计", n0(ctx["sec_total"]), "中证800十行业", "var(--blue)"),
    ])

    s = ctx["senti"]
    if s:
        senti_kpis = "".join([
            kpi("涨停家数", f'{s["n_zt"]}', f'60日分位 {pp(s["zt_p"])}', "var(--red)"),
            kpi("最高连板", f'{s["max_lbc"]} 板', f'分位 {pp(s["lb_p"])}', "var(--orange)"),
            kpi("炸板率", f'{s["zb_rate"]:.1f}%', f'炸板 {s["n_zb"]} 家', "var(--muted)"),
            kpi("涨停成交占全A", f'{s["share"]:.1f}%', f'分位 {pp(s["sh_p"])}', "var(--gold)"),
        ])
        senti_body = (f'<div class="mini-kpis">{senti_kpis}</div>'
                      f'<div class="chartbox"><div class="t">涨停家数（柱）+ 最高连板（线），近60交易日</div>{ctx["charts"].get("senti", "")}</div>')
    else:
        senti_body = '<div class="note">情绪数据未回补（可用 --sent-days 60 重新生成）。</div>'

    m = ctx["margin"]
    if m:
        marg_kpis = "".join([
            kpi("两融余额", n0(m["rzrqye"]) + "亿", f'占全A总市值 {pp(m["float_pct"])}', "var(--purple)"),
            kpi("融资买入", n0(m["rzmre"]) + "亿", f'占成交额 {m["buy_share"]:.2f}%', "var(--blue)"),
            kpi("融资买入分位", pp(m["buy_p"]), f'窗口 {m["window"]} 日', "var(--orange)"),
            kpi("两融余额分位", pp(m["tot_p"]), f'窗口 {m["window"]} 日', "var(--gold)"),
        ])
        marg_body = (f'<div class="mini-kpis">{marg_kpis}</div>'
                     f'<div class="chartbox"><div class="t">融资买入额 / 全A成交额（%），近期</div>{ctx["charts"].get("margin", "")}</div>')
    elif ctx["is_latest"]:
        marg_body = ('<div class="note">当日两融余额通常于收盘后 T+1 发布；最新交易日暂无属正常，'
                     '可查看上一交易日报告或次日再运行（回补用 --margin-days 15）。</div>')
    else:
        marg_body = ('<div class="note">该交易日两融数据不在回补窗口内（默认15日），'
                     '可增大 --margin-days 重新生成。</div>')

    insights = "".join(f'<li>{x}</li>' for x in ctx["insights"])

    comps = ctx["comps"]
    comp_labels = {"turn": "换手率拥挤", "amt": "成交额拥挤", "ratio": "量能活跃度", "small": "小盘拥挤",
                   "growth": "成长科技拥挤", "conc": "板块集中度", "senti": "情绪热度", "lev": "杠杆拥挤"}
    comp_rows = []
    for k, lab in comp_labels.items():
        v = comps.get(k)
        lv, lc = tier_of(v)
        comp_rows.append(f'<tr><td>{lab}</td><td>{mini_bar(v, lc)}</td>'
                         f'<td><span class="badge" style="background:{lc}">{lv}</span></td></tr>')
    comp_table = ("<div class='tblwrap'><table><thead><tr><th>子项</th><th>拥挤分位</th><th>状态</th>"
                  "</tr></thead><tbody>" + "".join(comp_rows) + "</tbody></table></div>")

    summary = (f"综合交易拥挤度 <b>{n1(ctx['score'])}</b> / 100，处于 <b>{tier}</b> 区间。"
               f"全A换手率 3年分位 {pp(ctx['turn_pct3'])}，成交额 3年分位 {pp(ctx['amt_pct3'])}。")

    holdings_section = build_holdings_section(ctx)

    t5 = ctx.get("top5")
    if t5 and ctx["charts"].get("top5"):
        src = "全市场精确" if t5.get("src") == "sina-exact" else "样本近似"
        top5_section = (
            '<section id="s-top5"><h2><span class="bar"></span>TOP5% 成交拥挤度（近2年 · 前5%个股成交额占比 vs 上证）</h2>'
            '<div class="mini-kpis">'
            + kpi("今日TOP5%占比", f'{t5["share"]:.1f}%', f'{t5.get("top_n")} / {t5.get("n")} 只 · {src}', "var(--red)")
            + kpi("近2年分位", pp(t5.get("pct")), f'近 {t5.get("window")} 交易日', "var(--orange)")
            + kpi("近2年区间", f'{t5.get("min")}~{t5.get("max")}%', f'均值 {t5.get("avg")}%', "var(--purple)")
            + '</div>'
            + '<div class="chartbox"><div class="t">前5%个股成交额之和 / 全A成交额（左轴 %），叠加 上证指数（右轴）；可拖动横轴平移、滚轮缩放、底部滑块选区间；▲高拥挤峰 ▼低拥挤谷</div>'
            + '<div id="top5chart" style="width:100%;height:400px"></div>'
            + f'<div id="top5fallback" style="display:none">{ctx["charts"].get("top5", "")}</div>'
            + '</div>'
            + '<div class="note" style="margin-top:8px">口径：A股成交额前 5% 个股成交额之和 ÷ 当日全A成交额。今日=新浪全A精确；历史=“当前成交额前400”样本经腾讯日K回溯<strong>近似</strong>（近2年轮动大，水平可能偏低，看趋势/拐点更可靠）。关键峰谷由局部极值+显著性自动识别。</div></section>'
        )
    else:
        top5_section = ""

    body = f"""
<header><div class="wrap">
  <div class="htop">
    <div class="brand"><h1>A股交易拥挤度日报</h1><span class="d">{iso}</span>{live}</div>
    <button id="themeBtn">🌙 夜间</button>
  </div>
  <div class="nav">{nav}</div>
</div></header>
<main class="wrap">
  <section class="card hero">
    <div>{svg_gauge(ctx['score'], tcol)}</div>
    <div>
      <div class="tier" style="color:{tcol}">{tier}</div>
      <div class="sum">{summary}</div>
      <div class="kpis">{kpis}</div>
    </div>
  </section>

  <section id="s-vol">
    <h2><span class="bar"></span>量能与成交拥挤</h2>
    <div class="grid2">
      <div class="chartbox"><div class="t">全A成交额（亿元）与60日均线</div>{ctx['charts'].get('amt','')}</div>
      <div class="chartbox"><div class="t">全A换手率（%）</div>{ctx['charts'].get('turnl','')}</div>
    </div>
    <div class="chartbox" style="margin-top:16px"><div class="t">全A换手率 3年滚动分位（%）</div>{ctx['charts'].get('pctp','')}</div>
    <div style="margin-top:14px" class="card">{idx_table}</div>
  </section>

  {top5_section}

  <section id="s-style">
    <h2><span class="bar"></span>风格与子项拥挤度</h2>
    <div class="grid2">
      <div class="card" style="padding:8px 12px">{comp_table}</div>
      <div class="card" style="padding:14px"><div class="note">小盘/大盘成交额比反映风格拥挤：比值分位越高，资金越向小盘集中（历史上常伴随题材股过热）。成长科技拥挤取科创50与创业板指换手率分位的均值。</div></div>
    </div>
  </section>

  <section id="s-sector">
    <h2><span class="bar"></span>板块拥挤与集中度</h2>
    <div class="mini-kpis">{conc_cards}</div>
    <div class="card">{sec_table}</div>
    <div class="note" style="margin-top:8px">板块采用中证800十行业指数；占比=该行业成交额/十行业合计；分位=该行业换手率相对自身近3年历史的分位。</div>
  </section>

  {holdings_section}

  <section id="s-senti">
    <h2><span class="bar"></span>情绪拥挤（涨停/连板/炸板）</h2>
    {senti_body}
  </section>

  <section id="s-lev">
    <h2><span class="bar"></span>杠杆拥挤（两融）</h2>
    {marg_body}
  </section>

  <section id="s-concl">
    <h2><span class="bar"></span>结论与提示</h2>
    <ul class="ins">{insights}</ul>
  </section>

  <section id="s-method">
    <h2><span class="bar"></span>口径与方法</h2>
    <div class="card note" style="padding:14px 16px">
      • 数据源：腾讯财经 newfqkline（日K含换手率%与成交额，约800个交易日）；东方财富 ulist 实时市值（可选）；东方财富涨停/炸板池；东方财富数据中心两融（按日聚合）。<br>
      • 交易拥挤度＝换手率相对自身近3年历史的分位（越高越拥挤）；综合分＝换手22%＋成交额12%＋活跃度8%＋小盘15%＋成长科技14%＋板块集中11%＋情绪10%＋杠杆8%（缺失项自动重分配）。<br>
      • 分档：≥82 过热 / 68–82 拥挤 / 55–68 偏热 / 42–55 中性 / 28–42 偏冷 / &lt;28 冷清。<br>
      • 局限：换手率/成交额分位受新股扩容与市值增长影响（已用3年窗口缓解）；两融/情绪为短窗口（默认60日）分位；两融占市值仅在实时快照可用时计算。仅供研究参考，不构成投资建议。
    </div>
  </section>
</main>
<footer>Buddy Stock · A股交易拥挤度日报 · 生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')} · 仅供研究参考</footer>
<script>{JS}</script>
"""
    if ctx.get("top5_series") and ctx["charts"].get("top5"):
        echarts_block = ('<script src="assets/echarts.min.js"></script>'
                         f'<script>window.__T5__={json.dumps(ctx["top5_series"], ensure_ascii=False)};</script>'
                         f'<script>{T5_JS}</script>')
    else:
        echarts_block = ""
    head = (f'<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>A股交易拥挤度日报 {iso}</title><style>{CSS}</style></head><body>')
    return head + body + echarts_block + "</body></html>"


def build_index(cache, dates, latest_iso):
    daily = cache.get("daily", {})
    isos = sorted([d for d in daily.keys() if d in dates], reverse=True)
    rows = []
    for d in isos:
        x = daily[d]
        lv, lc = tier_of(x.get("score"))
        rows.append(
            f'<tr><td><a href="拥挤度日报_{d}.html"><b>{d}</b></a></td>'
            f'<td><span class="badge" style="background:{lc}">{n1(x.get("score"))}</span></td>'
            f'<td>{lv}</td><td>{n0(x.get("total_tv"))}</td><td>{pp(x.get("turn_pct3"))}</td>'
            f'<td>{x.get("top_sector") or "—"}</td><td>{x.get("n_zt") if x.get("n_zt") is not None else "—"}</td></tr>')
    table = ("<div class='tblwrap'><table><thead><tr><th>交易日</th><th>综合拥挤度</th><th>分档</th>"
             "<th>全A成交额(亿)</th><th>换手3年分位</th><th>最拥挤板块</th><th>涨停数</th></tr></thead><tbody>"
             + "".join(rows) + "</tbody></table></div>")
    asc = sorted(isos)
    trend = ""
    if len(asc) >= 2:
        vals = [daily[d].get("score") for d in asc]
        trend = (f'<div class="chartbox"><div class="t">综合拥挤度走势（每日运行累积）</div>'
                 f'{svg_line([d[5:] for d in asc], [vals], ["综合拥挤度"], ["#d4553f"], pct=True)}</div>')
    body = f"""
<header><div class="wrap"><div class="htop">
  <div class="brand"><h1>A股交易拥挤度 · 日期索引</h1><span class="d">最新 {latest_iso}</span></div>
  <button id="themeBtn">🌙 夜间</button></div>
  <div class="nav"><a href="拥挤度日报_{latest_iso}.html">最新日报 →</a>
   <span class="sep">|</span><span class="note">共 {len(isos)} 个交易日；每日运行脚本自动追加</span></div>
</div></header>
<main class="wrap">
  <section>{trend}</section>
  <section class="card">{table}</section>
  <section><div class="note">说明：本表仅列出脚本实际生成过的交易日。每日运行 <code>py crowding_daily.py</code> 会追加当日并重算。综合拥挤度越高越“拥挤/过热”。</div></section>
</main>
<footer>Buddy Stock · 生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')}</footer>
<script>{JS}</script>
"""
    head = ('<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>A股交易拥挤度 · 索引</title><style>' + CSS + '</style></head><body>')
    return head + body + "</body></html>"


# ----------------------------- main -----------------------------
def compact(ctx):
    top = ctx["sector_rows"][0]["name"] if ctx["sector_rows"] else None
    s = ctx["senti"]
    return {"iso": ctx["iso"], "score": ctx["score"], "tier": ctx["tier"],
            "total_tv": ctx["total_tv"], "turn": ctx["turn"], "turn_pct3": ctx["turn_pct3"],
            "amt_pct3": ctx["amt_pct3"], "top_sector": top,
            "n_zt": (s or {}).get("n_zt"), "senti": ctx["comps"].get("senti"),
            "lev": ctx["comps"].get("lev")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default=None)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--range", type=int, default=RANGE_DEFAULT)
    ap.add_argument("--sent-days", type=int, default=SENT_BACKFILL)
    ap.add_argument("--margin-days", type=int, default=MARGIN_BACKFILL)
    ap.add_argument("--fast", action="store_true")
    args = ap.parse_args()

    if args.fast:
        args.sent_days = min(args.sent_days, 25)
        args.margin_days = min(args.margin_days, 6)
        args.range = min(args.range, 15)
    TOTAL_SENT_DAYS[0] = args.sent_days
    TOTAL_MARGIN_DAYS[0] = args.margin_days

    BASE.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    cache = load_cache()

    ensure_history(cache)
    save_cache(cache)
    dates = sorted(ymd_to_iso(y) for y in cache["cs"].get("000985", {}).keys())
    if not dates:
        raise RuntimeError("指数历史为空，无法生成")
    latest_iso = dates[-1]

    # TOP5% 成交拥挤度：缓存缺失/滞后时自动补今日精确值（新浪全A，约20秒；历史靠 top5_crowding.py 回溯）
    try:
        import subprocess
        need = True
        if TOP5_PATH.exists():
            td = json.loads(TOP5_PATH.read_text(encoding="utf-8")).get("series", {})
            need = latest_iso not in td
        if need:
            subprocess.run([sys.executable, str(Path(__file__).with_name("top5_crowding.py")), "--today-only"],
                           timeout=180, check=False)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] top5 refresh {e}", file=sys.stderr)

    only_index = (args.date == "index")
    target = None if only_index else args.date
    if target:
        if len(target) == 8 and target.isdigit():
            target = ymd_to_iso(target)
        if target not in dates:
            cand = [d for d in dates if d <= target]
            target = cand[-1] if cand else latest_iso
    else:
        target = latest_iso

    ensure_snapshot(cache, latest_iso, force=args.refresh)
    if not only_index:
        if args.sent_days > 0:
            ensure_zt(cache, dates, args.sent_days)
        if args.margin_days > 0:
            ensure_margin(cache, dates, args.margin_days)
    save_cache(cache)

    M = build_model(cache)

    gen = dates[-args.range:] if args.range > 0 else [target]
    if target not in gen:
        gen = sorted(set(gen + [target]))
    pages = {}
    for iso in gen:
        ctx = compute_day(cache, M, iso, dates, latest_iso)
        cache["daily"][iso] = compact(ctx)
        (BASE / f"拥挤度日报_{iso}.html").write_text(build_page(ctx, gen, latest_iso), encoding="utf-8")
        pages[iso] = str(BASE / f"拥挤度日报_{iso}.html")

    (BASE / "index.html").write_text(build_index(cache, dates, latest_iso), encoding="utf-8")
    save_cache(cache)

    ctx_t = compute_day(cache, M, target, dates, latest_iso)
    summary = {"date": target, "score": ctx_t["score"], "tier": ctx_t["tier"],
               "turn": ctx_t["turn"], "turn_pct3": ctx_t["turn_pct3"],
               "total_tv": round(ctx_t["total_tv"], 1) if ctx_t["total_tv"] else None,
               "amt_pct3": ctx_t["amt_pct3"],
               "top_sector": ctx_t["sector_rows"][0]["name"] if ctx_t["sector_rows"] else None,
               "n_zt": (ctx_t["senti"] or {}).get("n_zt"),
               "margin": (ctx_t["margin"] or {}).get("rzrqye"),
               "report": pages.get(target), "index": str(BASE / "index.html"),
               "pages": len(pages)}
    LATEST_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
