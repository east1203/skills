#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股底部路径推演 · 数据刷新（每天可更新）

只生成数据，不生成报告：把最新行情/拥挤度/两融/持仓写入
    报告/底部推演/data.json
平台「底部推演」页内嵌的报告在浏览器端读取该 JSON 渲染，
因此每天只需重跑本脚本（约 10—25 秒），报告正文与框架保持不变。

用法:
  py bottom_stage.py                # 刷新数据
  py bottom_stage.py --no-cache     # 同上（当前无缓存，保留参数兼容）
  py bottom_stage.py --quiet        # 少打印

数据源:
  指数/ETF 日K     : 新浪财经 CN_MarketData.getKLineData（不复权，含成交量）
  拥挤度            : 报告/A股拥挤度/data/latest.json（由 crowding_daily.py 生成）
  两融余额/占比     : 东方财富 datacenter RPTA_RZRQ_LSHJ
  两融担保比例      : 东方财富 datacenter RPTA_WEB_MARGIN_DAILYTRADE
  持仓实时行情      : 腾讯 qt.gtimg.cn 批量
  持仓清单          : 报告/持仓追踪/holdings.json
"""
import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
REPORT = PLATFORM / "报告"
BASE = REPORT / "底部推演"
DATA = BASE / "data.json"
HTML = BASE / "A股底部路径推演.html"
CROWD_SCRIPT = Path(__file__).with_name("crowding_daily.py")
HOLDINGS = REPORT / "持仓追踪" / "holdings.json"
HOLD_SNAP = REPORT / "持仓追踪" / "持仓快照_latest.json"
CROWD_LATEST = REPORT / "A股拥挤度" / "data" / "latest.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
TIMEOUT = 20
NO_PROXY = {"http": None, "https": None}

# 指数：代码、名称
INDEXES = [
    ("sh000001", "上证指数"), ("sh000300", "沪深300"), ("sz399006", "创业板指"),
    ("sh000688", "科创50"), ("sh000852", "中证1000"), ("sh000510", "中证A500"),
    ("sh000016", "上证50"), ("sz399001", "深证成指"),
]
# ETF：代码、名称
ETFS = [
    ("sh512480", "半导体ETF"), ("sh512400", "有色ETF"), ("sh518880", "黄金ETF"),
    ("sh512000", "券商ETF"), ("sz159992", "创新药ETF"), ("sh588000", "科创50ETF"),
    ("sh510300", "沪深300ETF"), ("sh515790", "光伏ETF"), ("sh512660", "军工ETF"),
    ("sh513130", "恒生科技ETF"), ("sh510050", "上证50ETF"),
]

# 人工项（估值分位等无法从公开日K直接算，按周/月度人工更新即可）
MANUAL = {
    "a1": {"v": "1%—4%", "as_of": "2026-11-27", "ok": True, "note": "创业板 PE 24.7x，2010 年以来 1%—4% 分位"},
    "a2": {"v": "0.0%", "as_of": "2026-11-20", "ok": True, "note": "创业板/沪深300 PE 比处 2010 年以来最低分位"},
    "a3": {"v": "接近阈值", "as_of": "2026-11-09", "ok": None, "note": "华泰：破净率/ERP/股息率-国债均已接近历次底部阈值"},
    "a4": {"v": "82.8%", "as_of": "2026-11-22", "ok": False, "note": "上证50 动态估值仍在历史高位，非全面便宜"},
    "c1": {"v": "8000 亿", "as_of": "2026-11-26", "ok": True, "note": "10 月初以来股票型 ETF 净申购超 8000 亿，宽基 4000 亿"},
    "c2": {"v": "未转正", "as_of": "2026-11-26", "ok": False, "note": "产业资本净增持尚未转正、回购未连续放大"},
    "c3": {"v": "-58.7%", "as_of": "2026-11-26", "ok": False, "note": "新发偏股基金近一月均值较 4 月减少 58.7%"},
    "d3": {"v": "未形成", "as_of": "2026-11-27", "ok": False, "note": "周线 MACD 底背离尚未形成"},
    "e1": {"v": "4.93%", "as_of": "2026-11-27", "ok": False, "note": "10Y 美债 4.93%；12 月加息概率 78%—85%"},
    "e2": {"v": "待落地", "as_of": "2026-11-27", "ok": None, "note": "国常会提「谋划出台增量政策」，待 12 月会议"},
    "e3": {"v": "未止跌", "as_of": "2026-11-27", "ok": False, "note": "美韩 AI 科技股波动仍在，输入性冲击未消"},
}

# 政策底是否已现：2026-11-27 国常会（类平准基金/国家队）+ 证监会五方面部署。
# 若后续政策被证伪或重置（如再度跌破政策发布日低点且政策转向），改为 False。
POLICY_BOTTOM = True
POLICY_DATE = "2026-11-27"   # 政策底交易日（国常会/国家队明牌当天）

SIGNAL_DEFS = [
    ("A", "估值类", [
        ("a1", "创业板 PE 分位", "1%—4%"),
        ("a2", "创业板/沪深300 相对 PE 分位", "0.0%"),
        ("a3", "破净率 / 股权风险溢价 ERP", "接近底部阈值"),
        ("a4", "上证50 估值分位", "82.8%"),
    ]),
    ("B", "情绪 / 交易类", [
        ("b1", "两融平均维持担保比例", "<240%"),
        ("b2", "融资余额占流通市值", "<2.5%"),
        ("b3", "全A 成交额", "<1.2 万亿"),
        ("b4", "涨停家数", "<30 家"),
        ("b5", "换手率 3 年分位", "<20%"),
    ]),
    ("C", "资金类", [
        ("c1", "ETF 连续净申购", "持续为正"),
        ("c2", "产业资本净增持", "转正"),
        ("c3", "新发偏股基金", "回暖"),
    ]),
    ("D", "技术类", [
        ("d1", "回踩不破 11/25 低点", "缩量不创新低"),
        ("d2", "主要指数站上 MA60", "上证 & 创业板"),
        ("d3", "周线 MACD 底背离", "形成"),
    ]),
    ("E", "基本面 / 外部", [
        ("e1", "美联储转鸽 / 美债回落", "10Y<4.6%"),
        ("e2", "增量政策落地", "中央经济工作会议"),
        ("e3", "美韩 AI 科技股止跌", "企稳"),
    ]),
]


def log(msg, quiet=False):
    if quiet:
        return
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "utf-8"
        print(str(msg).encode(enc, "replace").decode(enc, "replace"), flush=True)


def http_json(url, params=None, tries=3, referer="https://finance.sina.com.cn", quiet=False):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=TIMEOUT, proxies=NO_PROXY,
                             headers={"User-Agent": UA, "Referer": referer})
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
            time.sleep(0.8 * (i + 1))
    raise RuntimeError(f"请求失败 {url}: {last}")


def sina_kline(symbol, n=320, quiet=False):
    """新浪日K：[{day, close, volume}]"""
    url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    p = {"symbol": symbol, "scale": "240", "ma": "no", "datalen": str(n)}
    txt = None
    for i in range(3):
        try:
            r = requests.get(url, params=p, timeout=TIMEOUT, proxies=NO_PROXY,
                             headers={"User-Agent": UA, "Referer": referer_of("sina")})
            txt = r.text.strip()
            if txt.startswith("["):
                break
        except Exception:
            pass
        time.sleep(0.8 * (i + 1))
    if not txt or not txt.startswith("["):
        raise RuntimeError(f"K线为空 {symbol}")
    return json.loads(txt)


def referer_of(kind):
    return "https://finance.sina.com.cn" if kind == "sina" else "https://gu.qq.com/"


def ma(vals, n):
    return round(sum(vals[-n:]) / n, 3) if len(vals) >= n else None


def rsi14(closes, n=14):
    if len(closes) < n + 2:
        return None
    gain = loss = 0.0
    for i in range(-n, 0):
        d = closes[i] - closes[i - 1]
        gain += max(d, 0)
        loss += max(-d, 0)
    if loss == 0:
        return 100.0
    rs = (gain / n) / (loss / n)
    return round(100 - 100 / (1 + rs), 1)


def pct(a, b):
    return round((a / b - 1) * 100, 2) if b else None


def build_series(rows, n=170):
    rows = rows[-n:]
    return {
        "dates": [x["day"][5:] for x in rows],
        "values": [round(float(x["close"]), 2) for x in rows],
    }


def metrics(rows, name, code):
    closes = [float(x["close"]) for x in rows]
    volt = [float(x.get("volume") or 0) for x in rows]
    cur = closes[-1]
    win = rows[-250:] if len(rows) >= 250 else rows
    wc = [float(x["close"]) for x in win]
    hi = max(wc)
    lo = min(wc)
    hi_idx = wc.index(hi)
    lo_idx = wc.index(lo)
    i20, i60, i120 = ma(closes, 20), ma(closes, 60), ma(closes, 120)
    v5 = sum(volt[-5:]) / 5 if len(volt) >= 5 else 0
    v60 = sum(volt[-60:]) / 60 if len(volt) >= 60 else 0
    return {
        "code": code, "name": name, "close": round(cur, 3),
        "pct": pct(cur, closes[-2]) if len(closes) > 1 else None,
        "ma20": i20, "ma60": i60, "ma120": i120,
        "rsi": rsi14(closes),
        "hi": round(hi, 3), "hi_date": win[hi_idx]["day"],
        "lo": round(lo, 3), "lo_date": win[lo_idx]["day"],
        "dd": pct(cur, hi), "from_lo": pct(cur, lo),
        "days_since_lo": len(wc) - 1 - lo_idx,
        "vw_ratio": round(v5 / v60 * 100, 1) if v60 else None,
        "above_ma20": bool(i20 and cur > i20),
        "above_ma60": bool(i60 and cur > i60),
        "above_ma120": bool(i120 and cur > i120),
    }


# ---------------- 数据源 ----------------
def load_crowding(quiet=False):
    try:
        d = json.loads(CROWD_LATEST.read_text(encoding="utf-8"))
        return {
            "date": d.get("date"), "score": d.get("score"), "tier": d.get("tier"),
            "turn": d.get("turn"), "turn_pct3": d.get("turn_pct3"),
            "total_tv": d.get("total_tv"), "amt_pct3": d.get("amt_pct3"),
            "n_zt": d.get("n_zt"), "top_sector": d.get("top_sector"),
            "stale": False,
        }
    except Exception as e:
        log(f"  ! 拥挤度读取失败：{e}", quiet)
        return {"stale": True}


def crowd_date():
    try:
        return json.loads(CROWD_LATEST.read_text(encoding="utf-8")).get("date")
    except Exception:
        return None


def maybe_refresh_crowding(trade_date, quiet=False):
    """拥挤度/涨停池落后于当日时，先跑 crowding_daily.py --fast，保证 b3/b4/b5 用当日数据。"""
    cur = crowd_date()
    if not trade_date or cur == trade_date:
        return cur, False
    if not CROWD_SCRIPT.exists():
        log(f"  ! 拥挤度脚本不存在，沿用 {cur}", quiet)
        return cur, False
    log(f"  拥挤度数据 {cur or '缺失'} 落后于交易日 {trade_date}，先刷新…", quiet)
    try:
        r = subprocess.run([sys.executable, str(CROWD_SCRIPT), "--fast"],
                           cwd=str(PLATFORM), capture_output=True, text=True, timeout=420)
        if r.returncode != 0:
            tail = (r.stderr or r.stdout or "")[-300:]
            log(f"  ! 拥挤度刷新失败（沿用旧值）：{tail}", quiet)
    except Exception as e:
        log(f"  ! 拥挤度刷新异常：{e}", quiet)
    return crowd_date(), True


def fetch_market_snapshot(trade_date, quiet=False):
    """当日全A成交额与涨停家数（东财），用于覆盖可能滞后的拥挤度文件。"""
    out = {"date": trade_date, "total_tv": None, "zt": None, "source": "东财"}
    if not trade_date:
        return out
    try:
        tv, got = 0.0, False
        for secid in ("1.000001", "0.399001"):
            p = {"secid": secid, "klt": 101, "fqt": 1, "lmt": 12,
                 "fields1": "f1,f2,f3,f4,f5,f6",
                 "fields2": "f51,f52,f53,f54,f55,f56,f57", "end": "20500101"}
            d = http_json("https://push2his.eastmoney.com/api/qt/stock/kline/get", p,
                          referer="https://quote.eastmoney.com/", quiet=quiet)
            for row in ((d.get("data") or {}).get("klines") or []):
                pp = row.split(",")
                if pp and pp[0] == trade_date:
                    tv += float(pp[6] or 0) / 1e8
                    got = True
        if got:
            out["total_tv"] = round(tv, 0)
    except Exception as e:
        log(f"  ! 当日成交额（东财）失败：{e}", quiet)
    if out["total_tv"] is None:
        # 腾讯兜底：指数 f37 = 成交额（万元），沪+深相加
        try:
            r = requests.get("https://qt.gtimg.cn/q=sh000001,sz399001", timeout=TIMEOUT,
                             headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"},
                             proxies=NO_PROXY)
            r.encoding = "gbk"
            tv, got = 0.0, False
            for line in r.text.split(";"):
                if '="' not in line:
                    continue
                f = line.split('="', 1)[1].rstrip('";').split("~")
                if len(f) < 38 or (f[30] or "")[:8] != trade_date.replace("-", ""):
                    continue
                try:
                    tv += float(f[37] or 0) / 1e4
                    got = True
                except Exception:
                    pass
            if got:
                out["total_tv"] = round(tv, 0)
                out["source"] = "腾讯(指数成交额)+东财"
        except Exception as e:
            log(f"  ! 当日成交额（腾讯）失败：{e}", quiet)
    try:
        p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
             "Pageindex": 0, "pagesize": 1000, "sort": "fbt:asc",
             "date": trade_date.replace("-", "")}
        d = http_json("https://push2ex.eastmoney.com/getTopicZTPool", p,
                      referer="https://quote.eastmoney.com/", quiet=quiet)
        pool = ((d.get("data") or {}).get("pool") or [])
        out["zt"] = len(pool)
    except Exception as e:
        log(f"  ! 当日涨停池失败：{e}", quiet)
    return out


def fetch_margin(quiet=False):
    out = {"bal": None, "bal_date": None, "bal_chg5": None, "bal_chg20": None,
           "rzyezb": None, "ratio": None, "ratio_date": None, "ratio_chg20": None, "stale": True}
    # 余额
    try:
        p = {"reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL", "pageNumber": "1",
             "pageSize": "120", "sortColumns": "DIM_DATE", "sortTypes": "-1",
             "source": "WEB", "client": "WEB"}
        d = http_json("https://datacenter-web.eastmoney.com/api/data/v1/get", p,
                      referer="https://data.eastmoney.com/rzrq/", quiet=quiet)
        rows = ((d.get("result") or {}).get("data") or [])
        rows.sort(key=lambda x: str(x.get("DIM_DATE")))
        if rows:
            def num(x, k):
                try:
                    return float(x.get(k) or 0)
                except Exception:
                    return 0.0
            bals = [num(x, "RZRQYE") / 1e8 for x in rows]
            zb = [num(x, "RZYEZB") for x in rows]
            out.update({
                "bal": round(bals[-1], 1), "bal_date": str(rows[-1].get("DIM_DATE"))[:10],
                "bal_chg5": round(bals[-1] - bals[-6], 1) if len(bals) >= 6 else None,
                "bal_chg20": round(bals[-1] - bals[-21], 1) if len(bals) >= 21 else None,
                "rzyezb": round(zb[-1], 3) if zb else None, "stale": False,
            })
    except Exception as e:
        log(f"  ! 两融余额失败：{e}", quiet)
    # 担保比例
    try:
        p = {"reportName": "RPTA_WEB_MARGIN_DAILYTRADE",
             "columns": "STATISTICS_DATE,MARGIN_BALANCE,AVG_GUARANTEE_RATIO,TOTAL_GUARANTEE",
             "pageNumber": "1", "pageSize": "80",
             "sortColumns": "STATISTICS_DATE", "sortTypes": "-1",
             "source": "WEB", "client": "WEB"}
        d = http_json("https://datacenter-web.eastmoney.com/api/data/v1/get", p,
                      referer="https://data.eastmoney.com/rzrq/zhtjday.html", quiet=quiet)
        rows = ((d.get("result") or {}).get("data") or [])
        rows.sort(key=lambda x: str(x.get("STATISTICS_DATE")))
        ratios = []
        for x in rows:
            try:
                ratios.append(float(x.get("AVG_GUARANTEE_RATIO") or 0))
            except Exception:
                ratios.append(0.0)
        if ratios:
            out["ratio"] = round(ratios[-1], 1)
            out["ratio_date"] = str(rows[-1].get("STATISTICS_DATE"))[:10]
            out["ratio_chg20"] = round(ratios[-1] - ratios[-21], 1) if len(ratios) >= 21 else None
    except Exception as e:
        log(f"  ! 担保比例失败：{e}", quiet)
    return out


def tencent_quotes(codes):
    """批量行情：{code: {price, pct, pe, pb}}"""
    def sym(c):
        if len(c) == 5:
            return "hk" + c
        return ("sh" if c[0] in "69" else "bj" if c[0] == "8" else "sz") + c
    q = ",".join(sym(c) for c in codes)
    r = requests.get("https://qt.gtimg.cn/q=" + q, timeout=TIMEOUT, proxies=NO_PROXY,
                     headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"})
    r.encoding = "gbk"
    out = {}
    for line in r.text.split(";"):
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        m = re.search(r"v_(\w+)=", key + "=")
        if not m:
            continue
        s = m.group(1)
        parts = val.strip().strip('"').split("~")
        if len(parts) < 40:
            continue
        code = s[-5:] if s.startswith("hk") else s[2:]
        try:
            out[code] = {
                "price": float(parts[3]) if parts[3] else None,
                "pct": float(parts[32]) if parts[32] else None,
                "pe": float(parts[39]) if parts[39] else None,
                "pb": float(parts[46]) if len(parts) > 46 and parts[46] else None,
            }
        except Exception:
            continue
    return out


def build_holdings(quiet=False):
    try:
        items = json.loads(HOLDINGS.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"  ! 持仓读取失败：{e}", quiet)
        return {"items": [], "themes": [], "count": 0, "total_mv": None}
    snap = {}
    try:
        s = json.loads(HOLD_SNAP.read_text(encoding="utf-8"))
        snap = {"fx": s.get("fx_hkd_cny") or 0.92,
                "gen": s.get("generated_at"),
                "themes": s.get("themes") or []}
    except Exception:
        snap = {"fx": 0.92, "themes": []}
    fx = snap["fx"]
    codes = [x.get("code") for x in items if x.get("code")]
    try:
        quotes = tencent_quotes(codes)
    except Exception as e:
        log(f"  ! 持仓行情失败：{e}（沿用快照价格）", quiet)
        quotes = {}
    snap_prices = {}
    try:
        for h in json.loads(HOLD_SNAP.read_text(encoding="utf-8")).get("holdings", []):
            snap_prices[h.get("code")] = h
    except Exception:
        pass

    rows = []
    for x in items:
        code = x.get("code")
        q = quotes.get(code) or {}
        sp = snap_prices.get(code) or {}
        price = q.get("price") or sp.get("price")
        chg = q.get("pct") if q.get("pct") is not None else sp.get("chg")
        if not price:
            continue
        is_hk = len(code) == 5
        shares = float(x.get("shares") or 0)
        cost = float(x.get("cost") or 0)
        mv = price * shares * (fx if is_hk else 1)
        rows.append({
            "code": code, "name": x.get("name") or sp.get("name") or code,
            "sector": x.get("sector") or sp.get("industry") or "—",
            "price": round(price, 3), "chg": round(chg, 2) if chg is not None else None,
            "shares": shares, "cost": cost,
            "pnl_pct": round((price / cost - 1) * 100, 2) if cost else None,
            "mv": round(mv, 0), "is_hk": is_hk,
        })
    total = sum(r["mv"] for r in rows) or 1
    for r in rows:
        r["weight"] = round(r["mv"] / total * 100, 2)
    rows.sort(key=lambda r: -r["weight"])
    # 按板块聚合
    agg = {}
    for r in rows:
        a = agg.setdefault(r["sector"], {"sector": r["sector"], "mv": 0.0, "n": 0, "chg_w": 0.0})
        a["mv"] += r["mv"]
        a["n"] += 1
        a["chg_w"] += (r["chg"] or 0) * r["mv"]
    themes = []
    for a in agg.values():
        themes.append({"sector": a["sector"], "n": a["n"], "weight": round(a["mv"] / total * 100, 2),
                       "chg": round(a["chg_w"] / a["mv"], 2) if a["mv"] else None})
    themes.sort(key=lambda x: -x["weight"])
    chg_w = sum((r["chg"] or 0) * r["mv"] for r in rows) / total if rows else None
    return {"items": rows, "themes": themes, "count": len(rows),
            "total_mv": round(total, 0), "chg_w": round(chg_w, 2) if chg_w is not None else None,
            "fx": fx, "snapshot_at": snap.get("gen")}


# ---------------- 信号 ----------------
def build_signals(idx_map, crowd, margin, holdings, market=None, trade_date=""):
    sh = idx_map.get("sh000001") or {}
    cyb = idx_map.get("sz399006") or {}
    market = market or {}
    status = {}
    stale = {}

    def val_ok(ok):
        return True if ok is True else (False if ok is False else None)

    # 自动项
    if margin.get("ratio") is not None:
        status["b1"] = (margin["ratio"] < 240, f"{margin['ratio']}%", margin.get("ratio_date"))
    if margin.get("rzyezb") is not None:
        status["b2"] = (margin["rzyezb"] < 2.5, f"{margin['rzyezb']:.3f}%", margin.get("bal_date"))
    tv = market.get("total_tv") if market.get("date") == trade_date else None
    if tv is not None:
        status["b3"] = (tv < 12000, f"{round(tv)} 亿", trade_date)
    elif crowd.get("total_tv") is not None:
        status["b3"] = (crowd["total_tv"] < 12000, f"{round(crowd['total_tv'])} 亿", crowd.get("date"))
        stale["b3"] = crowd.get("date") != trade_date
    zt = market.get("zt") if market.get("date") == trade_date else None
    if zt is not None:
        status["b4"] = (zt < 30, f"{zt} 家", trade_date)
    elif crowd.get("n_zt") is not None:
        status["b4"] = (crowd["n_zt"] < 30, f"{crowd['n_zt']} 家", crowd.get("date"))
        stale["b4"] = crowd.get("date") != trade_date
    if crowd.get("turn_pct3") is not None:
        status["b5"] = (crowd["turn_pct3"] < 20, f"{crowd['turn_pct3']}%", crowd.get("date"))
        stale["b5"] = crowd.get("date") != trade_date
    if cyb.get("lo"):
        # 距低点≥5 个交易日且未跌破 → 视为「未创新低」，但尚未构成回踩确认
        d1_ok = (cyb.get("days_since_lo", 0) >= 5) and (cyb.get("close", 0) > cyb.get("lo", 0))
        status["d1"] = (d1_ok, f"距低点 {cyb.get('days_since_lo')} 日 · {cyb.get('from_lo')}%", cyb.get("lo_date"))
    if sh.get("ma60") and cyb.get("ma60"):
        ok = bool(sh.get("above_ma60") and cyb.get("above_ma60"))
        status["d2"] = (ok, f"上证{'✓' if sh.get('above_ma60') else '✗'} 创业板{'✓' if cyb.get('above_ma60') else '✗'}", cyb.get("hi_date"))
    # 人工项（ok 可为 None = 待观察）
    for k, m in MANUAL.items():
        okv = m.get("ok")
        status[k] = (True if okv is True else (False if okv is False else None), m.get("v"), m.get("as_of"))

    groups = []
    auto_ok = auto_total = 0
    for cat, cat_name, defs in SIGNAL_DEFS:
        rows = []
        for key, label, need in defs:
            st = status.get(key)
            auto = key not in MANUAL
            if st is None:
                ok, cur, asof = None, "—", ""
            else:
                ok, cur, asof = st
            is_stale = bool(stale.get(key))
            if auto and not is_stale:
                auto_total += 1
                if ok:
                    auto_ok += 1
            rows.append({"k": key, "label": label, "need": need, "cur": cur,
                         "as_of": asof, "ok": ok, "auto": auto, "stale": is_stale})
        groups.append({"cat": cat, "name": cat_name, "items": rows})
    return {"groups": groups, "auto_ok": auto_ok, "auto_total": auto_total}


def stage_of(sig, idx_map):
    """阶段判定：以自动信号为主，叠加「政策底是否已现」这一人工前提。

    自动项最多 7 个：b1 担保比例 / b2 融资占比 / b3 成交额 / b4 涨停数 / b5 换手分位 / d1 未创新低 / d2 站上MA60。
    过期项（如拥挤度未更新）不计入分母，避免用旧数据下判断。
    """
    auto_ok = sig["auto_ok"]
    total = max(1, sig.get("auto_total") or 1)
    flat = {i["k"]: i for g in sig["groups"] for i in g["items"]}
    d1 = (flat.get("d1") or {}).get("ok")
    d2 = (flat.get("d2") or {}).get("ok")
    if auto_ok >= total - 1 and d1 and d2:
        return {"stage": "③", "tier": "right", "label": "阶段③ · 右侧确认",
                "text": "自动信号已满足多数，且已回踩不破前低并站上 MA60，市场底大概率成立。"}
    if auto_ok >= max(3, round(total * 0.55)):
        return {"stage": "②", "tier": "bottoming", "label": "阶段② · 二次探底/筑底",
                "text": "去杠杆与交易拥挤度正在出清，但回踩确认尚未完成，属底部区域。"}
    if POLICY_BOTTOM:
        return {"stage": "①", "tier": "pulse", "label": "阶段① · 政策底后情绪脉冲",
                "text": "政策底已现，但情绪/交易/资金指标仍未出清，反弹后大概率有回踩。"}
    return {"stage": "⓪", "tier": "decline", "label": "阶段⓪ · 杀估值/去杠杆",
            "text": "各项底部信号均未满足，调整仍在进行中。"}


def _f(v, nd=2, suffix=""):
    try:
        return f"{float(v):.{nd}f}{suffix}"
    except Exception:
        return "—"


def _p(v, nd=2):
    try:
        return f"{float(v):+.{nd}f}%"
    except Exception:
        return "—"


def build_narrative(b, prev=None, market=None):
    """根据当日量价/情绪/杠杆/持仓与上次快照，生成可执行的动态判断。"""
    market = market or {}
    idx = {x.get("code"): x for x in (b.get("indices") or [])}
    sh = idx.get("sh000001") or {}
    cyb = idx.get("sz399006") or {}
    kc = idx.get("sh000688") or {}
    crowd = b.get("crowd") or {}
    margin = b.get("margin") or {}
    hold = b.get("holdings") or {}
    sig = b.get("signals") or {}
    stage = b.get("stage") or {}
    td = b.get("trade_date") or ""

    series = b.get("series") or {}
    dates = series.get("dates") or []
    sh_vals = (series.get("sh") or {}).get("values") or []
    close = sh.get("close")
    ma20, ma60 = sh.get("ma20"), sh.get("ma60")
    low, low_date = sh.get("lo"), sh.get("lo_date")
    above20 = bool(sh.get("above_ma20"))
    above60 = bool(sh.get("above_ma60") and cyb.get("above_ma60"))
    to_ma60 = ((ma60 / close - 1) * 100) if close and ma60 else None
    hi20 = max(sh_vals[-20:]) if len(sh_vals) >= 20 else sh.get("hi")
    r5 = ((close / sh_vals[-6] - 1) * 100) if close and len(sh_vals) >= 6 else None

    # 当日成交额/涨停：优先用东财当日快照，其次拥挤度文件
    m_zt = market.get("zt") if market.get("date") == td else None
    m_tv = market.get("total_tv") if market.get("date") == td else None
    zt = m_zt if m_zt is not None else crowd.get("n_zt")
    tv = m_tv if m_tv is not None else (crowd.get("total_tv") if crowd.get("date") == td else None)
    zt_fresh = m_zt is not None
    tv_fresh = m_tv is not None or (tv is not None and crowd.get("date") == td)
    crowd_fresh = crowd.get("date") == td
    score, tier = crowd.get("score"), crowd.get("tier")
    turn_pct3, amt_pct3 = crowd.get("turn_pct3"), crowd.get("amt_pct3")
    ratio, rzyezb = margin.get("ratio"), margin.get("rzyezb")
    ratio_chg20 = margin.get("ratio_chg20")
    bal_chg5 = margin.get("bal_chg5")
    hold_chg = hold.get("chg_w")

    # 政策底以来的交易日数
    policy_mmdd = POLICY_DATE[5:]
    days_after = len([d for d in dates if d > policy_mmdd]) if dates else 0
    policy_close = None
    if policy_mmdd in dates and sh_vals:
        try:
            policy_close = sh_vals[dates.index(policy_mmdd)]
        except Exception:
            policy_close = None

    broken = bool(close and low and close < low * 1.002)
    overheat = bool((zt is not None and zt >= 300) or (score is not None and score >= 85))
    cold = bool(zt is not None and zt < 80)

    # 立场
    if broken:
        stance_tier, stance = "defensive", "防御：跌破政策底低点"
    elif stage.get("stage") == "③":
        stance_tier, stance = "positive", "积极：右侧确认"
    elif above60:
        stance_tier, stance = "positive", "中性偏积极：趋势修复"
    elif above20 and policy_close and close >= policy_close:
        stance_tier, stance = "positive", "中性偏积极：持有不追高"
    elif above20:
        stance_tier, stance = "neutral", "中性：反弹待确认"
    else:
        stance_tier, stance = "caution", "谨慎：修复未成立"

    phase = (f"政策底后第 {days_after} 个交易日" if days_after > 0
             else ("政策底当日" if td == POLICY_DATE else "政策底前"))
    if broken:
        headline = (f"跌破政策底低点 {_f(low, 0)}：阶段回退，优先防守。"
                    f"反抽 {_f(ma20, 0)} 附近减仓，等重新站回再谈进攻。")
    elif stage.get("stage") == "③":
        headline = (f"{phase}：上证 {_f(close, 0)}，已站上 MA60 {_f(ma60, 0)}，"
                    f"右侧确认；回踩 MA20 {_f(ma20, 0)} 不破即可加仓。")
    else:
        bits = [f"{phase}：上证 {_f(close, 0)}（{_p(sh.get('pct'))}）",
                f"{'站上' if above20 else '未站上'} MA20 {_f(ma20, 0)}",
                f"距 MA60 还需 {_p(to_ma60, 1)}",
                f"成交 {_f((tv / 10000) if tv else None, 2)} 万亿",
                f"涨停 {zt if zt is not None else '—'} 家"]
        tail = "情绪偏热，防冲高分歧；" if overheat else ("情绪偏冷，等修复；" if cold else "")
        if low:
            tail += f"失守 {_f(low, 0)} 则阶段回退。"
        headline = " · ".join(bits) + "。" + tail

    # 判断依据
    summary = []
    summary.append(
        f"技术：上证收 {_f(close, 0)}，{'站上' if above20 else '低于'} MA20 {_f(ma20, 0)}；"
        f"距 MA60 {_f(ma60, 0)} 还差 {_p(to_ma60, 1)}；创业板 {_f(cyb.get('close'), 0)}"
        f"（{'站上' if cyb.get('above_ma20') else '低于'} MA20 {_f(cyb.get('ma20'), 0)}）；"
        f"科创50 当日 {_p(kc.get('pct'))}。")
    summary.append(
        f"情绪：涨停 {zt if zt is not None else '—'} 家、拥挤度 {score if score is not None else '—'}"
        f"（{tier or '—'}），换手 3 年分位 {turn_pct3 if turn_pct3 is not None else '—'}%、"
        f"成交额分位 {amt_pct3 if amt_pct3 is not None else '—'}%；"
        + ("情绪偏热，次日分歧概率高。" if overheat else ("情绪偏冷，修复基础不牢。" if cold else "情绪中性，未过热。"))
        + ("" if crowd_fresh else f"（拥挤度截至 {crowd.get('date') or '—'}，已滞后）"))
    summary.append(
        f"杠杆：两融担保 {ratio if ratio is not None else '—'}%、融资占比 {rzyezb if rzyezb is not None else '—'}%；"
        f"担保比例 20 日变化 {_f(ratio_chg20, 1, 'pct') if ratio_chg20 is not None else '—'}，"
        f"融资余额 5 日 {_f(bal_chg5, 1, ' 亿') if bal_chg5 is not None else '—'}；"
        + ("杠杆快速回升，情绪修复但脆弱。" if (ratio_chg20 or 0) > 3 else "杠杆仍在低位/回落，出清未完成。"))
    themes = hold.get("themes") or []
    top = themes[0] if themes else {}
    tech_w = sum(t.get("weight") or 0 for t in themes
                 if any(k in (t.get("sector") or "") for k in ("半导体", "算力", "光模块", "工业软件", "智能硬件")))
    summary.append(
        f"持仓：组合 {hold.get('count') or 0} 只、当日 {_p(hold_chg)}；"
        f"最大主题 {top.get('sector') or '—'} 权重 {_f(top.get('weight'), 1)}%，"
        f"科技/成长合计约 {_f(tech_w, 1)}%；"
        + ("与本轮修复主线同向，弹性大。" if tech_w >= 40 else "主线暴露有限。"))

    # 相对上次刷新的变化
    changes = []
    if prev and isinstance(prev, dict):
        ptd = prev.get("trade_date") or "—"
        pg = prev.get("generated_at") or "—"
        pid = {x.get("code"): x for x in (prev.get("indices") or [])}
        psh = (pid.get("sh000001") or {}).get("close")
        if close and psh:
            ch = (close / psh - 1) * 100
            if abs(ch) >= 0.01:
                changes.append(f"上证 {_f(psh, 0)} → {_f(close, 0)}（{_p(ch)}）")
        pst = (prev.get("stage") or {}).get("label")
        if pst and pst != stage.get("label"):
            changes.append(f"阶段：{pst} → {stage.get('label')}")
        psig = prev.get("signals") or {}
        if psig.get("auto_ok") is not None and psig.get("auto_ok") != sig.get("auto_ok"):
            changes.append(f"自动信号：{psig.get('auto_ok')}/{psig.get('auto_total')} → {sig.get('auto_ok')}/{sig.get('auto_total')}")
        pc = prev.get("crowd") or {}
        if pc.get("score") is not None and score is not None and pc.get("score") != score:
            changes.append(f"拥挤度：{pc.get('score')} → {score}（{_f(score - pc.get('score'), 1)}）")
        pz = pc.get("n_zt")
        if pz is not None and zt is not None and pz != zt:
            changes.append(f"涨停家数：{pz} → {zt}")
        pm = prev.get("margin") or {}
        if pm.get("ratio") is not None and ratio is not None and pm.get("ratio") != ratio:
            changes.append(f"两融担保：{pm.get('ratio')}% → {ratio}%")
        header = f"对比 {ptd} 收盘（上次刷新 {pg}）"
        if ptd == td:
            header = f"同日二次刷新（{pg}）"
        changes.insert(0, header)
        if len(changes) == 1:
            changes.append("本次刷新：指数、信号与杠杆指标无显著变化（同日重复刷新）。"
                           if ptd == td else "本次刷新：阶段与核心指标未变。")
    else:
        changes.append("首次生成：无上次快照可比。")

    # 关键价位
    levels = []
    if ma20:
        levels.append({"name": "第一支撑", "value": _f(ma20, 0), "kind": "support",
                       "note": "MA20；回踩缩量不破则修复延续"})
    if policy_close:
        levels.append({"name": "政策底收盘", "value": _f(policy_close, 0), "kind": "support",
                       "note": f"{POLICY_DATE} 收盘；跌破则政策底失效"})
    if low:
        levels.append({"name": "关键低点", "value": _f(low, 0), "kind": "invalidation",
                       "note": f"{low_date} 低点；失守则阶段回退、降仓"})
    if hi20:
        levels.append({"name": "近20日高点", "value": _f(hi20, 0), "kind": "resistance",
                       "note": "突破需放量；否则仍是区间反弹"})
    if ma60:
        levels.append({"name": "右侧确认", "value": _f(ma60, 0), "kind": "resistance",
                       "note": "上证 MA60；3 日站稳视为右侧"})

    # 情景概率（随行情调整）
    base, bear, bull = 50, 30, 20
    if above20:
        base += 5; bear -= 5
    if tv and tv >= 18000:
        base += 3; bull += 2; bear -= 5
    if overheat:
        bear += 8; base -= 5; bull -= 3
    if above60:
        bull += 10; base -= 5; bear -= 5
    if broken:
        bear += 30; base -= 20; bull -= 10
    base = max(15, min(60, base)); bear = max(10, min(60, bear)); bull = max(10, min(50, bull))
    total_p = base + bear + bull
    base = round(base * 100 / total_p); bear = round(bear * 100 / total_p); bull = 100 - base - bear
    scenarios = [
        {"key": "A", "name": "基准：震荡修复", "prob": base, "tone": "base",
         "trigger": f"回踩 {_f(ma20, 0)}—{_f(policy_close, 0)} 缩量不破，成交维持 1.8 万亿上下",
         "path": f"震荡消化后挑战 MA60 {_f(ma60, 0)}；阶段①→②",
         "action": "6—7 成仓，回踩分批；不追 20cm 涨停"},
        {"key": "B", "name": "悲观：二次探底", "prob": bear, "tone": "bad",
         "trigger": f"跌破 {_f(low, 0)} 且放量，或美债/外部再冲击",
         "path": "阶段回退①→⓪，二次探底",
         "action": "降至 4—5 成，保留现金，等新冰点"},
        {"key": "C", "name": "强势：放量突破", "prob": bull, "tone": "good",
         "trigger": f"放量站上 MA60 {_f(ma60, 0)}（3 日不破）+ 成交≥2 万亿",
         "path": "右侧确认，阶段②→③",
         "action": "加至 7—8 成，优先半导体/券商；回踩 MA20 加"},
    ]
    if stage.get("stage") == "③":
        scenarios[0]["trigger"] = f"回踩 MA60 {_f(ma60, 0)} 不破"
        scenarios[0]["path"] = "右侧延续，持有为主"
    if broken:
        scenarios[0]["trigger"] = f"反抽 {_f(ma20, 0)} 不过"
        scenarios[0]["path"] = "弱势反抽后再探底"

    # 跟踪清单
    watch = [
        {"k": "上证 MA60", "v": _f(ma60, 0), "rule": f"还需 {_p(to_ma60, 1)}；3 日站稳=右侧"},
        {"k": "11/25 低点", "v": _f(low, 0), "rule": "失守=阶段回退，先降仓"},
        {"k": "全A成交额", "v": (f"{_f(tv / 10000, 2)} 万亿" if tv else "—"), "rule": "<1.5 万亿缩量，>2.2 万亿过热"},
        {"k": "涨停家数", "v": (f"{zt} 家" if zt is not None else "—"), "rule": "<80 退潮，>300 过热"},
        {"k": "两融担保", "v": (f"{ratio}%" if ratio is not None else "—"), "rule": "<240% 出清，>260% 警戒"},
        {"k": "拥挤度", "v": (f"{score}（{tier}）" if score is not None else "—"), "rule": ">85 高位，防冲高回落"},
    ]

    # 仓位建议
    if broken:
        pos = "降至 4—5 成，优先保留宽基与低拥挤品种；反抽不站回政策底收盘前不加仓。"
    elif stage.get("stage") == "③":
        pos = "7—8 成；回踩 MA20/MA60 不破加仓，优先半导体设备、券商与宽基。"
    elif stage.get("stage") == "②":
        pos = "6—7 成；回踩缩量分批，突破 MA60 前不追高。"
    else:
        pos = (f"6—7 成，不追高；回踩 {_f(ma20, 0)} 缩量可加至 7—8 成，"
               f"跌破 {_f(low, 0)} 降至 4—5 成。")
    if hold.get("count"):
        pos += f" 当前组合 {hold.get('count')} 只、科技/成长约 {_f(tech_w, 1)}%，回撤时优先减高浮亏、高拥挤弹性仓。"

    # 数据新鲜度
    freshness = {
        "market": (f"{td} {market.get('source') or '东财'} 成交额/涨停" if (zt_fresh or tv_fresh)
                   else f"成交额/涨停截至 {crowd.get('date') or '—'}（滞后）"),
        "crowd": f"{crowd.get('date') or '—'}（{'当日' if crowd_fresh else '滞后'}）",
        "margin": f"{margin.get('bal_date') or '—'}（两融 T-1 正常）",
        "holdings": hold.get("snapshot_at") or "—",
        "series": f"{td} 收盘",
    }

    # 阶段说明动态化
    if broken:
        stage["text"] = (f"上证跌破政策底低点 {_f(low, 0)}，阶段回退；"
                         f"在重新站上 {_f(ma20, 0)} 前以防守为主。")
    elif stage.get("stage") == "③":
        stage["text"] = f"已站上 MA60 {_f(ma60, 0)} 且自动信号达标，右侧确认，回踩加仓。"
    elif stage.get("stage") == "②":
        stage["text"] = (f"自动信号 {sig.get('auto_ok')}/{sig.get('auto_total')}，"
                         f"回踩未破 {_f(low, 0)}，处筑底区；等放量站上 {_f(ma60, 0)} 确认。")
    elif POLICY_BOTTOM:
        stage["text"] = (f"{phase}，上证 {_f(close, 0)}、{'站上' if above20 else '未站上'} MA20，"
                         f"距 MA60 {_p(to_ma60, 1)}；自动信号 {sig.get('auto_ok')}/{sig.get('auto_total')}，"
                         f"{'情绪偏热，反弹后仍需回踩确认' if overheat else '情绪未过热，修复待量能确认'}。")

    return {
        "headline": headline, "stance": stance, "stance_tier": stance_tier,
        "summary": summary, "changes": changes, "levels": levels,
        "scenarios": scenarios, "watch": watch, "position": pos,
        "freshness": freshness, "phase": phase, "policy_days": days_after,
        "key_levels": {"support": ma20, "low": low, "resistance": ma60,
                       "hi20": hi20, "policy_close": policy_close},
    }


def sync_html(payload):
    """把最新 payload 写回报告内嵌 seed，保证直接打开 HTML 也是当日数据。"""
    try:
        if not HTML.exists():
            return False
        h = HTML.read_text(encoding="utf-8")
        seed = json.dumps(payload, ensure_ascii=False)
        new, n = re.subn(r'(<script id="seed" type="application/json">).*?(</script>)',
                         lambda m: m.group(1) + seed + m.group(2), h, count=1, flags=re.S)
        if n:
            HTML.write_text(new, encoding="utf-8")
            return True
    except Exception as e:
        log(f"  ! 报告同步失败：{e}")
    return False


# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--no-crowd-refresh", action="store_true", help="拥挤度滞后时不自动运行 crowding_daily.py")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    quiet = args.quiet
    t0 = time.time()
    log("==> 刷新底部推演数据", quiet)

    prev = {}
    try:
        prev = json.loads(DATA.read_text(encoding="utf-8"))
    except Exception:
        prev = {}

    indices, series = [], {}
    idx_map = {}
    last_day = ""
    for code, name in INDEXES:
        try:
            rows = sina_kline(code, 320, quiet)
            m = metrics(rows, name, code)
            indices.append(m)
            idx_map[code] = m
            if code in ("sh000001", "sz399006"):
                series["sh" if code == "sh000001" else "cyb"] = build_series(rows)
                if code == "sh000001":
                    series["dates"] = series["sh"]["dates"]
                    last_day = rows[-1]["day"] if rows else ""
            log(f"  · {name} {m['close']} ({m['dd']}%)", quiet)
        except Exception as e:
            log(f"  ! {name} 失败：{e}", quiet)
        time.sleep(0.45)

    trade_date = last_day or (("2026-" + series["dates"][-1]) if series.get("dates") else "")
    if not trade_date and indices:
        trade_date = max((i.get("hi_date") or "") for i in indices)
    if trade_date and not args.no_crowd_refresh:
        maybe_refresh_crowding(trade_date, quiet)

    etfs = []
    for code, name in ETFS:
        try:
            rows = sina_kline(code, 300, quiet)
            m = metrics(rows, name, code)
            etfs.append(m)
            log(f"  · {name} {m['close']} ({m['dd']}%)", quiet)
        except Exception as e:
            log(f"  ! {name} 失败：{e}", quiet)
        time.sleep(0.4)

    crowd = load_crowding(quiet)
    log(f"  拥挤度 {crowd.get('date')} 综合 {crowd.get('score')}", quiet)
    market = fetch_market_snapshot(trade_date, quiet)
    log(f"  当日快照 成交 {market.get('total_tv')} 亿 · 涨停 {market.get('zt')} 家", quiet)
    margin = fetch_margin(quiet)
    log(f"  两融 {margin.get('bal_date')} {margin.get('bal')} 亿 · 担保 {margin.get('ratio')}%", quiet)
    holdings = build_holdings(quiet)
    log(f"  持仓 {holdings.get('count')} 只 / {holdings.get('total_mv')} 元", quiet)

    sig = build_signals(idx_map, crowd, margin, holdings, market=market, trade_date=trade_date)
    stage = stage_of(sig, idx_map)

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "trade_date": trade_date,
        "indices": indices,
        "etfs": etfs,
        "series": series,
        "crowd": crowd,
        "market": market,
        "margin": margin,
        "holdings": holdings,
        "signals": sig,
        "stage": stage,
    }
    payload["narrative"] = build_narrative(payload, prev, market)
    BASE.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA)
    synced = sync_html(payload)
    log(f"==> 写出 {DATA}（{DATA.stat().st_size/1024:.1f} KB，{time.time()-t0:.1f}s）", quiet)
    log(f"    报告同步 {'完成' if synced else '跳过（HTML 不存在）'}", quiet)
    log(f"    自动信号 {sig['auto_ok']}/{sig['auto_total']} · {stage['label']}", quiet)
    log(f"    判断：{payload['narrative']['headline']}", quiet)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)
