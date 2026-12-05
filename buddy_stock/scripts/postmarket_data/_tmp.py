#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A股盘后简报生成器（静态 HTML，可离线打开）
用法：
  py postmarket_report.py                 # 生成最近交易日
  py postmarket_report.py 2026-11-02      # 生成指定交易日
  py postmarket_report.py 2026-10-30 2026-11-02   # 批量（按顺序生成，便于复盘）
输出：
  C:\\Users\\dongyongkang\\OneDrive\\2. 学习\\ai_agent\\stock_platform\\报告\\A股盘后简报\\YYYY-MM-DD.html
  .../index.html, reports.json, predictions/YYYY-MM-DD.json
"""
import sys, os, json, math, re, time
from datetime import datetime, timedelta
from pathlib import Path
import requests

OUT = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股盘后简报")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

INDEXES = [
    ("1.000001", "上证指数", "sh000001"),
    ("0.399001", "深证成指", "sz399001"),
    ("0.399006", "创业板指", "sz399006"),
    ("1.000688", "科创50", "sh000688"),
    ("0.899050", "北证50", "bj899050"),
    ("1.000300", "沪深300", "sh000300"),
]
INDEX_SERIES = {}

CORE = [
    ("002192", "融捷股份"), ("603399", "永杉锂业"), ("002497", "雅化集团"), ("603026", "石大胜华"),
    ("002493", "荣盛石化"), ("600346", "恒力石化"), ("601233", "桐昆股份"), ("000703", "恒逸石化"),
    ("002648", "卫星化学"), ("600426", "华鲁恒升"), ("600188", "兖矿能源"), ("688331", "荣昌生物"),
    ("002294", "信立泰"), ("600150", "中国船舶"), ("000887", "中鼎股份"), ("601799", "星宇股份"),
    ("600660", "福耀玻璃"), ("002402", "和而泰"), ("300760", "迈瑞医疗"), ("002415", "海康威视"),
    ("300124", "汇川技术"), ("000977", "浪潮信息"), ("000938", "紫光股份"), ("300850", "新强联"),
    ("300596", "利安隆"), ("603979", "金诚信"),
]

def sess():
    s = requests.Session()
    s.headers.update(UA)
    return s

S = sess()

def get_json(url, params=None, timeout=25):
    last = None
    for i in range(3):
        try:
            r = S.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    raise last

def num(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d

def prefix(code):
    if code.startswith(("60", "68", "90", "000001", "000300", "000688")):
        return "sh"
    if code.startswith(("8", "4")):
        return "bj"
    return "sz"

def tencent_kline(code, days=120):
    p = prefix(code)
    u = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={p}{code},day,,,{days},qfq"
    d = get_json(u)
    data = d.get("data", {}).get(f"{p}{code}", {})
    arr = data.get("qfqday") or data.get("day") or []
    out = []
    for r in arr:
        try:
            out.append({"date": r[0], "open": float(r[1]), "close": float(r[2]),
                        "high": float(r[3]), "low": float(r[4]), "vol": float(r[5])})
        except Exception:
            pass
    return out

def em_secid(code):
    if code.startswith(("60", "68", "90")):
        return "1." + code
    return "0." + code

def em_kline(secid, days=140):
    u = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
    p = {"secid": secid, "klt": "101", "fqt": "1", "lmt": str(days),
         "end": "20500101", "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57"}
    d = get_json(u, p)
    k = (d.get("data") or {}).get("klines") or []
    out = []
    for row in k:
        a = row.split(",")
        if len(a) < 7:
            continue
        try:
            out.append({"date": a[0], "open": float(a[1]), "close": float(a[2]),
                        "high": float(a[3]), "low": float(a[4]), "vol": float(a[5]),
                        "amount": float(a[6])})
        except Exception:
            pass
    return out

def em_boards():
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    rows = []
    for pn in range(1, 6):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f3", "fs": "m:90+t:2",
             "fields": "f2,f3,f12,f14,f20,f62,f104,f105,f128,f136"}
        d = get_json(u, p)
        diff = (d.get("data") or {}).get("diff") or []
        if not diff:
            break
        rows.extend(diff)
    # 去重
    seen, out = set(), []
    for x in rows:
        c = x.get("f12")
        if c and c not in seen:
            seen.add(c); out.append(x)
    out.sort(key=lambda x: (x.get("f20") or 0), reverse=True)
    return out

def em_market_all():
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    rows = []
    total = None
    for pn in range(1, 80):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f3", "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
             "fields": "f2,f3,f6,f8,f9,f12,f14,f15,f16,f18,f20,f62,f100"}
        d = get_json(u, p)
        data = d.get("data") or {}
        total = data.get("total")
        diff = data.get("diff") or []
        if not diff:
            break
        rows.extend(diff)
        if total and len(rows) >= total:
            break
    return rows

def em_pool(ep, date):
    u = f"https://push2ex.eastmoney.com/{ep}"
    p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
         "Pageindex": "0", "pagesize": "300",
         "sort": ("fund:asc" if "DTPool" in ep else "fbt:asc"),
         "date": date.replace("-", ""), "_": "1"}
    try:
        d = get_json(u, p, timeout=20)
        return (d.get("data") or {}).get("pool") or []
    except Exception:
        return []

def em_margin():
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL", "pageNumber": "1",
         "pageSize": "2", "sortColumns": "DIM_DATE", "sortTypes": "-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if not rows:
        return None
    r = rows[0]
    return {"date": str(r.get("DIM_DATE"))[:10], "rzye": num(r.get("RZYE")),
            "rzjme": num(r.get("RZJME")), "zdf": num(r.get("ZDF")),
            "rqye": num(r.get("RQYE"))}

def em_lhb(date):
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPT_BILLBOARD_DAILYDETAILS", "columns": "ALL",
         "filter": f"(TRADE_DATE='{date}')", "pageNumber": "1", "pageSize": "300",
         "sortColumns": "TOTAL_NET", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if not rows:
        return None
    net = sum(num(x.get("TOTAL_NET")) for x in rows)
    top = [{"name": x.get("SECURITY_NAME_ABBR"), "code": x.get("SECURITY_CODE"),
            "net": num(x.get("TOTAL_NET")), "pct": num(x.get("CHANGE_RATE"))} for x in rows[:6]]
    return {"count": len(rows), "total_net": net, "top": top}

def limit_pct(code, name):
    if "ST" in (name or ""):
        return 0.048
    if code.startswith(("30", "688")):
        return 0.198
    if code.startswith(("8", "4")):
        return 0.298
    return 0.098

def pct_change(series, i):
    if i <= 0 or i >= len(series):
        return 0.0
    prev = series[i - 1]["close"]
    return (series[i]["close"] / prev - 1) * 100 if prev else 0.0

def find_row(series, date):
    for i, r in enumerate(series):
        if r["date"] == date:
            return i
    return None

def spark(series, n=20):
    return [round(x["close"], 3) for x in series[-n:]]

def count_limit_boards(code, date, limit):
    """从 date 往前数连续涨停天数（仅用于最新日，失败返回 1）"""
    try:
        s = tencent_kline(code, 25)
        idx = find_row(s, date)
        if idx is None:
            return 1
        n = 0
        for i in range(idx, 0, -1):
            r = s[i]; prev = s[i - 1]["close"]
            if prev and (r["close"] / prev - 1) >= limit - 0.005:
                n += 1
            else:
                break
        return max(n, 1)
    except Exception:
        return 1

def build_followthrough(date, market_rows, index_hist):
    """昨日涨停股今日表现（仅最新日，需全市场快照）"""
    s = index_hist.get("1.000001", [])
    idx = find_row(s, date)
    if not market_rows or idx is None or idx == 0:
        return None
    prev_date = s[idx - 1]["date"]
    prev = em_pool("getTopicZTPool", prev_date)
    if not prev:
        return None
    tmap = {x.get("f12"): num(x.get("f3")) for x in market_rows}
    rows = []
    for p in prev:
        c = p.get("c"); n = p.get("n") or ""
        ret = tmap.get(c)
        if ret is None:
            continue
        lp = limit_pct(c, n)
        rows.append({"code": c, "name": n, "boards": p.get("lbc") or 1,
                     "ret": round(ret, 2), "promoted": ret >= lp * 100 - 0.3,
                     "industry": p.get("hybk")})
    if not rows:
        return None
    avg = sum(x["ret"] for x in rows) / len(rows)
    promoted = sum(1 for x in rows if x["promoted"])
    positive = sum(1 for x in rows if x["ret"] > 0)
    groups = []
    for key, label in [(1, "首板"), (2, "2板"), (3, "3板+")]:
        g = [x for x in rows if (x["boards"] == key if key < 3 else x["boards"] >= 3)]
        if g:
            groups.append({"label": label, "n": len(g),
                           "avg": round(sum(x["ret"] for x in g) / len(g), 2),
                           "promo": round(sum(1 for x in g if x["promoted"]) / len(g) * 100, 1)})
    rows.sort(key=lambda x: x["ret"], reverse=True)
    return {"prev_date": prev_date, "count": len(rows), "promoted": promoted,
            "promotion_rate": round(promoted / len(rows) * 100, 1),
            "avg_ret": round(avg, 2), "positive_rate": round(positive / len(rows) * 100, 1),
            "groups": groups, "top": rows[:6], "bottom": rows[-4:]}

def build_date(date, boards, board_hist, index_hist, core_hist, latest_date, market_rows, is_latest):
    # 指数
    indices = []
    amount_series = []
    for secid, name, tcode in INDEXES:
        s = index_hist.get(secid, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        row = s[idx]
        ret = pct_change(s, idx)
        prev = s[idx - 1]["close"] if idx > 0 else row["close"]
        amp = (row["high"] - row["low"]) / prev * 100 if prev else 0
        indices.append({
            "name": name, "code": secid, "close": round(row["close"], 2),
            "open": round(row["open"], 2), "high": round(row["high"], 2), "low": round(row["low"], 2),
            "ret": round(ret, 2), "amp": round(amp, 2),
            "amount": row.get("amount") or 0,
            "hist": [round(x["close"], 2) for x in s[max(0, idx - 59):idx + 1]],
            "hist_dates": [x["date"] for x in s[max(0, idx - 59):idx + 1]],
            "amount_hist": [round(x.get("amount") or 0, 0) for x in s[max(0, idx - 19):idx + 1]],
            "ma20": round(sum(x["close"] for x in s[max(0, idx - 19):idx + 1]) / len(s[max(0, idx - 19):idx + 1]), 2),
        })
        if secid in ("1.000001", "0.399001", "0.899050"):
            amount_series.append(row.get("amount") or 0)
    total_amount = sum(amount_series) if amount_series else 0
    # 20日均额：先按日汇总各指数成交额，再求20日均值
    daily_amt = {}
    for secid, name, tcode in INDEXES:
        if secid not in ("1.000001", "0.399001", "0.899050"):
            continue
        s = index_hist.get(secid, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        for x in s[max(0, idx - 19):idx + 1]:
            daily_amt[x["date"]] = daily_amt.get(x["date"], 0) + (x.get("amount") or 0)
    amt20 = sorted(daily_amt.values())[-20:]
    amount_x20 = (total_amount / (sum(amt20) / len(amt20))) if amt20 else None

    # 板块（80个主要行业）
    sectors = []
    for b in boards:
        code = b.get("f12"); name = re.sub(r"[ⅡⅢⅣIV]+$", "", b.get("f14") or "")
        s = board_hist.get(code, [])
        idx = find_row(s, date) if s else None
        if idx is None:
            continue
        ret = pct_change(s, idx)
        i5 = max(0, idx - 5)
        ret5 = (s[idx]["close"] / s[i5]["close"] - 1) * 100 if s[i5]["close"] else 0
        sectors.append({
            "name": name, "code": code, "ret": round(ret, 2), "ret5": round(ret5, 2),
            "flow": (num(b.get("f62")) if is_latest else None),
            "zt": (num(b.get("f104")) if is_latest else None),
            "leader": b.get("f128") if is_latest else None,
            "leader_pct": (num(b.get("f136")) if is_latest else None),
            "mcap": num(b.get("f20")),
        })
    sectors.sort(key=lambda x: x["ret"], reverse=True)
    dedup, seen = [], set()
    for x in sectors:
        key = re.sub(r"[ⅡⅢⅣIV]+$", "", x["name"] or "")
        if key in seen:
            continue
        seen.add(key); dedup.append(x)
    sectors = dedup

    # 核心池
    stocks = []
    for code, name in CORE:
        s = core_hist.get(code, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        ret = pct_change(s, idx)
        row = s[idx]
        stocks.append({
            "code": code, "name": name, "close": round(row["close"], 2),
            "ret": round(ret, 2),
            "spark": spark(s, 20),
            "role": "持仓/观察",
        })
    stocks.sort(key=lambda x: x["ret"], reverse=True)

    # 涨停/跌停/炸板池（东财，支持历史日期）
    zt_pool = em_pool("getTopicZTPool", date)
    dt_pool = em_pool("getTopicDTPool", date)
    zb_pool = em_pool("getTopicZBPool", date)
    zt_n, dt_n, zb_n = len(zt_pool), len(dt_pool), len(zb_pool)
    if not is_latest and dt_n == 0:
        dt_n = None  # 历史跌停池接口不稳定，避免误报0

    limit_list = []
    for p in sorted(zt_pool, key=lambda x: num(x.get("amount")), reverse=True)[:15]:
        limit_list.append({"name": p.get("n"), "code": p.get("c"),
                           "pct": round(num(p.get("zdp")), 2),
                           "amount": num(p.get("amount")),
                           "boards": p.get("lbc") or 1,
                           "industry": p.get("hybk")})
    max_board = max([(p.get("lbc") or 1) for p in zt_pool], default=0)

    # 广度与情绪
    if is_latest and market_rows:
        up = sum(1 for x in market_rows if num(x.get("f3")) > 0)
        down = sum(1 for x in market_rows if num(x.get("f3")) < 0)
        flat = len(market_rows) - up - down
        breadth = {
            "up": up, "down": down, "flat": flat,
            "ratio": round(up / max(down, 1), 2),
            "zt": zt_n, "dt": dt_n, "zb": zb_n,
            "zb_rate": round(zb_n / max(zt_n + zb_n, 1) * 100, 1),
            "seal_rate": round(zt_n / max(zt_n + zb_n, 1) * 100, 1),
            "max_board": max_board,
            "limit_list": limit_list,
            "scope": "全市场",
        }
        main_flow = sum(num(x.get("f62")) for x in market_rows)
        # 全市场成交额（元）
        # 全市场成交额仅作校验，不替换指数口径总额（避免口径混用）
        # 涨跌幅榜
        valid = [x for x in market_rows if "ST" not in (x.get("f14") or "") and num(x.get("f3")) < 30]
        valid.sort(key=lambda x: num(x.get("f3")), reverse=True)
        movers = [{"name": x.get("f14"), "code": x.get("f12"), "ret": round(num(x.get("f3")), 2),
                   "amount": num(x.get("f6")), "price": num(x.get("f2"))} for x in valid[:12]]
        losers = [{"name": x.get("f14"), "code": x.get("f12"), "ret": round(num(x.get("f3")), 2),
                   "amount": num(x.get("f6")), "price": num(x.get("f2"))} for x in valid[-12:]]
        capital = {"main_flow": main_flow, "north_note": "北向资金自2024-08-19起不再披露日度净买卖，本报告不提供净流入。",
                   "main_note": "主力净流入为东财个股超大单口径加总，属软件推算，非真实资金流。"}
    else:
        up = sum(1 for x in stocks if x["ret"] > 0)
        down = sum(1 for x in stocks if x["ret"] < 0)
        flat = len(stocks) - up - down
        breadth = {"up": up, "down": down, "flat": flat, "ratio": round(up / max(down, 1), 2),
                   "zt": zt_n, "dt": dt_n, "zb": zb_n,
                   "zb_rate": round(zb_n / max(zt_n + zb_n, 1) * 100, 1),
                   "seal_rate": round(zt_n / max(zt_n + zb_n, 1) * 100, 1),
                   "max_board": max_board, "limit_list": limit_list,
                   "scope": "核心池涨跌（历史日无全市场广度）；涨停/跌停/炸板为全市场"}
        movers = [{"name": x["name"], "code": x["code"], "ret": x["ret"], "amount": 0, "price": x["close"]} for x in stocks[:6]]
        losers = [{"name": x["name"], "code": x["code"], "ret": x["ret"], "amount": 0, "price": x["close"]} for x in stocks[-6:]]
        main_flow = None
        capital = {"main_flow": None, "north_note": "北向资金自2024-08-19起不再披露日度净买卖。",
                   "main_note": "历史日未采集全市场主力净流入。"}

    # 成交额变化（同一指数口径的上一交易日）
    prev_dates = [d for d in sorted(daily_amt.keys()) if d < date]
    prev_total = daily_amt[prev_dates[-1]] if prev_dates else 0
    amount_delta = (total_amount - prev_total) if prev_total else None

    summary = ""
    if indices and sectors:
        summary = f"{indices[0]['name']} {indices[0]['ret']:+.2f}%，成交{total_amount/1e8:.0f}亿，涨跌比{breadth['up']}/{breadth['down']}；领涨{sectors[0]['name']}，领跌{sectors[-1]['name']}。"
    return {
        "date": date,
        "summary": summary,
        "indices": indices,
        "total_amount": total_amount,
        "amount_delta": amount_delta,
        "amount_x20": round(amount_x20, 2) if amount_x20 else None,
        "breadth": breadth,
        "sectors": {"top": sectors[:10], "bottom": sectors[-10:], "all": sectors},
        "stocks": stocks,
        "movers": movers,
        "losers": losers,
        "capital": capital,
        "followthrough": build_followthrough(date, market_rows, index_hist) if is_latest else None,
        "lhb": em_lhb(date),
        "margin": em_margin() if is_latest else None,
        "is_latest": is_latest,
    }

def predict(data):
    ind = data["indices"][0] if data["indices"] else None
    if not ind:
        return None
    s = None
    # 用上证历史推 MA/动量
    for secid, name, tcode in INDEXES:
        if name == "上证指数":
            s = INDEX_SERIES.get(secid, [])
            break
    idx = find_row(s, data["date"]) if s else None
    if idx is None:
        return None
    closes = [x["close"] for x in s[max(0, idx - 20):idx + 1]]
    ma20 = sum(closes) / len(closes)
    mom5 = (closes[-1] / closes[-6] - 1) if len(closes) >= 6 else 0
    br = data["breadth"].get("ratio") or 1
    score = 0.5 * ((closes[-1] / ma20 - 1) / 0.02) + 0.3 * (mom5 / 0.03) + 0.2 * ((br - 1) / 1.0)
    score = max(-1.5, min(1.5, score))
    direction = "up" if score > 0.25 else ("down" if score < -0.25 else "flat")
    highs = [x["high"] for x in s[max(0, idx - 13):idx + 1]]
    lows = [x["low"] for x in s[max(0, idx - 13):idx + 1]]
    atr = sum(h - l for h, l in zip(highs, lows)) / max(len(highs), 1)
    c = closes[-1]
    lo = round(c - 0.9 * atr, 0); hi = round(c + 0.9 * atr, 0)
    support = round(min(ma20, min(lows[-5:])), 0)
    resistance = round(max(ma20, max(highs[-5:])), 0)
    conf = round(0.5 + min(0.18, abs(score) * 0.12), 2)
    sectors = data["sectors"]["all"]
    bull = [x["name"] for x in sectors[:4]]
    bear = [x["name"] for x in sectors[-4:]]
    watch = [x["code"] for x in data["stocks"][:3]]
    avoid = [x["code"] for x in data["stocks"][-2:]]
    summary = f"指数{'偏多' if direction=='up' else ('偏空' if direction=='down' else '震荡')}，关注 {support:.0f} 支撑与 {resistance:.0f} 压力；板块看多 {('、'.join(bull[:2]))}，回避 {('、'.join(bear[:2]))}。"
    return {
        "version": 2,
        "date": data["date"], "index": {"dir": direction, "range": [lo, hi],
        "support": support, "resistance": resistance, "conf": conf},
        "sectors": {"bull": bull, "bear": bear},
        "stocks": {"watch": watch, "avoid": avoid},
        "scenarios": [
            {"name": "乐观", "prob": 0.25, "trigger": f"放量突破 {resistance:.0f}", "range": [round(resistance, 0), round(resistance + atr, 0)]},
            {"name": "基准", "prob": 0.50, "trigger": "区间震荡", "range": [lo, hi]},
            {"name": "悲观", "prob": 0.25, "trigger": f"跌破 {support:.0f}", "range": [round(support - atr, 0), round(support, 0)]},
        ],
        "invalidation": f"收盘跌破 {support:.0f} 或突破 {resistance:.0f} 则本判断失效",
        "confidence": conf, "summary": summary,
    }

def score_prediction(prev, data):
    if not prev:
        return None
    ind = data["indices"][0] if data["indices"] else None
    if not ind:
        return None
    ret = ind["ret"]
    actual_dir = "up" if ret > 0.3 else ("down" if ret < -0.3 else "flat")
    items = []
    # 方向
    hit = 1.0 if prev["index"]["dir"] == actual_dir else 0.0
    items.append({"type": "指数方向", "target": prev["index"]["dir"], "actual": f"{ret:+.2f}%",
                  "score": hit, "hit": bool(hit), "note": f"实际{actual_dir}"})
    # 区间
    lo, hi = prev["index"]["range"]; mid = (lo + hi) / 2; half = max((hi - lo) / 2, 1)
    rng = max(0.0, 1 - abs(ind["close"] - mid) / half)
    in_range = (lo <= ind["close"] <= hi)
    items.append({"type": "区间", "target": f"{lo:.0f}–{hi:.0f}", "actual": f"{ind['close']:.0f}",
                  "score": round(rng, 2), "hit": in_range, "note": "收盘在区间内" if in_range else "收盘在区间外"})
    # 支撑/压力
    support = prev["index"].get("support")
    resistance = prev["index"].get("resistance")
    if support:
        sh = 1.0 if ind.get("low", ind["close"]) >= support * 0.995 else 0.0
        items.append({"type": "支撑", "target": f"{support:.0f}", "actual": f"低{ind.get('low', 0):.0f}",
                      "score": sh, "hit": bool(sh), "note": "未跌破" if sh else "跌破"})
    if resistance:
        rh = 1.0 if ind.get("high", ind["close"]) <= resistance * 1.005 else 0.0
        items.append({"type": "压力", "target": f"{resistance:.0f}", "actual": f"高{ind.get('high', 0):.0f}",
                      "score": rh, "hit": bool(rh), "note": "未突破" if rh else "突破"})
    # 板块（名称归一化 + 相对指数的超额，±0.1pct 容差）
    def _norm(n): return re.sub(r"[ⅡⅢⅣIV]+$", "", n or "")
    sec_map = {x["name"]: x["ret"] for x in data["sectors"]["all"]}
    sec_norm = {}
    for x in data["sectors"]["all"]:
        sec_norm.setdefault(_norm(x["name"]), x["ret"])
    def _name(x): return x if isinstance(x, str) else (x.get("name") if isinstance(x, dict) else None)
    def _code(x): return x if isinstance(x, str) else (x.get("code") if isinstance(x, dict) else None)
    for v in prev.get("sectors", {}).get("bull", []):
        v = _name(v)
        sr = sec_map.get(v, sec_norm.get(_norm(v)))
        if sr is not None:
            h = 1.0 if sr > ret + 0.1 else 0.0
            items.append({"type": "看多板块", "target": v, "actual": f"{sr:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑赢指数" if h else "跑输指数"})
    for v in prev.get("sectors", {}).get("bear", []):
        v = _name(v)
        sr = sec_map.get(v, sec_norm.get(_norm(v)))
        if sr is not None:
            h = 1.0 if sr < ret - 0.1 else 0.0
            items.append({"type": "看空板块", "target": v, "actual": f"{sr:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑输指数" if h else "跑赢指数"})
    # 个股
    st_map = {x["code"]: x["ret"] for x in data["stocks"]}
    for c in prev.get("stocks", {}).get("watch", []):
        c = _code(c)
        if c in st_map:
            h = 1.0 if st_map[c] > ret else 0.0
            items.append({"type": "关注个股", "target": c, "actual": f"{st_map[c]:+.2f}%",
                          "score": h, "hit": bool(h), "note": "超额" if h else "跑输"})
    for c in prev.get("stocks", {}).get("avoid", []):
        c = _code(c)
        if c in st_map:
            h = 1.0 if st_map[c] < ret else 0.0
            items.append({"type": "回避个股", "target": c, "actual": f"{st_map[c]:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑输" if h else "跑赢"})
    scores = [x["score"] for x in items]
    hit_rate = sum(1 for x in items if x["hit"]) / len(items) if items else 0
    weights = [2.0 if x["type"] == "指数方向" else 1.0 for x in items]
    weighted = sum(x["score"] * w * prev["confidence"] for x, w in zip(items, weights)) / sum(w * prev["confidence"] for w in weights) if items else 0
    brier = (prev["confidence"] - items[0]["score"]) ** 2 if items else None
    lessons = []
    if items and not items[0]["hit"]:
        lessons.append("方向判断错误：动量/广度信号失效，次日降低追涨权重，增加政策与量能确认。")
    miss_sectors = [x for x in items if x["type"].endswith("板块") and not x["hit"]]
    if miss_sectors:
        lessons.append("板块轮动快于预期：单一动量外推不可靠，次日板块判断改为‘强势延续+低位补涨’双情景。")
    miss_stocks = [x for x in items if x["type"].endswith("个股") and not x["hit"]]
    if miss_stocks:
        lessons.append("个股α不稳定：核心池个股受事件驱动，次日关注个股需附加成交量/公告确认。")
    return {"prev_date": prev["date"], "items": items, "hit_rate": round(hit_rate * 100, 1),
            "weighted": round(weighted * 100, 1), "brier": round(brier, 3) if brier is not None else None,
            "coverage": len(items), "lessons": lessons}

def fmt_amount(v):
    if v is None: return "—"
    return f"{v/1e8:,.0f}亿"

def render(data, dates, retro, prediction):
    payload = dict(data)
    payload["retro"] = retro
    payload["prediction"] = prediction
    payload["meta"] = {
        "amount_note": "成交额为沪深京指数成交额加总（含基金/ETF，元）；与新闻口径的个股加总略有差异。",
        "north_note": "北向资金自2024-08-19起不再披露日度净买卖；本报告不提供‘北向净流入’。",
        "flow_note": "主力净流入为东财超大单口径加总（推算），非真实资金流。",
        "breadth_note": "历史日无全市场涨跌家数，广度用核心池替代并标注。",
        "source": "腾讯财经/东方财富；技术指标自算；不构成投资建议。",
    }
    j = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ds = json.dumps(dates, ensure_ascii=False)
    html = TEMPLATE.replace("__DATA__", j).replace("__DATES__", ds).replace("__DATE__", data["date"])
    out = OUT / f"{data['date']}.html"
    out.write_text(html, encoding="utf-8")
    return out

TEMPLATE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>A股盘后简报 · __DATE__</title>
<style>
:root{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card2:#22221d;--bd:#2a2a25;--bd2:#3a3a32;
--t:#e6e1d6;--t2:#a8a294;--tm:#777166;--red:#e0604f;--green:#5aa06a;--gold:#d4a853;--blue:#6c9ec7;--purple:#9b8ec4}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1200px 600px at 70% -10%,#1b1b15 0,var(--bg) 60%);color:var(--t);
font:14px/1.6 system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;-webkit-text-size-adjust:100%}
a{color:inherit;text-decoration:none}button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.layout{display:flex;min-height:100dvh}
aside{width:228px;flex:0 0 228px;position:sticky;top:0;height:100dvh;background:linear-gradient(180deg,#141410,#0f0f0d);
border-right:1px solid var(--bd);padding:18px 14px;display:flex;flex-direction:column;gap:14px;overflow:auto}
.brand{display:flex;flex-direction:column;gap:2px;padding:6px 8px 12px;border-bottom:1px solid var(--bd)}
.brand b{font-size:17px;letter-spacing:.5px}.brand span{font-size:10px;color:var(--tm);letter-spacing:1.6px}
.lbl{font-size:11px;color:var(--tm);letter-spacing:1px;margin:4px 4px}
.dnav{display:flex;gap:6px;margin-top:6px}.dnav button{flex:1;background:var(--card);border:1px solid var(--bd2);border-radius:7px;padding:6px;color:var(--t2);font-size:12px}
.dnav button:hover{color:var(--t);border-color:#4a3f22}
select{width:100%;background:var(--card);border:1px solid var(--bd2);color:var(--t);padding:9px 10px;border-radius:8px;outline:none}
.archive{display:flex;flex-direction:column;gap:6px}
.archive a{padding:8px 10px;border-radius:8px;color:var(--t2);display:flex;justify-content:space-between;border:1px solid transparent}
.archive a:hover{background:var(--card);color:var(--t)}
.archive a.on{background:linear-gradient(90deg,#2a2618,#1c1c18);color:var(--gold);border-color:#4a3f22}
.archive small{color:var(--tm);font-size:11px}
nav.side{margin-top:auto;display:flex;flex-direction:column;gap:2px;border-top:1px solid var(--bd);padding-top:12px}
nav.side a{padding:7px 10px;color:var(--t2);border-radius:6px;font-size:13px}
nav.side a:hover{background:var(--card);color:var(--t)}
.sidefoot{font-size:10px;color:var(--tm);line-height:1.5;padding:8px 4px}
main{flex:1;min-width:0;padding:22px 26px 50px;max-width:1280px;margin:0 auto;width:100%}
header.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:16px}
h1{margin:0;font-size:25px;letter-spacing:.3px}h1 small{font-size:13px;color:var(--t2);font-weight:400;margin-left:8px}
.sub{color:var(--t2);font-size:12.5px;margin-top:4px}
.badge{display:inline-flex;align-items:center;gap:6px;background:#241f14;border:1px solid #4a3f22;color:var(--gold);
padding:5px 10px;border-radius:999px;font-size:12px;white-space:nowrap}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:14px}
.kpi{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--bd);border-radius:12px;padding:12px 12px 8px;position:relative;overflow:hidden}
.kpi .n{font-size:12px;color:var(--t2)}.kpi .v{font-size:21px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}
.kpi .d{font-size:12px;font-variant-numeric:tabular-nums;margin-top:1px}
.kpi svg{position:absolute;right:8px;bottom:6px;opacity:.55}
.up{color:var(--red)}.down{color:var(--green)}.flat{color:var(--tm)}
.summary{background:linear-gradient(120deg,#242018,#1a1a15 55%,#191d18);border:1px solid #3d3524;border-radius:12px;padding:14px 16px;margin-bottom:14px}
.summary h3{margin:0 0 5px;font-size:13px;color:var(--gold);letter-spacing:1px}
.summary p{margin:0;color:var(--t);line-height:1.75}
.tabs{display:flex;gap:6px;flex-wrap:nowrap;overflow-x:auto;border-bottom:1px solid var(--bd);margin:6px 0 18px;position:sticky;top:0;background:rgba(15,15,13,.92);backdrop-filter:blur(8px);z-index:5;padding-top:6px}
.tabs button{padding:9px 14px;color:var(--t2);border-bottom:2px solid transparent;font-size:13.5px}
.tabs button:hover{color:var(--t)}.tabs button.on{color:var(--gold);border-color:var(--gold)}
.panel{display:none}.panel.on{display:block;animation:fade .18s ease}
@keyframes fade{from{opacity:.35;transform:translateY(3px)}to{opacity:1;transform:none}}
.grid2{display:grid;grid-template-columns:1.35fr .65fr;gap:14px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:14px 15px}
.card h3{margin:0 0 10px;font-size:14px;display:flex;justify-content:space-between;align-items:center}
.card h3 span{font-size:11px;color:var(--tm);font-weight:400}
.chartbox{position:relative}
.chartbox svg{width:100%;height:auto;display:block}
.idxbtn{font-size:11px;color:var(--t2);padding:4px 8px;border:1px solid var(--bd2);border-radius:6px;margin-right:4px}
.idxbtn.on{color:var(--gold);border-color:#4a3f22;background:#241f14}
.bread{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:8px}
.bread div{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:9px 10px}
.bread b{display:block;font-size:18px;font-variant-numeric:tabular-nums}.bread small{color:var(--tm);font-size:11px}
.bar{height:6px;border-radius:4px;background:#2a2a24;overflow:hidden;margin-top:6px}.bar i{display:block;height:100%;border-radius:4px}
.secrow{display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px dashed #26261f}
.secrow:last-child{border:0}.secrow .nm{width:110px;flex:0 0 110px;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.secrow .track{flex:1;height:8px;background:#26261f;border-radius:5px;overflow:hidden}
.secrow .track i{display:block;height:100%;border-radius:5px}
.secrow .pct{width:62px;text-align:right;font-variant-numeric:tabular-nums;font-size:13px}
.tblwrap{overflow-x:auto;border:1px solid var(--bd);border-radius:12px}
table{width:100%;border-collapse:collapse;min-width:760px}
th,td{padding:10px 11px;text-align:right;border-bottom:1px solid #26261f;white-space:nowrap;font-variant-numeric:tabular-nums}
th{background:#191915;color:var(--t2);font-weight:500;font-size:12px;position:sticky;top:44px;z-index:2;cursor:pointer;user-select:none}
td:first-child{position:sticky;left:0;background:var(--card);z-index:1}
th:first-child,td:first-child{text-align:left}th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr{cursor:pointer}tbody tr:hover{background:#24241d}
.tag{font-size:11px;padding:2px 7px;border-radius:999px;border:1px solid var(--bd2);color:var(--t2)}
.tm{display:grid;grid-template-columns:repeat(6,1fr);gap:6px}
.tm>div{border-radius:8px;padding:8px 9px;min-height:58px;display:flex;flex-direction:column;justify-content:space-between;border:1px solid #ffffff12;cursor:default}
.tm b{font-size:12px;font-weight:600;line-height:1.3}.tm span{font-size:11px;font-variant-numeric:tabular-nums}
.search{background:var(--card);border:1px solid var(--bd2);color:var(--t);padding:8px 10px;border-radius:8px;width:220px;outline:none}
.news{display:flex;flex-direction:column;gap:10px}
.news .item{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:12px 14px}
.news .item b{display:block;margin-bottom:4px;line-height:1.5}
.news .meta{font-size:11px;color:var(--tm);display:flex;gap:10px;flex-wrap:wrap}
.news .effect{margin-top:6px;color:var(--t2);font-size:12.5px}
.pill{display:inline-block;padding:3px 9px;border-radius:999px;font-size:11px;border:1px solid var(--bd2);color:var(--t2)}
.scen{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.scen div{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:11px}
.scen b{display:block;font-size:12px;color:var(--gold);margin-bottom:4px}
.levels{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.levels div{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:11px}
.levels small{color:var(--tm);font-size:11px}.levels b{display:block;font-size:19px;margin-top:2px;font-variant-numeric:tabular-nums}
.retrostats{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:12px}
.retrostats div{background:linear-gradient(180deg,#22221c,#191915);border:1px solid var(--bd);border-radius:10px;padding:11px 12px}
.retrostats b{display:block;font-size:22px;font-variant-numeric:tabular-nums}.retrostats small{color:var(--tm);font-size:11px}
.ok{color:var(--gold)}.bad{color:#b07a72}.mid{color:var(--gold)}
.lesson{background:#1f1b12;border:1px solid #453a20;color:#d9c9a5;border-radius:10px;padding:10px 12px;margin-top:8px;font-size:13px}
footer{margin-top:26px;color:var(--tm);font-size:11px;line-height:1.8;border-top:1px solid var(--bd);padding-top:12px}
dialog{background:var(--card);color:var(--t);border:1px solid var(--bd2);border-radius:14px;padding:0;width:min(560px,92vw);box-shadow:0 20px 60px #000a}
dialog::backdrop{background:#000a;backdrop-filter:blur(3px)}
.dhead{display:flex;justify-content:space-between;align-items:center;padding:14px 16px;border-bottom:1px solid var(--bd)}
.dhead b{font-size:17px}.dbody{padding:14px 16px}
.dgrid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:10px}
.dgrid div{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:9px}
.dgrid small{color:var(--tm);font-size:11px}.dgrid b{display:block;font-size:17px;margin-top:2px}
.close{font-size:22px;color:var(--t2);padding:0 6px}
@media(max-width:1100px){.kpis{grid-template-columns:repeat(3,1fr)}.grid2{grid-template-columns:1fr}.grid3{grid-template-columns:1fr 1fr}}
@media(max-width:820px){aside{position:fixed;left:0;top:0;transform:translateX(-100%);transition:.2s;z-index:20;box-shadow:0 0 40px #000}
aside.open{transform:none}.layout{display:block}main{padding:16px 14px 40px}.kpis{grid-template-columns:repeat(2,1fr)}
.grid3,.scen,.retrostats{grid-template-columns:1fr 1fr}.levels{grid-template-columns:1fr 1fr}h1{font-size:21px}
.menu{display:inline-flex}th,td{padding:9px 8px}}
.menu{display:none;background:var(--card);border:1px solid var(--bd2);border-radius:8px;padding:7px 10px}
@media(max-width:820px){.menu{display:inline-flex}}
</style>
</head>
<body>
<div class="layout">
<aside id="side">
  <div class="brand"><b>盘后简报</b><span>A-SHARE CLOSE BRIEF</span></div>
  <div><div class="lbl">选择交易日</div><select id="dateSelect"></select>
    <div class="dnav"><button id="prevDate">← 前一日</button><button id="nextDate">后一日 →</button></div></div>
  <div><div class="lbl">历史归档</div><div class="archive" id="archive"></div></div>
  <nav class="side">
    <a href="#overview" data-nav="overview">市场总览</a>
    <a href="#sectors" data-nav="sectors">板块与题材</a>
    <a href="#stocks" data-nav="stocks">个股与核心池</a>
    <a href="#capital" data-nav="capital">资金与情绪</a>
    <a href="#news" data-nav="news">消息面</a>
    <a href="#outlook" data-nav="outlook">明日展望</a>
    <a href="#retro" data-nav="retro">复盘校验</a>
  </nav>
  <div class="sidefoot">数据：腾讯财经 / 东方财富<br>生成：buddy_stock · 仅供研究</div>
</aside>
<main>
  <header class="top">
    <div>
      <button class="menu" id="menuBtn">☰</button>
      <h1 id="pageTitle">A股盘后简报 <small id="dateLabel"></small></h1>
      <div class="sub" id="subLine"></div>
    </div>
    <div style="display:flex;gap:8px;align-items:center"><button class="pill" onclick="window.print()">打印 / PDF</button><span class="badge">● 盘后 · 收盘</span></div>
  </header>
  <section class="kpis" id="kpis"></section>
  <section class="summary"><h3>今日结论</h3><p id="summaryText"></p></section>
  <nav class="tabs" id="tabs">
    <button data-tab="overview" class="on">总览</button>
    <button data-tab="sectors">板块</button>
    <button data-tab="stocks">个股</button>
    <button data-tab="capital">资金</button>
    <button data-tab="news">消息</button>
    <button data-tab="outlook">明日展望</button>
    <button data-tab="retro">复盘校验</button>
  </nav>

  <section class="panel on" data-panel="overview" id="overview">
    <div class="grid2">
      <div class="card">
        <h3>指数走势 <span id="chartName">上证指数 · 近60日</span></h3>
        <div id="idxBtns" style="margin-bottom:6px"></div>
        <div class="chartbox" id="chart"></div>
        <div class="bread" id="bread"></div>
      </div>
      <div class="card">
        <h3>量能与情绪 <span id="breadScope"></span></h3>
        <div id="sentiment"></div>
        <div style="margin-top:10px;color:var(--t2);font-size:12.5px" id="amountNote"></div>
      </div>
    </div>
    <div class="grid3" style="margin-top:14px">
      <div class="card"><h3>领涨行业</h3><div id="miniTop"></div></div>
      <div class="card"><h3>领跌行业</h3><div id="miniBottom"></div></div>
      <div class="card"><h3>涨停梯队 <span>最高板</span></h3><div id="limitLadder"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>全市场涨跌幅榜 <span>成交额前 12 / 后 12</span></h3><div id="miniMovers"></div></div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>昨日涨停今日表现 <span id="followMeta"></span></h3>
        <div class="bread" id="followStats" style="grid-template-columns:repeat(4,1fr)"></div>
        <div id="followTop" style="margin-top:8px"></div>
      </div>
      <div class="card"><h3>晋级率分组 <span>昨日连板高度</span></h3><div id="followGroups"></div></div>
    </div>
  </section>

  <section class="panel" data-panel="sectors" id="sectors">
    <div class="grid2">
      <div class="card"><h3>领涨板块 <span>点击名称筛选个股</span></h3><div id="secTop"></div></div>
      <div class="card"><h3>领跌板块</h3><div id="secBottom"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>板块热力图 <span>面积≈板块市值，颜色=涨跌幅</span></h3><div class="tm" id="treemap"></div></div>
    <div class="card" style="margin-top:14px"><h3>轮动象限 <span>X=5日涨跌，Y=当日涨跌</span></h3><div class="chartbox" id="quadrant"></div></div>
    <div class="card" style="margin-top:14px"><h3>板块全景 <span>按当日涨跌幅排序</span></h3>
      <div class="tblwrap"><table id="secTable"><thead><tr><th>板块</th><th>涨跌幅</th><th>5日</th><th>主力净流入</th><th>板块内涨停(含重叠)</th><th>龙头</th></tr></thead><tbody></tbody></table></div>
    </div>
  </section>

  <section class="panel" data-panel="stocks" id="stocks">
    <div class="card">
      <h3>核心观察池 <span>持仓 + 近期分析标的</span></h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
        <input class="search" id="stockSearch" placeholder="搜索名称 / 代码 / 行业">
        <button class="pill" data-filter="all">全部</button>
        <button class="pill" data-filter="up">上涨</button>
        <button class="pill" data-filter="down">下跌</button>
      </div>
      <div class="tblwrap"><table id="stockTable"><thead><tr>
        <th data-sort="name">名称</th><th data-sort="code">代码</th><th data-sort="close">现价</th>
        <th data-sort="ret">涨跌幅</th><th data-sort="spark">20日趋势</th><th>角色</th>
      </tr></thead><tbody></tbody></table></div>
      <div style="color:var(--tm);font-size:11.5px;margin-top:8px">点击行查看明细。历史日的个股范围仅为核心池。</div>
    </div>
  </section>

  <section class="panel" data-panel="capital" id="capital">
    <div class="grid3" id="capCards"></div>
    <div class="card" style="margin-top:14px"><h3>板块资金流 <span>东财超大单口径（推算）</span></h3><div id="capBars"></div></div>
    <div class="card" style="margin-top:14px"><h3>龙虎榜 <span>净买入前 6</span></h3><div id="lhb"></div></div>
    <div class="card" style="margin-top:14px"><h3>口径说明</h3><div id="capNotes" style="color:var(--t2);font-size:12.5px;line-height:1.9"></div></div>
  </section>

  <section class="panel" data-panel="news" id="news">
    <div class="card"><h3>消息面与驱动 <span>按影响排序</span></h3><div class="news" id="newsList"></div></div>
  </section>

  <section class="panel" data-panel="outlook" id="outlook">
    <div class="card"><h3>明日展望 <span id="predConf"></span></h3><div id="outlookBody"></div></div>
  </section>

  <section class="panel" data-panel="retro" id="retro">
    <div id="retroBody"></div>
  </section>

  <footer id="footer"></footer>
</main>
</div>

<dialog id="drill">
  <div class="dhead"><b id="dTitle">—</b><button class="close" id="dClose">×</button></div>
  <div class="dbody"><div id="dBody"></div></div>
</dialog>

<script>
const REPORT = __DATA__;
const DATES = __DATES__;
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const fmtPct = v => v == null ? '—' : (v > 0 ? '+' : '') + Number(v).toFixed(2) + '%';
const cls = v => v > 0 ? 'up' : (v < 0 ? 'down' : 'flat');
const fmtAmt = v => v == null ? '—' : (v >= 1e8 ? (v/1e8).toFixed(0) + '亿' : (v/1e4).toFixed(0) + '万');
const fmtNum = v => v == null ? '—' : Number(v).toLocaleString('zh-CN');

function sparkSVG(vals, w=68, h=26, color='#d4a853'){
  if(!vals || vals.length < 2) return '';
  const min=Math.min(...vals), max=Math.max(...vals), r=(max-min)||1;
  const pts=vals.map((v,i)=>`${(i/(vals.length-1)*w).toFixed(1)},${(h-(v-min)/r*(h-4)-2).toFixed(1)}`).join(' ');
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}
function renderKpis(){
  const box=$('#kpis'); box.innerHTML='';
  REPORT.indices.slice(0,6).forEach((x,i)=>{
    const c=cls(x.ret);
    box.innerHTML += `<div class="kpi"><div class="n">${x.name}</div><div class="v ${c}">${x.close.toFixed(2)}</div>
      <div class="d ${c}">${fmtPct(x.ret)} <span style="color:var(--tm)">振幅${x.amp.toFixed(1)}%</span></div>
      <div style="font-size:10.5px;color:var(--tm);margin-top:1px">MA20 ${x.ma20} ${x.close>=x.ma20?'↑':'↓'}</div>
      ${sparkSVG(x.hist.slice(-20),64,24,c==='up'?'#e0604f':(c==='down'?'#5aa06a':'#777166'))}</div>`;
  });
}
function renderChart(idx){
  const x=REPORT.indices[idx]; if(!x) return;
  $('#chartName').textContent = x.name + ' · 近60日';
  $$('#idxBtns .idxbtn').forEach((b,i)=>b.classList.toggle('on',i===idx));
  const vals=x.hist, dates=x.hist_dates||[], vols=x.amount_hist||[];
  const w=760,h=320,pad=30,volH=42,base=h-pad-volH;
  const min=Math.min(...vals), max=Math.max(...vals), r=(max-min)||1;
  const X=i=>pad+i/(vals.length-1)*(w-pad*2);
  const Y=v=>base-(v-min)/r*(base-pad);
  const pts=vals.map((v,i)=>[X(i),Y(v)]);
  const line=pts.map(p=>p.join(',')).join(' ');
  const area=`${pad},${base} ${line} ${w-pad},${base}`;
  const grid=[0,.25,.5,.75,1].map(t=>{const y=pad+t*(base-pad);const val=max-r*t;
    return `<line x1="${pad}" y1="${y}" x2="${w-pad}" y2="${y}" stroke="#2a2a25" stroke-width="1"/>
    <text x="4" y="${y+4}" fill="#777166" font-size="10">${val.toFixed(0)}</text>`}).join('');
  // MA20
  const ma=[]; for(let i=19;i<vals.length;i++){let s=0;for(let j=i-19;j<=i;j++)s+=vals[j];ma.push([X(i),Y(s/20)])}
  const maLine=ma.map(p=>p.join(',')).join(' ');
  // 20日成交额柱
  const vmax=Math.max(...vols,1);
  const bw=(w-pad*2)/Math.max(vols.length,1);
  const bars=vols.map((v,i)=>{const bh=(v/vmax)*volH;const xx=pad+i*bw;
    const up=i===0||vals[vals.length-vols.length+i]>=vals[vals.length-vols.length+i-1];
    return `<rect x="${xx+0.6}" y="${h-pad-bh}" width="${Math.max(bw-1.2,1)}" height="${bh}" fill="${up?'#e0604f55':'#5aa06a55'}"/>`}).join('');
  const last=pts[pts.length-1];
  const color=x.ret>=0?'#e0604f':'#5aa06a';
  const lab=[0,Math.floor(dates.length/2),dates.length-1].filter((v,i,a)=>v>=0&&a.indexOf(v)===i)
    .map(i=>`<text x="${X(i)-18}" y="${h-8}" fill="#777166" font-size="10">${(dates[i]||'').slice(5)}</text>`).join('');
  const pr=REPORT.prediction, lv=[];
  if(pr&&pr.index){
    lv.push(`<line x1="${pad}" y1="${Y(pr.index.support)}" x2="${w-pad}" y2="${Y(pr.index.support)}" stroke="#5aa06a" stroke-dasharray="4 4" stroke-width="1"/>`);
    lv.push(`<line x1="${pad}" y1="${Y(pr.index.resistance)}" x2="${w-pad}" y2="${Y(pr.index.resistance)}" stroke="#e0604f" stroke-dasharray="4 4" stroke-width="1"/>`);
  }
  $('#chart').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${x.name}近60日走势">
    <defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".28"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
    ${grid}${bars}<polygon points="${area}" fill="url(#ag)"/><polyline points="${line}" fill="none" stroke="${color}" stroke-width="2"/>
    <polyline points="${maLine}" fill="none" stroke="#d4a853" stroke-width="1.2" stroke-dasharray="5 4" opacity=".9"/>
    ${lv.join('')}
    <circle cx="${last[0]}" cy="${last[1]}" r="3.5" fill="${color}"/>
    <text x="${last[0]-10}" y="${last[1]-10}" fill="${color}" font-size="11">${vals[vals.length-1].toFixed(2)}</text>
    ${lab}<text x="${w-140}" y="${pad+12}" fill="#d4a853" font-size="10">MA20 / 支撑·压力（虚线）</text>
  </svg>`;
}
function renderBread(){
  const b=REPORT.breadth; const total=(b.up+b.down+b.flat)||1;
  $('#bread').innerHTML=`
    <div><small>上涨</small><b class="up">${fmtNum(b.up)}</b></div>
    <div><small>下跌</small><b class="down">${fmtNum(b.down)}</b></div>
    <div><small>平盘/停牌</small><b>${fmtNum(b.flat)}</b></div>
    <div><small>涨跌比</small><b>${b.ratio ?? '—'}</b></div>`;
  $('#breadScope').textContent=b.scope;
  const zt=b.zt==null?'—':b.zt, dt=b.dt==null?'—':b.dt, zb=b.zb==null?'—':b.zb;
  $('#sentiment').innerHTML=`
    <div class="bread" style="grid-template-columns:repeat(2,1fr)">
      <div><small>涨停</small><b class="up">${zt}</b></div>
      <div><small>跌停</small><b class="down">${dt}</b></div>
      <div><small>炸板</small><b class="mid">${zb}</b></div>
      <div><small>最高连板</small><b>${b.max_board==null?'—':b.max_board+'板'}</b></div>
    </div>
    <div style="margin-top:10px;color:var(--t2);font-size:12.5px">
      封板率 ${b.seal_rate==null?'—':b.seal_rate+'%'} · 炸板率 ${b.zb_rate==null?'—':b.zb_rate+'%'}
      ${REPORT.capital.main_flow==null?'':` · 主力 <b class="${cls(REPORT.capital.main_flow)}">${fmtAmt(REPORT.capital.main_flow)}</b>`}
    </div>`;
  $('#amountNote').innerHTML=`总成交额 <b style="color:var(--t)">${fmtAmt(REPORT.total_amount)}</b>
    ${REPORT.amount_delta!=null?`，较前日 <span class="${cls(REPORT.amount_delta)}">${REPORT.amount_delta>0?'+':''}${(REPORT.amount_delta/1e8).toFixed(0)}亿</span>`:''}
    ${REPORT.amount_x20?` · 20日均量倍数 <b>${REPORT.amount_x20.toFixed(2)}x</b>`:''}`;
}
function secRows(list, positive=true){
  if(!list.length) return '<div style="color:var(--tm)">—</div>';
  const max=Math.max(...list.map(x=>Math.abs(x.ret)),1);
  return list.map(x=>`<div class="secrow"><div class="nm" data-sec="${x.name}" title="${x.name}">${x.name}</div>
    <div class="track"><i style="width:${Math.abs(x.ret)/max*100}%;background:${x.ret>=0?'var(--red)':'var(--green)'}"></i></div>
    <div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
}
function renderSectors(){
  $('#miniTop').innerHTML=secRows(REPORT.sectors.top.slice(0,5));
  $('#miniBottom').innerHTML=secRows(REPORT.sectors.bottom.slice(-5));
  $('#secTop').innerHTML=secRows(REPORT.sectors.top);
  $('#secBottom').innerHTML=secRows(REPORT.sectors.bottom.slice().reverse());
  const tb=$('#secTable tbody'); tb.innerHTML='';
  REPORT.sectors.all.forEach(x=>{
    tb.innerHTML+=`<tr><td>${x.name}</td><td class="${cls(x.ret)}">${fmtPct(x.ret)}</td>
      <td class="${cls(x.ret5)}">${fmtPct(x.ret5)}</td><td>${x.flow==null?'—':fmtAmt(x.flow)}</td><td>${x.zt==null?'—':x.zt}</td>
      <td>${x.leader?x.leader+(x.leader_pct!=null?` (${fmtPct(x.leader_pct)})`:''):'—'}</td></tr>`;
  });
  const tm=REPORT.sectors.all.filter(x=>x.mcap>0).sort((a,b)=>b.mcap-a.mcap).slice(0,30);
  const mx=tm.length?tm[0].mcap:1;
  $('#treemap').innerHTML=tm.map(x=>{
    const span=x.mcap>mx*0.5?3:(x.mcap>mx*0.2?2:1);
    const a=Math.min(.62,.16+Math.abs(x.ret)/12*.55);
    const bg=x.ret>=0?`rgba(224,96,79,${a})`:`rgba(90,160,106,${a})`;
    return `<div style="grid-column:span ${span};background:${bg}" title="${x.name} ${fmtPct(x.ret)}"><b>${x.name}</b><span>${fmtPct(x.ret)}</span></div>`;
  }).join('');
  renderQuadrant();
  $$('[data-sec]').forEach(el=>el.onclick=()=>{
    switchTab('stocks'); $('#stockSearch').value=el.dataset.sec; renderStocks();
  });
}
function renderMiniMovers(){
  const rows=[...REPORT.movers.slice(0,4),...REPORT.losers.slice(-4)];
  $('#miniMovers').innerHTML=rows.map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
  const lim=REPORT.breadth.limit_list||[];
  $('#limitLadder').innerHTML=lim.length?lim.slice(0,8).map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div style="flex:1"><span class="pill" style="color:var(--gold);border-color:#4a3f22">${x.boards}板</span></div>
    <div class="pct ${cls(x.pct)}">${fmtPct(x.pct)}</div></div>`).join(''):'<div style="color:var(--tm)">—</div>';
}
function renderQuadrant(){
  const pts=REPORT.sectors.all.filter(x=>x.ret5!=null);
  if(!pts.length){$('#quadrant').innerHTML='<div style="color:var(--tm)">—</div>';return}
  const w=620,h=320,pad=40;
  const xm=Math.max(...pts.map(p=>Math.abs(p.ret5)),1), ym=Math.max(...pts.map(p=>Math.abs(p.ret)),1);
  const X=v=>pad+(v+xm)/(2*xm)*(w-2*pad), Y=v=>h-pad-(v+ym)/(2*ym)*(h-2*pad);
  const dots=pts.map(p=>`<circle cx="${X(p.ret5)}" cy="${Y(p.ret)}" r="${Math.max(2.5,Math.min(7,Math.sqrt(Math.max(p.mcap,1))/2e6))}" fill="${p.ret>=0?'#e0604f':'#5aa06a'}" opacity=".75"><title>${p.name} 当日${fmtPct(p.ret)} 5日${fmtPct(p.ret5)}</title></circle>`).join('');
  $('#quadrant').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="板块轮动象限">
    <line x1="${X(0)}" y1="${pad}" x2="${X(0)}" y2="${h-pad}" stroke="#3a3a32"/>
    <line x1="${pad}" y1="${Y(0)}" x2="${w-pad}" y2="${Y(0)}" stroke="#3a3a32"/>
    <text x="${w-pad-52}" y="${pad+14}" fill="#d4a853" font-size="11">加速</text>
    <text x="${pad+8}" y="${pad+14}" fill="#777166" font-size="11">回调</text>
    <text x="${pad+8}" y="${h-pad-8}" fill="#777166" font-size="11">反转</text>
    <text x="${w-pad-52}" y="${h-pad-8}" fill="#d4a853" font-size="11">持续弱</text>
    ${dots}</svg>`;
}
let stockSort={key:'ret',asc:false}, stockFilter='all', stockQuery='';
function renderStocks(){
  const tb=$('#stockTable tbody'); if(!tb) return; tb.innerHTML='';
  let arr=[...REPORT.stocks];
  if(stockFilter==='up') arr=arr.filter(x=>x.ret>0);
  if(stockFilter==='down') arr=arr.filter(x=>x.ret<0);
  if(stockQuery.trim()){const q=stockQuery.trim().toLowerCase();arr=arr.filter(x=>x.name.toLowerCase().includes(q)||x.code.includes(q))}
  arr.sort((a,b)=>{const k=stockSort.key;let va=a[k],vb=b[k];
    if(typeof va==='string'){va=va.localeCompare(vb)}else{va=va-vb}
    return stockSort.asc?va:-va});
  arr.forEach(x=>{
    const tr=document.createElement('tr');
    tr.innerHTML=`<td>${x.name}</td><td>${x.code}</td><td>${x.close.toFixed(2)}</td>
      <td class="${cls(x.ret)}">${fmtPct(x.ret)}</td><td>${sparkSVG(x.spark,70,22,x.ret>=0?'#e0604f':'#5aa06a')}</td><td><span class="tag">${x.role}</span></td>`;
    tr.onclick=()=>openDrill(x); tb.appendChild(tr);
  });
  if(!arr.length) tb.innerHTML='<tr><td colspan="6" style="color:var(--tm)">无匹配</td></tr>';
}
function openDrill(x){
  $('#dTitle').textContent=x.name+' · '+x.code;
  $('#dBody').innerHTML=`<div class="dgrid">
    <div><small>现价</small><b>${x.close.toFixed(2)}</b></div>
    <div><small>涨跌幅</small><b class="${cls(x.ret)}">${fmtPct(x.ret)}</b></div>
    <div><small>20日趋势</small><b>${sparkSVG(x.spark,90,26,x.ret>=0?'#e0604f':'#5aa06a')}</b></div>
  </div>
  <div style="color:var(--t2);font-size:12.5px;line-height:1.8">角色：${x.role}<br>
  提示：个股弹窗为收盘快照；历史日仅核心池；交易决策需结合基本面与公告。</div>`;
  $('#drill').showModal();
}
function renderCapital(){
  const b=REPORT.breadth, c=REPORT.capital;
  $('#capCards').innerHTML=`
    <div class="card"><h3>主力净流入</h3><b style="font-size:24px" class="${c.main_flow==null?'flat':cls(c.main_flow)}">${c.main_flow==null?'—':fmtAmt(c.main_flow)}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">超大单口径推算</div></div>
    <div class="card"><h3>总成交额</h3><b style="font-size:24px">${fmtAmt(REPORT.total_amount)}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">沪深京指数口径（含ETF）</div></div>
    <div class="card"><h3>涨跌停 / 炸板</h3><b style="font-size:24px"><span class="up">${b.zt??'—'}</span> / <span class="down">${b.dt??'—'}</span> / <span class="mid">${b.zb??'—'}</span></b><div style="color:var(--tm);font-size:11px;margin-top:4px">涨停 / 跌停 / 炸板</div></div>
    <div class="card"><h3>两融余额 <span>T+1</span></h3><b style="font-size:22px">${REPORT.margin?fmtAmt(REPORT.margin.rzye):'—'}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">${REPORT.margin?('融资余额 · 环比'+(REPORT.margin.zdf>=0?'+':'')+REPORT.margin.zdf.toFixed(2)+'%'):'未接入'}</div></div>`;
  const flows=REPORT.sectors.all.filter(x=>x.flow!=null).sort((a,b)=>b.flow-a.flow);
  const top=flows.slice(0,6), bot=flows.slice(-6);
  const max=Math.max(...flows.map(x=>Math.abs(x.flow)),1);
  $('#capBars').innerHTML=[...top,...bot].map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div class="track"><i style="width:${Math.abs(x.flow)/max*100}%;background:${x.flow>=0?'var(--red)':'var(--green)'}"></i></div>
    <div class="pct ${cls(x.flow)}">${fmtAmt(x.flow)}</div></div>`).join('') || '<div style="color:var(--tm)">历史日未采集</div>';
  $('#capNotes').innerHTML=`${c.main_note}<br>${c.north_note}`;
  const lhb=REPORT.lhb;
  $('#lhb').innerHTML=lhb?`<div style="color:var(--t2);margin-bottom:6px">上榜 ${lhb.count} 只 · 合计净买入 <b class="${cls(lhb.total_net)}">${fmtAmt(lhb.total_net)}</b></div>`+
    lhb.top.map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.pct)}">${fmtPct(x.pct)}</div><div class="pct ${cls(x.net)}" style="width:82px">${fmtAmt(x.net)}</div></div>`).join(''):'<div style="color:var(--tm)">无数据</div>';
}
function renderNews(){
  const list=REPORT.news||[];
  $('#newsList').innerHTML=list.length?list.map(x=>`<div class="item"><b>${x.title}</b>
    <div class="meta"><span>${x.time||''}</span><span>${x.src||''}</span><span class="pill">${x.tag||'消息'}</span></div>
    <div class="effect">${x.effect||''}</div></div>`).join(''):'<div style="color:var(--tm)">历史日未采集消息面；正式版由 Claude 在生成时补充。</div>';
}
function renderOutlook(){
  const p=REPORT.prediction;
  if(!p){$('#outlookBody').innerHTML='<div style="color:var(--tm)">无预测数据</div>';return}
  const d=p.index.dir==='up'?'偏多':(p.index.dir==='down'?'偏空':'震荡');
  $('#predConf').textContent=`置信度 ${(p.confidence*100).toFixed(0)}%`;
  const bull=(p.sectors.bull||[]).map(x=>typeof x==='string'?x:(x.name||''));
  const bear=(p.sectors.bear||[]).map(x=>typeof x==='string'?x:(x.name||''));
  const watch=(p.stocks.watch||[]).map(c=>{const code=typeof c==='string'?c:c.code;const s=REPORT.stocks.find(x=>x.code===code);return s?s.name:code});
  $('#outlookBody').innerHTML=`
    <div class="levels">
      <div><small>方向</small><b class="${p.index.dir==='up'?'up':(p.index.dir==='down'?'down':'flat')}">${d}</b></div>
      <div><small>预测区间</small><b>${p.index.range[0].toFixed(0)}–${p.index.range[1].toFixed(0)}</b></div>
      <div><small>支撑</small><b class="down">${p.index.support.toFixed(0)}</b></div>
      <div><small>压力</small><b class="up">${p.index.resistance.toFixed(0)}</b></div>
    </div>
    <div style="margin:13px 0 8px;color:var(--t2)">${p.summary}</div>
    <div class="scen">
      <div><b>看多板块</b>${bull.join('、')||'—'}</div>
      <div><b>看空板块</b>${bear.join('、')||'—'}</div>
      <div><b>关注个股</b>${watch.join('、')||'—'}</div>
    </div>
    ${(p.scenarios&&p.scenarios.length)?`<div class="scen" style="margin-top:10px">${p.scenarios.map(s=>`<div><b>${s.name||''} ${s.prob!=null?Math.round(s.prob*100)+'%':''}</b>${s.trigger||''}${s.range?`<br><span style="color:var(--t2)">${s.range[0]}–${s.range[1]}</span>`:''}</div>`).join('')}</div>`:''}
    ${p.invalidation?`<div class="lesson">失效条件：${p.invalidation}</div>`:''}
    <div class="lesson">预测已冻结到 predictions/${REPORT.date}.json；下一交易日报告将自动回溯校验（方向/区间/支撑压力/板块/个股）。</div>`;
}
function renderRetro(){
  const r=REPORT.retro;
  if(!r){$('#retroBody').innerHTML=`<div class="card"><h3>复盘校验</h3><div style="color:var(--tm)">本报告为序列首日，暂无可校验的上一份预测。下一交易日起将自动回溯。</div></div>`;return}
  const ok=r.items.filter(x=>x.hit).length, total=r.items.length;
  $('#retroBody').innerHTML=`
    <div class="retrostats">
      <div><small>上一份预测</small><b style="font-size:17px">${r.prev_date}</b></div>
      <div><small>命中率</small><b class="${r.hit_rate>=60?'ok':(r.hit_rate>=40?'mid':'bad')}">${r.hit_rate}%</b><small>${ok}/${total}</small></div>
      <div><small>置信加权</small><b>${r.weighted}%</b><small>Brier ${r.brier}</small></div>
      <div><small>有效校验项</small><b>${r.coverage}</b><small>覆盖率</small></div>
      <div><small>累计复盘</small><b class="${(r.cumulative&&r.cumulative.hit_rate>=60)?'ok':'mid'}">${r.cumulative?r.cumulative.hit_rate+'%':'—'}</b><small>${r.cumulative?r.cumulative.days+' 个交易日':'—'}</small></div>
    </div>
    <div class="card" style="margin-bottom:12px"><h3>置信度校准 <span>预测置信 vs 实际命中</span></h3><div id="calib"></div></div>
    <div class="card"><h3>逐项校验 <span>预测 vs 实际</span></h3>
      <div class="tblwrap"><table><thead><tr><th>类型</th><th>预测</th><th>实际</th><th>结果</th><th>说明</th></tr></thead><tbody>
      ${r.items.map(x=>`<tr><td>${x.type}</td><td>${x.target}</td><td>${x.actual}</td>
        <td class="${x.hit?'ok':'bad'}">${x.hit?'✅ 命中':'❌ 未中'}</td><td style="text-align:left;color:var(--t2)">${x.note}</td></tr>`).join('')}
      </tbody></table></div></div>
    <div class="card" style="margin-top:12px"><h3>经验与修正</h3>
      ${r.lessons.length?r.lessons.map(x=>`<div class="lesson">${x}</div>`).join(''):'<div style="color:var(--tm)">本日无重大偏差；维持现有权重。</div>'}
      <div style="color:var(--tm);font-size:11.5px;margin-top:8px">规则：单次失误不改权重；近20日同类命中率偏离基准才调整（λ≤0.3，月更）；n<10 仅观察。</div>
    </div>`;
}
function renderFollowthrough(){
  const f=REPORT.followthrough;
  if(!f){$('#followStats').innerHTML='<div style="color:var(--tm)">历史日/无数据</div>';$('#followTop').innerHTML='';$('#followGroups').innerHTML='';return}
  $('#followMeta').textContent=`对照 ${f.prev_date} 涨停池`;
  $('#followStats').innerHTML=`
    <div><small>样本</small><b>${f.count}</b></div>
    <div><small>晋级率</small><b class="${f.promotion_rate>=50?'up':'flat'}">${f.promotion_rate}%</b></div>
    <div><small>平均涨幅</small><b class="${cls(f.avg_ret)}">${fmtPct(f.avg_ret)}</b></div>
    <div><small>收红比例</small><b>${f.positive_rate}%</b></div>`;
  $('#followTop').innerHTML=f.top.map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div style="flex:1"><span class="pill">${x.boards}板</span> <span style="color:var(--tm);font-size:11px">${x.industry||''}</span></div>
    <div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
  $('#followGroups').innerHTML=f.groups.map(g=>`<div class="secrow"><div class="nm">${g.label}</div>
    <div style="flex:1;color:var(--tm);font-size:12px">n=${g.n}</div>
    <div class="pct ${cls(g.avg)}">${fmtPct(g.avg)}</div><div class="pct" style="width:74px">晋级${g.promo}%</div></div>`).join('');
}
function renderAll(){
  const d=REPORT.date, wd=new Date(d+'T15:00:00').getDay(), w=['周日','周一','周二','周三','周四','周五','周六'][wd];
  $('#dateLabel').textContent=d+' · '+wd;
  $('#pageTitle').childNodes[0].nodeValue='A股盘后简报 ';
  $('#subLine').textContent=`${REPORT.indices.map(x=>x.name+' '+fmtPct(x.ret)).join(' · ')} ｜ 成交 ${fmtAmt(REPORT.total_amount)}`;
  $('#summaryText').textContent=REPORT.summary||(REPORT.prediction?REPORT.prediction.summary:'—');
  renderKpis(); renderChart(0); renderBread(); renderSectors(); renderMiniMovers(); renderFollowthrough(); renderStocks(); renderCapital(); renderNews(); renderOutlook(); renderRetro();
  const sel=$('#dateSelect'); sel.innerHTML=DATES.map(x=>`<option value="${x}" ${x===REPORT.date?'selected':''}>${x}</option>`).join('');
  sel.onchange=e=>{location.href=e.target.value+'.html'};
  const di=DATES.indexOf(REPORT.date);
  const pv=$('#prevDate'), nx=$('#nextDate');
  if(di>0){pv.onclick=()=>location.href=DATES[di-1]+'.html'}else{pv.disabled=true;pv.style.opacity=.35}
  if(di<DATES.length-1){nx.onclick=()=>location.href=DATES[di+1]+'.html'}else{nx.disabled=true;nx.style.opacity=.35}
  $('#archive').innerHTML=DATES.slice().reverse().map(x=>`<a href="${x}.html" class="${x===REPORT.date?'on':''}"><span>${x}</span><small>${x===REPORT.date?'当前':''}</small></a>`).join('');
  $('#idxBtns').innerHTML=REPORT.indices.map((x,i)=>`<button class="idxbtn ${i===0?'on':''}" data-idx="${i}">${x.name}</button>`).join('');
  $$('#idxBtns .idxbtn').forEach(b=>b.onclick=()=>renderChart(+b.dataset.idx));
  $$('#tabs button').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
  $$('nav.side a').forEach(a=>a.onclick=e=>{e.preventDefault();switchTab(a.dataset.nav);document.getElementById(a.dataset.nav).scrollIntoView({behavior:'smooth',block:'start'})});
  $('#stockSearch').oninput=e=>{stockQuery=e.target.value;renderStocks()};
  $$('[data-filter]').forEach(b=>b.onclick=()=>{stockFilter=b.dataset.filter;renderStocks()});
  $$('#stockTable th[data-sort]').forEach(th=>th.onclick=()=>{
    const k=th.dataset.sort; stockSort={key:k,asc:stockSort.key===k?!stockSort.asc:false}; renderStocks();
  });
  $('#dClose').onclick=()=>$('#drill').close();
  $('#drill').onclick=e=>{if(e.target===$('#drill'))$('#drill').close()};
  $('#menuBtn').onclick=()=>$('#side').classList.toggle('open');
  const q=new URLSearchParams(location.search).get('tab')||location.hash.replace('#','');
  if(q) switchTab(q);
  $('#footer').innerHTML=`口径说明：${REPORT.meta.amount_note}<br>${REPORT.meta.north_note}<br>${REPORT.meta.flow_note}<br>${REPORT.meta.breadth_note}<br>来源：${REPORT.meta.source}`;
}
function switchTab(t){
  $$('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));
  $$('.panel').forEach(p=>p.classList.toggle('on',p.dataset.panel===t));
}
renderAll();
</script>
</body>
</html>'''

def render_index(dates, latest):
    cards = "".join([f'<a class="cardlink" href="{d}.html"><b>{d}</b><span>盘后简报</span></a>' for d in sorted(dates, reverse=True)])
    html = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0"><title>A股盘后简报 · 归档</title>
<style>body{{margin:0;background:#0f0f0d;color:#e6e1d6;font:14px/1.6 system-ui,"Microsoft YaHei",sans-serif;padding:40px}}
h1{{font-size:24px;margin:0 0 6px}}.sub{{color:#777166;margin-bottom:24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;max-width:1100px}}
.cardlink{{display:block;background:#1c1c18;border:1px solid #2a2a25;border-radius:12px;padding:16px;color:inherit;text-decoration:none}}
.cardlink:hover{{border-color:#4a3f22;background:#22221d}}.cardlink b{{display:block;font-size:18px;color:#d4a853}}.cardlink span{{color:#777166;font-size:12px}}</style></head>
<body><h1>A股盘后简报 · 历史归档</h1><div class="sub">点击日期打开对应简报 · 最新 {latest}</div><div class="grid">{cards}</div></body></html>'''
    (OUT / "index.html").write_text(html, encoding="utf-8")

def compute_audit():
    entries = []
    preds = sorted((OUT / "predictions").glob("*.json"))
    for i in range(1, len(preds)):
        d = preds[i].stem
        dfp = OUT / "data" / f"{d}.json"
        if not dfp.exists():
            continue
        try:
            data = json.loads(dfp.read_text(encoding="utf-8"))
            prev = json.loads(preds[i - 1].read_text(encoding="utf-8"))
        except Exception:
            continue
        r = score_prediction(prev, data)
        if not r:
            continue
        hits = sum(1 for x in r["items"] if x["hit"])
        entries.append({"date": d, "prev_date": r["prev_date"], "hit_rate": r["hit_rate"],
                        "weighted": r["weighted"], "coverage": r["coverage"],
                        "confidence": prev.get("confidence"), "hits": hits, "items": len(r["items"])})
    return entries

def finalize(date, data):
    pred_file = OUT / "predictions" / f"{date}.json"
    if pred_file.exists():
        try:
            pred = json.loads(pred_file.read_text(encoding="utf-8"))
        except Exception:
            pred = predict(data) if INDEX_SERIES.get("1.000001") else None
    else:
        if not INDEX_SERIES.get("1.000001"):
            return None
        pred = predict(data)
        if pred:
            pred_file.write_text(json.dumps(pred, ensure_ascii=False, indent=2), encoding="utf-8")
    prev_files = sorted([p for p in (OUT / "predictions").glob("*.json") if p.stem < date])
    prev = None
    if prev_files:
        try:
            prev = json.loads(prev_files[-1].read_text(encoding="utf-8"))
        except Exception:
            prev = None
    retro = score_prediction(prev, data) if prev else None
    audit = compute_audit()
    (OUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    if retro:
        tot = sum(x.get("items", 1) for x in audit) or 1
        hits = sum(x.get("hits", 0) for x in audit)
        retro["cumulative"] = {"days": len(audit),
                               "hit_rate": round(hits / tot * 100, 1) if audit else 0,
                               "weighted": round(sum(x["weighted"] * x.get("items", 1) for x in audit) / tot, 1) if audit else 0}
    data["audit"] = audit
    news_file = OUT / "news" / f"{date}.json"
    if news_file.exists():
        try:
            data["news"] = json.loads(news_file.read_text(encoding="utf-8"))
        except Exception:
            data["news"] = []
    elif date == "2026-11-02":
        data["news"] = NEWS
    else:
        data["news"] = []
    dates = sorted([p.stem for p in OUT.glob("20*.html")])
    if date not in dates:
        dates.append(date); dates.sort()
    return render(data, dates, retro, pred)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "predictions").mkdir(exist_ok=True)
    data_only = "--data-only" in sys.argv
    render_only = "--render-only" in sys.argv
    args = [a for a in sys.argv[1:] if re.match(r"\d{4}-\d{2}-\d{2}", a)]
    if render_only:
        for date in sorted(args):
            fp = OUT / "data" / f"{date}.json"
            if not fp.exists():
                print("skip", date, "no data cache"); continue
            data = json.loads(fp.read_text(encoding="utf-8"))
            out = finalize(date, data)
            if out: print("written", out)
        dates = sorted([p.stem for p in OUT.glob("20*.html")])
        (OUT / "reports.json").write_text(json.dumps({"dates": dates}, ensure_ascii=False, indent=2), encoding="utf-8")
        if dates: render_index(dates, dates[-1])
        print("done", OUT); return
    # 指数历史（一次）
    global INDEX_SERIES
    INDEX_SERIES = {}
    for secid, name, tcode in INDEXES:
        try:
            INDEX_SERIES[secid] = em_kline(secid, 160)
        except Exception as e:
            print("index kline fail", name, e); INDEX_SERIES[secid] = []
    latest_date = INDEX_SERIES["1.000001"][-1]["date"] if INDEX_SERIES["1.000001"] else datetime.now().strftime("%Y-%m-%d")
    if not args:
        args = [latest_date]
    # 板块与历史（一次，80个主要行业）
    boards = em_boards()[:80]
    board_hist = {}
    for b in boards:
        code = b.get("f12")
        try:
            board_hist[code] = em_kline("90." + code, 160)
        except Exception:
            board_hist[code] = []
    # 核心池历史（一次）
    core_hist = {}
    for code, name in CORE:
        try:
            core_hist[code] = em_kline(em_secid(code), 160)
        except Exception:
            core_hist[code] = []
    # 全市场（仅最新日）
    market_rows = []
    if latest_date in args:
        try:
            market_rows = em_market_all()
            print("market rows", len(market_rows))
        except Exception as e:
            print("market fail", e)
    # 按日期顺序生成
    for date in sorted(args):
        is_latest = (date == latest_date)
        data = build_date(date, boards, board_hist, INDEX_SERIES, core_hist, latest_date, market_rows, is_latest)
        if not data["indices"]:
            print("skip", date, "no index data"); continue
        (OUT / "data").mkdir(exist_ok=True)
        (OUT / "data" / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if data_only:
            data_dir = OUT / "data"; data_dir.mkdir(exist_ok=True)
            (data_dir / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            pred_file = OUT / "predictions" / f"{date}.json"
            if not pred_file.exists():
                p0 = predict(data)
                if p0:
                    pred_file.write_text(json.dumps(p0, ensure_ascii=False, indent=2), encoding="utf-8")
            print("data", data_dir / f"{date}.json")
            continue
        out = finalize(date, data)
        print("written", out)
    # manifest + index
    dates = sorted([p.stem for p in OUT.glob("20*.html")])
    (OUT / "reports.json").write_text(json.dumps({"dates": dates}, ensure_ascii=False, indent=2), encoding="utf-8")
    if dates:
        render_index(dates, dates[-1])
    print("done", OUT)

NEWS = [
 {"title":"11月首个交易日A股开门红：三大指数收涨，创业板指+1.87%，全市场超百股涨停","src":"东方财富/央广","time":"2026-11-02 15:30","tag":"市场","effect":"成交1.78万亿、放量1092亿；超4600股上涨，情绪明显修复。"},
 {"title":"央行、证监会等召集会议，研究优化股票回购增持再贷款、推动资本市场工具使用","src":"东方财富","time":"2026-11-02","tag":"政策","effect":"盘后央行公告11月3日开展SFISF操作，31家机构申报需求超1000亿元。"},
 {"title":"AI漫剧/传媒/短剧游戏爆发，传媒板块涨停30余只；AI应用端大面积涨停","src":"东方财富焦点复盘","time":"2026-11-02","tag":"产业","effect":"央视报道海外AI漫剧活跃用户超1.5亿；AI+内容成为当日最强主线。"},
 {"title":"大金融做多提振人气，国金证券、太平洋涨停；白酒超跌反弹，茅台涨3%重返1400元","src":"东方财富/新浪财经","time":"2026-11-02","tag":"板块","effect":"资金从银行/贵金属转向券商、消费与成长题材。"},
 {"title":"10月制造业PMI 49.3%，重回收缩区间；高技术制造业PMI 51.3%仍扩张","src":"统计局/媒体","time":"2026-11-01","tag":"宏观","effect":"总量偏弱、结构分化，政策预期升温；关注后续稳增长落地。"},
]

if __name__ == "__main__":
    main()
