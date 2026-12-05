#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
市场主线 · 多周复盘引擎
输出：报告/市场主线/latest.json + data_YYYY-MM-DD.json
数据源：东财 push2（优先）/ 同花顺行业+概念（东财 clist 被拦截时）+ 板块日线、
        push2ex（涨停/炸板/跌停池）、新浪/腾讯日K（个股 5/20 日涨幅）、
        push2his/腾讯快照（指数K线与成交额）。
所有文字与表格由 latest.json 当日数据生成，禁止在 HTML 模板里写死日期/数值。
"""
import html as html_mod
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
import requests

sys.stdout.reconfigure(encoding="utf-8")
HOME = Path.home()
REPORT = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform" / "报告" / "市场主线"
REPORT.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
H_EM = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}
H_SINA = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"}
EM_CLIST = "https://push2.eastmoney.com/api/qt/clist/get"
EM_HIS = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
EM_POOL = "https://push2ex.eastmoney.com/{}"
SINA_KLINE = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
ADVICE_PATH = REPORT / "advice_history.json"
AMT_SOURCE = "东财 push2his 成交额"  # 实际成交额来源，写入 latest.json/data 的 sources


def log(*args):
    print(*args, flush=True)


# 国内数据源一律直连；Windows 系统代理常开，trust_env=False 才能真正绕开代理
_SESSION = requests.Session()
_SESSION.trust_env = False
_SESSION.proxies = {}


def jget(url, params, headers=H_EM, tries=3, timeout=18):
    last = None
    for i in range(tries):
        try:
            r = _SESSION.get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r.json()
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    raise last


def nf(x, d=None):
    try:
        return float(x)
    except Exception:
        return d


# ---------------- 指数 ----------------
INDEXES = [
    ("sh000001", "上证指数"), ("sz399001", "深证成指"), ("sz399006", "创业板指"),
    ("sh000688", "科创50"), ("sh000016", "上证50"), ("sh000905", "中证500"),
    ("sh000852", "中证1000"), ("sz399303", "国证2000"),
]


def index_klines():
    out = {}
    for sym, name in INDEXES:
        try:
            arr = jget(SINA_KLINE, {"symbol": sym, "scale": 240, "ma": "no", "datalen": 140},
                       H_SINA, tries=2, timeout=15)
            bars = []
            for x in arr or []:
                c = nf(x.get("close")); o = nf(x.get("open")); h = nf(x.get("high")); lo = nf(x.get("low"))
                if None in (c, o, h, lo):
                    continue
                bars.append({"d": x.get("day"), "o": o, "h": h, "l": lo, "c": c})
            if bars:
                out[name] = {"sym": sym, "bars": bars}
        except Exception as e:
            log(f"[idx] {name} {e}")
    return out


def em_index_amount(trade_day=None):
    """上证+深证成交额（亿元）日序列；push2his 被断时沿用缓存并用实时快照补当日。"""
    global AMT_SOURCE
    try:
        series = {}
        for secid in ("1.000001", "0.399001"):
            d = jget(EM_HIS, {"secid": secid, "klt": 101, "fqt": 1, "lmt": 60,
                              "fields1": "f1,f2,f3,f4,f5,f6",
                              "fields2": "f51,f52,f53,f54,f55,f56,f57", "end": "20500101"})
            for row in (d.get("data") or {}).get("klines") or []:
                p = row.split(",")
                series[p[0]] = series.get(p[0], 0) + nf(p[6], 0) / 1e8
        if series:
            AMT_SOURCE = "东财 push2his 成交额"
            return [{"d": k, "amt": round(v, 0)} for k, v in sorted(series.items())]
        raise RuntimeError("empty kline")
    except Exception as e:
        log("[amt]", e)
        return amount_fallback(trade_day)


def _tencent_index_amount():
    """腾讯指数快照成交额（万元）→ 亿元：上证 + 深证。push2 被断时的兜底。"""
    r = _SESSION.get("https://qt.gtimg.cn/q=sh000001,sz399001",
                     headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=12)
    r.encoding = "gbk"
    total = 0.0
    for line in r.text.split(";"):
        if "=" not in line:
            continue
        f = line.split("=")[1].strip('"').split("~")
        if len(f) > 37:
            total += (nf(f[37], 0) or 0) / 1e4
    return total


def amount_fallback(trade_day=None):
    """东财历史K线不可用（本机常见）：沿用上一份 latest.json 的成交额序列，
    再用 push2 / 腾讯快照补最新交易日，保证报告仍有 avg5/avg20。"""
    global AMT_SOURCE
    prev = []
    try:
        old = json.loads((REPORT / "latest.json").read_text(encoding="utf-8"))
        prev = [dict(x) for x in ((old.get("amount") or {}).get("series") or [])
                if x.get("d") and x.get("amt") is not None]
    except Exception:
        prev = []
    day = trade_day or datetime.now().strftime("%Y-%m-%d")
    total = 0.0
    src = "缓存序列（当日成交额未取到）"
    for secid in ("1.000001", "0.399001"):
        try:
            q = jget("https://push2.eastmoney.com/api/qt/stock/get",
                     {"secid": secid, "fields": "f48,f57,f58"}, tries=2, timeout=12)
            total += (nf((q.get("data") or {}).get("f48"), 0) or 0) / 1e8
        except Exception:
            continue
    if total > 0:
        src = "东财快照 + 缓存序列"
    else:
        try:
            total = _tencent_index_amount()
            if total > 0:
                src = "腾讯指数快照 + 缓存序列"
                log("[amt] 东财快照不可用，改用腾讯指数成交额")
        except Exception as e:
            log("[amt-tencent]", e)
    if total > 0:
        if prev and prev[-1]["d"] == day:
            prev[-1]["amt"] = round(total, 0)
        elif not prev or prev[-1]["d"] < day:
            prev.append({"d": day, "amt": round(total, 0)})
        log(f"[amt] 实时快照补齐 {day} 两市成交额 {total:,.0f} 亿（{src}）")
    if prev:
        log(f"[amt] 成交额序列沿用缓存，最后一日 {prev[-1]['d']}")
    AMT_SOURCE = src
    return prev[-60:]


# ---------------- 板块 ----------------
def fetch_boards(fs, label, target=600):
    rows, pn = [], 1
    while len(rows) < target:
        try:
            d = jget(EM_CLIST, {"pn": pn, "pz": 100, "po": 1, "np": 1, "fltt": 2, "invt": 2,
                                "fid": "f12", "fs": fs,
                                "fields": "f12,f14,f3,f8,f20,f104,f105,f109,f110,f128,f140"})
        except Exception as e:
            log(f"[{label}] page {pn} {e}")
            break
        data = d.get("data") or {}
        diff = data.get("diff") or []
        if not diff:
            break
        for it in diff:
            rows.append({
                "code": it.get("f12"), "name": it.get("f14"),
                "pct": nf(it.get("f3"), 0), "turn": nf(it.get("f8"), 0),
                "mcap": nf(it.get("f20"), 0) / 1e8,
                "up": it.get("f104"), "down": it.get("f105"),
                "r5": nf(it.get("f109"), 0), "r20": nf(it.get("f110"), 0),
                "lead": it.get("f128"), "lead_code": it.get("f140"),
            })
        total = data.get("total") or 0
        if len(rows) >= total:
            break
        pn += 1
        if pn > 8:
            break
    return rows


# ---------------- 个股涨幅榜 ----------------
STOCK_FS = "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23,m:0+t:81+s:2048"


def fetch_stocks(order_desc=True):
    rows, pn = [], 1
    while pn <= 3:
        try:
            d = jget(EM_CLIST, {"pn": pn, "pz": 100, "po": 1 if order_desc else 0, "np": 1,
                                "fltt": 2, "invt": 2, "fid": "f110", "fs": STOCK_FS,
                                "fields": "f12,f14,f2,f3,f8,f20,f100,f109,f110,f26"})
        except Exception as e:
            log("[stk]", e)
            break
        diff = (d.get("data") or {}).get("diff") or []
        if not diff:
            break
        for it in diff:
            rows.append({
                "code": it.get("f12"), "name": it.get("f14"),
                "price": nf(it.get("f2"), 0), "pct": nf(it.get("f3"), 0),
                "turn": nf(it.get("f8"), 0), "mcap": nf(it.get("f20"), 0) / 1e8,
                "ind": it.get("f100"), "r5": nf(it.get("f109"), 0),
                "r20": nf(it.get("f110"), 0), "ipo": it.get("f26"),
            })
        pn += 1
    return rows


# ---------------- 同花顺板块兜底（东财 clist 在本机常被断） ----------------
THS_UA = {"User-Agent": UA, "Referer": "https://q.10jqka.com.cn/"}
THS_IND_URL = "https://q.10jqka.com.cn/thshy/index/field/199112/order/desc/page/{}/"
THS_GN_URL = "https://q.10jqka.com.cn/gn/index/field/199112/order/desc/page/{}/"
THS_KLINE = "https://d.10jqka.com.cn/v6/line/bk_{}/01/last.js"


def _ths_num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return None


def _ths_kline_returns(code, pct, trade_day):
    """同花顺板块日线 → 5/20日涨幅；最后一日早于 trade_day 时用当日板块涨幅补齐。"""
    try:
        r = _SESSION.get(THS_KLINE.format(code), headers=THS_UA, timeout=15)
        if r.status_code != 200:
            return None
        txt = r.text
        j = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
        closes, last_d = [], ""
        for row in (j.get("data") or "").split(";"):
            a = row.split(",")
            if len(a) >= 5 and len(a[0]) == 8 and a[0].isdigit():
                closes.append(float(a[4]))
                last_d = a[0]
        if len(closes) < 21:
            return None
        last_trade = (trade_day or "").replace("-", "")
        if last_trade and last_d < last_trade:
            closes.append(closes[-1] * (1 + (pct or 0) / 100))
        return (round((closes[-1] / closes[-6] - 1) * 100, 2),
                round((closes[-1] / closes[-21] - 1) * 100, 2))
    except Exception:
        return None


def fetch_ths_industry(trade_day=None):
    rows, seen = [], set()
    for page in (1, 2, 3):
        try:
            r = _SESSION.get(THS_IND_URL.format(page), headers=THS_UA, timeout=20)
            r.encoding = "gbk"
            t = r.text
        except Exception as e:
            log(f"[ths] page {page} {e}")
            break
        got = 0
        for m in re.finditer(
                r"<tr>\s*<td>(\d+)</td>\s*<td><a[^>]*code/(\d{6})/[^>]*>([^<]+)</a></td>(.*?)</tr>",
                t, re.S):
            code = m.group(2)
            if code in seen:
                continue
            tds = [html_mod.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                   for x in re.findall(r"<td[^>]*>(.*?)</td>", m.group(4), re.S)]
            if len(tds) < 9:
                continue
            seen.add(code)
            got += 1
            rows.append({
                "code": code,
                "name": html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip(),
                "pct": _ths_num(tds[0]) or 0.0,
                "lead": tds[7] or None,
                "up": int(_ths_num(tds[4]) or 0),
                "down": int(_ths_num(tds[5]) or 0),
            })
        if not got:
            break
    if not rows:
        return []
    log(f"[ths] 行业板块 {len(rows)} 个，计算板块 5/20 日涨幅…")

    def one(row):
        rr = _ths_kline_returns(row["code"], row["pct"], trade_day)
        if rr is None:
            return None
        r5, r20 = rr
        return {
            "code": row["code"], "name": row["name"],
            "pct": row["pct"], "turn": None,
            "mcap": None,  # 同花顺无板块总市值 → 报告显示 “—”
            "up": row["up"], "down": row["down"],
            "r5": r5, "r20": r20,
            "lead": row["lead"], "lead_code": None,
        }

    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for x in ex.map(one, rows):
            if x:
                out.append(x)
    log(f"[ths] 可计算日线 {len(out)}/{len(rows)} 个")
    return out


def fetch_ths_concept(trade_day=None):
    """同花顺概念板块快照（页面内嵌 gnSection JSON）+ 板块日线 → 当日/5/20日涨幅。
    东财 clist 被本机代理拦截时替代「沿用上一份报告」，保证概念榜单为最新交易日。"""
    rows, seen = {}, set()
    for page in (1, 2, 3, 4, 5):
        try:
            r = _SESSION.get(THS_GN_URL.format(page), headers=THS_UA, timeout=20)
            r.encoding = "gbk"
            m = re.search(r'id="gnSection" value=\'(.*?)\'>', r.text, re.S)
            if not m:
                break
            sec = json.loads(m.group(1))
        except Exception as e:
            log(f"[ths-gn] page {page} {e}")
            break
        new = 0
        for v in (sec or {}).values():
            code, name = v.get("platecode"), v.get("platename")
            if not code or not name or code in seen:
                continue
            seen.add(code)
            new += 1
            rows[code] = {"code": code, "name": name, "pct": _ths_num(v.get("199112")) or 0.0,
                          "mcap": None, "up": 0, "down": 0, "lead": None, "lead_code": None}
        if new == 0:
            break
    if not rows:
        return []
    log(f"[ths-gn] 概念板块 {len(rows)} 个，计算板块 5/20 日涨幅…")

    def one(row):
        rr = _ths_kline_returns(row["code"], row["pct"], trade_day)
        if rr is None:
            return None
        r5, r20 = rr
        return {**row, "turn": None, "r5": r5, "r20": r20}

    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for x in ex.map(one, rows.values()):
            if x:
                out.append(x)
    log(f"[ths-gn] 可计算日线 {len(out)}/{len(rows)} 个")
    return out


def _tencent_batch_quotes(codes):
    """腾讯批量快照：市值(亿)/换手/现价（一次请求，避免逐只抓行情）。"""
    if not codes:
        return {}
    out = {}
    for i in range(0, len(codes), 50):
        syms = ",".join(_sina_symbol(c) for c in codes[i:i + 50])
        try:
            r = _SESSION.get(f"https://qt.gtimg.cn/q={syms}", headers=THS_UA, timeout=12)
            r.encoding = "gbk"
            for line in r.text.split(";"):
                if "=" not in line:
                    continue
                body = line.split('="')[-1].strip('"')
                a = body.split("~")
                if len(a) < 46:
                    continue
                code = a[2]
                mc = nf(a[45], 0) or nf(a[44], 0)  # f45=总市值(亿)，f44=流通市值(亿)，勿再除1e8
                out[code] = {"price": nf(a[3], 0), "turn": nf(a[38], 0), "mcap": mc}
        except Exception:
            continue
    return out


def fetch_hot_stocks_fresh(pools, trade_day, limit=60):
    """用近 15 日涨停池个股 + 日K → 最新 20日/5日涨幅，替代上一份报告的快照。"""
    agg = {}
    for p in pools:
        if p.get("kind") != "ZT":
            continue
        code = str(p.get("c") or "")
        if not code:
            continue
        e = agg.setdefault(code, {"code": code, "name": p.get("n"), "ind": p.get("hybk"),
                                  "zt_times": 0, "max_lb": 1, "turn": None})
        e["zt_times"] += 1
        e["max_lb"] = max(e["max_lb"], int(p.get("lbc") or 1))
        if p.get("date") == trade_day:
            e["turn"] = round(nf(p.get("hs"), 0), 1)
    cand = sorted(agg.values(), key=lambda x: (-x["zt_times"], -x["max_lb"]))[:limit]
    if not cand:
        return []
    quotes = _tencent_batch_quotes([x["code"] for x in cand])

    def one(x):
        bars = fetch_kline_bars(_sina_symbol(x["code"]), 100)
        # ≥60 个交易日 ≈ 上市满 90 天，避免把次新/新股算进“妖股”样本
        if len(bars) < 60:
            return None
        closes = [b["c"] for b in bars]
        r5 = (closes[-1] / closes[-6] - 1) * 100
        r20 = (closes[-1] / closes[-21] - 1) * 100
        q = quotes.get(x["code"]) or {}
        return {"code": x["code"], "name": x["name"], "price": q.get("price") or closes[-1],
                "pct": round((closes[-1] / closes[-2] - 1) * 100, 2),
                "turn": x.get("turn") or q.get("turn"), "mcap": q.get("mcap"),
                "ind": x.get("ind"), "r5": round(r5, 2), "r20": round(r20, 2),
                "ipo": None, "zt_times": x["zt_times"], "max_lb": x["max_lb"]}

    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for r in ex.map(one, cand):
            if r:
                out.append(r)
    out.sort(key=lambda x: -x["r20"])
    return out


def rows_from_prev(kind):
    """东财 clist 与同花顺都不可用时的最后兜底：用上一份 latest.json 的板块/个股。"""
    try:
        old = json.loads((REPORT / "latest.json").read_text(encoding="utf-8"))
    except Exception:
        return []

    def board(r):
        return {"code": r.get("code") or "", "name": r.get("name") or "", "pct": r.get("pct") or 0,
                "turn": None, "mcap": r.get("mcap"), "up": 0, "down": 0,
                "r5": r.get("r5") or 0, "r20": r.get("r20") or 0,
                "lead": r.get("lead"), "lead_code": None}

    if kind in ("concept", "industry"):
        out, seen = [], set()
        if kind == "concept":
            groups = [old.get("concept_main") or []]
            groups += list((old.get("concept_quadrants") or {}).values())
        else:
            groups = [old.get("main_lines") or [], old.get("weak") or [],
                      old.get("new_start") or [], old.get("industry_scatter") or []]
        for rows in groups:
            for r in rows or []:
                n = r.get("name")
                if not n or n in seen:
                    continue
                seen.add(n)
                out.append(board(r))
        return out
    if kind == "stocks":
        return [{"code": s.get("code"), "name": s.get("name"), "price": s.get("price") or 0,
                 "pct": s.get("pct") or 0, "turn": s.get("turn") or 0,
                 "mcap": s.get("mcap") or 0, "ind": s.get("ind"),
                 "r5": s.get("r5") or 0, "r20": s.get("r20") or 0, "ipo": s.get("ipo")}
                for s in (old.get("hot_stocks") or []) if s.get("code")]
    return []


# ---------------- 涨停/炸板/跌停池 ----------------
def fetch_pool(kind, ymd):
    """返回 (pool, total_count)。跌停池的 pool 常为空，但 data.tc 是跌停家数。"""
    name = {"ZT": "getTopicZTPool", "ZB": "getTopicZBPool", "DT": "getTopicDTPool"}[kind]
    try:
        d = jget(EM_POOL.format(name), {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
                                        "Pageindex": 0, "pagesize": 1000, "sort": "fbt:asc",
                                        "date": ymd}, tries=2, timeout=20)
        data = (d or {}).get("data") or {}
        pool = data.get("pool") or []
        pool = pool if isinstance(pool, list) else []
        tc = data.get("tc")
        try:
            tc = int(tc)
        except Exception:
            tc = len(pool)
        return pool, tc
    except Exception:
        return [], 0


def trading_days_from(idx, n=25):
    for name, obj in idx.items():
        if name == "上证指数":
            return [b["d"] for b in obj["bars"]][-n:]
    return []


def main():
    log("拉取指数…")
    idx = index_klines()
    if not idx:
        log("[fatal] 指数失败")
        sys.exit(1)
    tdays = trading_days_from(idx, 26)
    last_day = tdays[-1] if tdays else None
    log(f"最后交易日 {last_day}，样本 {len(tdays)} 日")

    amt = em_index_amount(last_day)
    log("拉取板块与个股…")
    with ThreadPoolExecutor(max_workers=4) as ex:
        f_ind = ex.submit(fetch_boards, "m:90+t:2+f:!50", "行业", 520)
        f_con = ex.submit(fetch_boards, "m:90+t:3+f:!50", "概念", 580)
        f_stk = ex.submit(fetch_stocks, True)
        industry = f_ind.result(); concept = f_con.result(); stocks = f_stk.result()
    try:
        old_td = json.loads((REPORT / "latest.json").read_text(encoding="utf-8")).get("trade_date")
    except Exception:
        old_td = None
    degraded = []
    ind_stale = con_stale = stk_stale = False
    if not industry:
        industry = fetch_ths_industry(last_day)
        if industry:
            degraded.append("行业板块：东财 clist 不可用，改用同花顺行业 + 板块日线")
        else:
            industry = rows_from_prev("industry")
            ind_stale = bool(industry)
            if industry:
                degraded.append(f"行业板块：东财/同花顺均不可用，沿用上一份报告（{old_td}）")
    if not concept:
        concept = fetch_ths_concept(last_day)
        if concept:
            degraded.append("概念板块：东财 clist 不可用，改用同花顺概念 + 板块日线")
        else:
            concept = rows_from_prev("concept")
            con_stale = bool(concept)
            if concept:
                degraded.append(f"概念板块：东财/同花顺均不可用，沿用上一份报告（{old_td}）")
    if not stocks:
        stocks = rows_from_prev("stocks")
        stk_stale = bool(stocks)
        # 个股榜单稍后用涨停池 + 日K重建（见下方），此处仅占位
    if degraded:
        log("[degraded] " + "；".join(degraded))
    log(f"行业 {len(industry)} / 概念 {len(concept)} / 个股 {len(stocks)}")

    log("拉取涨停池…")
    pool_rows = []
    dt_counts = {}
    tasks = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for d in tdays:
            ymd = d.replace("-", "")
            for k in ("ZT", "ZB", "DT"):
                tasks.append((d, k, ex.submit(fetch_pool, k, ymd)))
        for d, k, fut in tasks:
            pool, tc = fut.result()
            if k == "DT":
                dt_counts[d] = tc
            pool_rows.extend({"date": d, "kind": k, **r} for r in (pool or []))
    log(f"池记录 {len(pool_rows)} / 跌停日度 {len(dt_counts)}")

    # 东财个股榜单不可用时：用近 15 日涨停池候选 + 最新日K 重建，不再沿用上一份报告
    if stk_stale:
        log("重建个股榜单（涨停池 + 日K）…")
        fresh = fetch_hot_stocks_fresh(pool_rows, last_day)
        if len(fresh) >= 5:
            stocks = fresh
            stk_stale = False
            degraded = [x for x in degraded if not x.startswith("个股榜单")]
            degraded.append("个股榜单：东财 clist 不可用，改用涨停池候选 + 最新日K 重建")
        else:
            degraded.append(f"个股榜单：东财 clist 不可用，沿用上一份报告（{old_td}）")

    data = build(idx, amt, industry, concept, stocks, pool_rows, tdays, last_day, dt_counts)
    data["degraded"] = degraded
    data["data_dates"] = {
        "index": last_day,
        "industry": (old_td if ind_stale else last_day),
        "concept": (old_td if con_stale else last_day),
        "stocks": (old_td if stk_stale else last_day),
        "pools": last_day,
    }
    try:
        data.update(build_advice(data))
    except Exception as e:
        log(f"[advice] {e}")
        data["advice"] = []
        data["advice_review"] = {}
        data["advice_note"] = f"建议生成失败：{e}"
    _src = []
    if industry:
        _src.append("同花顺行业" if str(industry[0].get("code", "")).startswith("88") else "东财 clist")
    if concept:
        _src.append("同花顺概念" if str(concept[0].get("code", "")).startswith("885") else "东财 clist")
    board_src = "+".join(dict.fromkeys(_src)) or "缓存"
    data["sources"] = {
        "index": "新浪", "pool": "东财 push2ex",
        "amount": AMT_SOURCE,
        "board": board_src,
    }
    out = REPORT / "latest.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (REPORT / f"data_{last_day}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    log(f"已写出 {out}")
    print_summary(data)


def build(idx, amt, industry, concept, stocks, pools, tdays, last_day, dt_counts=None):
    dt_counts = dt_counts or {}
    idx_stats = {}
    for name, obj in idx.items():
        bars = obj["bars"]
        closes = [b["c"] for b in bars]
        ma20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else None
        ma60 = sum(closes[-60:]) / 60 if len(closes) >= 60 else None
        hi20 = max(closes[-20:]); lo20 = min(closes[-20:])

        def rn(n):
            return round((bars[-1]["c"] / bars[-1 - n]["c"] - 1) * 100, 2) if len(bars) > n else 0.0
        idx_stats[name] = {
            "close": round(bars[-1]["c"], 2),
            "day": round((bars[-1]["c"] / bars[-2]["c"] - 1) * 100, 2) if len(bars) > 1 else 0,
            "r5": rn(5), "r10": rn(10), "r20": rn(20), "r60": rn(60),
            "ma20": round(ma20, 2) if ma20 else None,
            "ma60": round(ma60, 2) if ma60 else None,
            "pos20": round((bars[-1]["c"] - lo20) / (hi20 - lo20) * 100, 1) if hi20 > lo20 else None,
            "hi20": round(hi20, 2), "lo20": round(lo20, 2),
            "series": [{"d": b["d"], "c": round(b["c"], 2)} for b in bars[-65:]],
        }

    def prep(rows):
        # 同花顺兜底没有板块总市值（mcap=None），不能按 mcap>=200 过滤掉
        base = [r for r in rows if (r.get("mcap") is None or r["mcap"] >= 200) and r["name"]]
        v20 = sorted(r["r20"] for r in base)
        v5 = sorted(r["r5"] for r in base)
        med20 = v20[len(v20) // 2] if v20 else 0
        med5 = v5[len(v5) // 2] if v5 else 0
        skip = ("昨日", "今日", "百元", "低价", "次新", "ST", "融资", "转债", "同花顺")
        out = [r for r in base if not r["name"].startswith(skip)]
        return out, med5, med20

    industry, i5, i20 = prep(industry)
    concept, c5, c20 = prep(concept)

    def classify(rows, m5, m20):
        q = {"主升(双强)": [], "高位回落(20强5弱)": [], "新启动(20弱5强)": [], "弱势(双弱)": []}
        for r in rows:
            s20, s5 = r["r20"] >= m20, r["r5"] >= m5
            if s20 and s5:
                q["主升(双强)"].append(r)
            elif s20:
                q["高位回落(20强5弱)"].append(r)
            elif s5:
                q["新启动(20弱5强)"].append(r)
            else:
                q["弱势(双弱)"].append(r)
        for k, v in q.items():
            if k.startswith("弱势"):
                v.sort(key=lambda x: x["r20"] + x["r5"])
            elif k.startswith("高位"):
                v.sort(key=lambda x: x["r5"])
            else:
                v.sort(key=lambda x: -(0.55 * x["r20"] + 0.45 * x["r5"]))
        return q

    ind_q = classify(industry, i5, i20)
    con_q = classify(concept, c5, c20)

    by_date = {}
    for p in pools:
        by_date.setdefault(p["date"], {"ZT": [], "ZB": [], "DT": []})[p["kind"]].append(p)
    senti = []
    for d in tdays:
        v = by_date.get(d, {"ZT": [], "ZB": [], "DT": []})
        zt, zb, dt = v["ZT"], v["ZB"], v["DT"]
        dt_n = dt_counts.get(d, len(dt))
        senti.append({
            "date": d, "zt": len(zt), "zb": len(zb), "dt": dt_n,
            "zb_rate": round(len(zb) / (len(zt) + len(zb)) * 100, 1) if (zt or zb) else None,
            "max_lb": max([int(p.get("lbc") or 1) for p in zt], default=0),
            "avg_turn": round(sum(nf(p.get("hs"), 0) for p in zt) / len(zt), 1) if zt else None,
        })
    senti = [s for s in senti if s["zt"] or s["zb"] or s["dt"]]

    theme = {}
    for p in pools:
        if p["kind"] != "ZT":
            continue
        k = p.get("hybk") or "其他"
        t = theme.setdefault(k, {"name": k, "zt_times": 0, "stocks": set(), "max_lb": 1, "last_date": ""})
        t["zt_times"] += 1
        t["stocks"].add(p.get("c"))
        t["max_lb"] = max(t["max_lb"], int(p.get("lbc") or 1))
        t["last_date"] = max(t["last_date"], p["date"])
    themes = sorted([{**v, "stocks": len(v["stocks"])} for v in theme.values()],
                    key=lambda x: (-x["zt_times"], -x["max_lb"]))

    latest_pool = by_date.get(last_day, {"ZT": [], "ZB": [], "DT": []})["ZT"]
    ladder = {}
    for p in latest_pool:
        ladder.setdefault(int(p.get("lbc") or 1), []).append({
            "code": p.get("c"), "name": p.get("n"), "lbc": int(p.get("lbc") or 1),
            "days": (p.get("zttj") or {}).get("days"), "ind": p.get("hybk"),
            "turn": round(nf(p.get("hs"), 0), 1),
        })
    ladder = {str(k): v for k, v in sorted(ladder.items(), reverse=True)}

    cutoff = (datetime.strptime(last_day, "%Y-%m-%d") - timedelta(days=90)).strftime("%Y-%m-%d")
    lb_map = {}
    for p in pools:
        if p["kind"] != "ZT":
            continue
        e = lb_map.setdefault(p.get("c"), {"zt_times": 0, "max_lb": 1, "ind": p.get("hybk")})
        e["zt_times"] += 1
        e["max_lb"] = max(e["max_lb"], int(p.get("lbc") or 1))
    hot = []
    for s in stocks:
        nm = s["name"] or ""
        if "ST" in nm or "退" in nm:
            continue
        if s["ipo"] and str(s["ipo"])[:10] > cutoff:
            continue
        if s["r20"] < 30:
            continue
        e = lb_map.get(s["code"], {})
        hot.append({**s, "zt_times": e.get("zt_times", 0), "max_lb": e.get("max_lb", 0)})
    hot.sort(key=lambda x: -x["r20"])

    amt_series = amt[-25:] if amt else []
    amt5 = round(sum(a["amt"] for a in amt[-5:]) / max(1, len(amt[-5:])), 0) if amt else None
    amt20 = round(sum(a["amt"] for a in amt[-20:]) / max(1, len(amt[-20:])), 0) if amt else None

    turns = detect_turns(idx, senti, industry, tdays)

    def mains(rows, m5, m20, n=12):
        cand = [r for r in rows if r["r20"] >= m20 + 5 and r["r5"] >= m5]
        cand.sort(key=lambda x: -(0.6 * x["r20"] + 0.4 * x["r5"]))
        return cand[:n]

    ind_main = mains(industry, i5, i20)
    con_main = mains(concept, c5, c20)
    weak = sorted([r for r in industry if r["r20"] < i20 and r["r5"] < i5],
                  key=lambda x: (x["r20"] + x["r5"]))[:12]
    fallback = sorted([r for r in industry if r["r20"] >= i20 and r["r5"] < i5],
                      key=lambda x: x["r5"])[:10]
    newstart = sorted([r for r in industry if r["r20"] < i20 and r["r5"] >= i5 + 3],
                      key=lambda x: -x["r5"])[:10]

    # 行业全量散点（剔除元板块/小市值）
    industry_scatter = [{"name": r["name"], "r20": r["r20"], "r5": r["r5"],
                         "mcap": r["mcap"], "code": r["code"]} for r in industry]
    theme_fix = {"汽车零部": "汽车零部件", "光学光电": "光学光电子", "计算机设": "计算机设备",
                 "自动化设": "自动化设备", "通信设备": "通信设备", "半导体": "半导体",
                 "IT服务Ⅱ": "IT服务", "通用设备": "通用设备", "元件": "元件"}
    for t in themes:
        t["name"] = theme_fix.get(t["name"], t["name"])

    slim = ("code", "name", "pct", "r5", "r20", "mcap", "lead")
    return {
        "industry_scatter": industry_scatter,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "trade_date": last_day,
        "indexes": idx_stats,
        "breadth": {
            "industry_up20": sum(1 for r in industry if r["r20"] > 0), "industry_total": len(industry),
            "concept_up20": sum(1 for r in concept if r["r20"] > 0), "concept_total": len(concept),
            "hot_sample": len(stocks),
        },
        "industry_median": {"r5": round(i5, 2), "r20": round(i20, 2)},
        "concept_median": {"r5": round(c5, 2), "r20": round(c20, 2)},
        "main_lines": ind_main,
        "concept_main": con_main,
        "weak": weak,
        "fallback": fallback,
        "new_start": newstart,
        "quadrants": {k: [{kk: r[kk] for kk in slim if kk in r} for r in v[:15]] for k, v in ind_q.items()},
        "concept_quadrants": {k: [{kk: r[kk] for kk in slim if kk in r} for r in v[:15]] for k, v in con_q.items()},
        "sentiment": senti,
        "themes": themes[:25],
        "ladder": ladder,
        "hot_stocks": hot[:40],
        "turns": turns,
        "amount": {"series": amt_series, "avg5": amt5, "avg20": amt20},
    }


# ---------------- 建议与跟踪 ----------------
def _sina_symbol(code):
    code = str(code)
    if code.startswith(("6", "9")):
        return "sh" + code
    if code.startswith(("8", "4")):
        return "bj" + code
    return "sz" + code


def _bars_from_tencent(sym, n=150):
    try:
        url = "https://web.ifzq.gtimg.cn/appstock/app/kline/kline"
        d = jget(url, {"param": f"{sym},day,,,{n}"},
                 {"User-Agent": UA, "Referer": "https://gu.qq.com/"}, tries=2, timeout=15)
        rows = (((d.get("data") or {}).get(sym) or {}).get("day") or [])
        out = []
        for r in rows:
            if len(r) < 5:
                continue
            out.append({"d": r[0], "o": nf(r[1]), "c": nf(r[2]), "h": nf(r[3]), "l": nf(r[4])})
        return [b for b in out if None not in (b["o"], b["c"], b["h"], b["l"])]
    except Exception:
        return []


def _bars_from_em(sym, n=150):
    try:
        secid = ("1." if sym.startswith("sh") else "0.") + sym[2:]
        d = jget(EM_HIS, {"secid": secid, "klt": 101, "fqt": 1, "lmt": str(n),
                          "fields1": "f1,f2,f3,f4,f5,f6",
                          "fields2": "f51,f52,f53,f54,f55,f56,f57", "end": "20500101"})
        out = []
        for row in ((d.get("data") or {}).get("klines") or []):
            p = row.split(",")
            if len(p) < 6:
                continue
            out.append({"d": p[0], "o": nf(p[1]), "c": nf(p[2]), "h": nf(p[3]), "l": nf(p[4])})
        return [b for b in out if None not in (b["o"], b["c"], b["h"], b["l"])]
    except Exception:
        return []


def fetch_kline_bars(sym, n=150):
    for attempt in range(2):
        try:
            arr = jget(SINA_KLINE, {"symbol": sym, "scale": 240, "ma": "no", "datalen": str(n)},
                       H_SINA, tries=2, timeout=15)
            out = []
            for x in arr or []:
                c = nf(x.get("close")); o = nf(x.get("open")); h = nf(x.get("high")); lo = nf(x.get("low"))
                if None in (c, o, h, lo):
                    continue
                out.append({"d": x.get("day"), "o": o, "h": h, "l": lo, "c": c})
            if len(out) >= 20:
                return out
        except Exception:
            pass
        time.sleep(0.35)
    bars = _bars_from_tencent(sym, n)
    if len(bars) >= 20:
        return bars
    return _bars_from_em(sym, n)


def _tech(bars):
    if not bars or len(bars) < 20:
        return None
    closes = [b["c"] for b in bars]
    ma = lambda n: round(sum(closes[-n:]) / n, 3)
    return {"price": closes[-1], "ma5": ma(5), "ma10": ma(10), "ma20": ma(20),
            "hi20": round(max(closes[-20:]), 3), "lo20": round(min(closes[-20:]), 3)}


def load_advice_history():
    try:
        d = json.loads(ADVICE_PATH.read_text(encoding="utf-8"))
        items = d.get("items") if isinstance(d, dict) else None
        return items if isinstance(items, list) else []
    except Exception:
        return []


def save_advice_history(items):
    try:
        ADVICE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = ADVICE_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"items": items, "updated": datetime.now().strftime("%Y-%m-%d %H:%M")},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(ADVICE_PATH)
    except Exception as e:
        log("[advice] save:", e)


def _pct(v, n=1):
    try:
        return f"{float(v):+.{n}f}%"
    except Exception:
        return "—"


def _eval_advice(it, bars, bench):
    start = str(it.get("date") or "")
    after = [b for b in (bars or []) if b.get("d", "") > start]
    entry = (float(it.get("entry_low") or 0) + float(it.get("entry_high") or 0)) / 2
    if not after or entry <= 0:
        it["review"] = {"days": 0, "last_ret": 0.0, "max_ret": 0.0, "min_ret": 0.0,
                        "bench_ret": None, "excess": None, "last_date": "", "entry": round(entry, 3)}
        return
    stop = float(it.get("stop") or 0)
    t1 = float(it.get("target1") or 0)
    t2 = float(it.get("target2") or 0)
    status, hit1, hit2, stopped = "active", "", "", ""
    for b in after:
        if stop and b["l"] <= stop and not hit2:
            status = "stopped_after_t1" if hit1 else "stopped"
            stopped = b["d"]
            break
        if t2 and b["h"] >= t2:
            status, hit2 = "target2", b["d"]
            break
        if t1 and b["h"] >= t1 and not hit1:
            hit1 = b["d"]
            status = "target1_hit"
    if status == "active" and len(after) >= 20:
        status = "expired"
    last = after[-1]["c"]
    last_ret = round((last / entry - 1) * 100, 2)
    max_ret = round((max(b["h"] for b in after) / entry - 1) * 100, 2)
    min_ret = round((min(b["l"] for b in after) / entry - 1) * 100, 2)
    bench_ret = None
    try:
        b0 = [b["c"] for b in bench if b["d"] <= start]
        if b0 and bench:
            bench_ret = round((bench[-1]["c"] / b0[-1] - 1) * 100, 2)
    except Exception:
        pass
    it["status"] = status
    it["hit_date"] = hit2 or hit1 or stopped
    it["review"] = {
        "days": len(after), "entry": round(entry, 3), "last_price": last,
        "last_ret": last_ret, "max_ret": max_ret, "min_ret": min_ret,
        "bench_ret": bench_ret,
        "excess": round(last_ret - bench_ret, 2) if bench_ret is not None else None,
        "last_date": after[-1]["d"],
    }


def _advice_levels(kind, price, t):
    ma5, ma20, hi20 = t["ma5"], t["ma20"], t["hi20"]
    if kind == "妖股":
        lo, hi = price * 0.95, price * 0.99
        stop = price * 0.90
        t1, t2 = price * 1.10, price * 1.18
    elif kind == "ETF":
        lo = min(ma5 * 0.995, price * 0.985)
        hi = max(ma5 * 1.005, price * 0.995)
        stop = min(ma20 * 0.985, lo * 0.96)
        t1 = max(price * 1.06, hi20 * 1.01)
        t2 = max(price * 1.12, hi20 * 1.06)
    else:
        lo = min(ma5 * 0.99, price * 0.975)
        hi = max(ma5 * 1.005, price * 0.995)
        stop = min(ma20 * 0.98, lo * 0.94)
        t1 = max(price * 1.10, hi20 * 1.02)
        t2 = max(price * 1.18, hi20 * 1.08)
    if hi <= lo:
        hi = lo * 1.01
    stop = min(stop, lo * 0.995)
    t1 = max(t1, hi * 1.02)
    t2 = max(t2, t1 * 1.04)
    return {"entry_low": round(lo, 2), "entry_high": round(hi, 2), "stop": round(stop, 2),
            "target1": round(t1, 2), "target2": round(t2, 2)}


def _advice_candidates(data):
    out, used = [], set()
    name2code = {str(s.get("name") or ""): str(s.get("code") or "")
                 for s in (data.get("hot_stocks") or []) if s.get("name")}

    def add(kind, code, name, sector, **kw):
        if not code or code in used:
            return
        used.add(code)
        out.append({"kind": kind, "code": code, "name": name, "sector": sector, **kw})

    for r in (data.get("main_lines") or [])[:8]:
        code = str(r.get("lead_code") or "") or name2code.get(str(r.get("lead") or ""), "")
        if re.fullmatch(r"\d{6}", code) and r.get("lead"):
            add("主线", code, r.get("lead"), r.get("name"), r20=r.get("r20"), r5=r.get("r5"))
        if sum(1 for x in out if x["kind"] == "主线") >= 3:
            break
    rules = [
        (("半导体", "集成电路", "芯片", "光刻", "封测", "存储", "电子化学"), "512480", "半导体ETF"),
        (("视频媒体", "院线", "数字媒体", "文字媒体", "传媒", "文化用品", "出版", "影视"), "512980", "传媒ETF"),
        (("通信设备", "通信线缆", "光模块", "CPO"), "515880", "通信ETF"),
        (("机器人", "自动化设备", "通用设备"), "159530", "机器人ETF"),
        (("人工智能", "软件开发", "IT服务", "计算机"), "159819", "人工智能ETF"),
        (("钴", "有色金属", "小金属"), "512400", "有色金属ETF"),
        (("军工", "航空装备", "航天"), "512660", "军工ETF"),
        (("证券", "券商"), "512000", "券商ETF"),
        (("创新药", "医疗研发外包", "化学制药", "医药"), "159992", "创新药ETF"),
        (("煤炭",), "515220", "煤炭ETF"),
    ]
    etf_n = 0
    for r in (data.get("main_lines") or [])[:10]:
        sec = str(r.get("name") or "")
        for kws, code, name in rules:
            if any(k in sec for k in kws) and code not in used:
                add("ETF", code, name, sec, r20=r.get("r20"), r5=r.get("r5"))
                etf_n += 1
                break
        if etf_n >= 2:
            break
    if etf_n < 2 and "510300" not in used:
        ix = (data.get("indexes") or {}).get("上证指数") or {}
        add("ETF", "510300", "沪深300ETF", "宽基底仓", r20=ix.get("r20"), r5=ix.get("r5"))
    # 主线板块内没有领涨股代码时，用当日强势股按行业关键词补一只
    def _sector_match(sec, ind):
        if not sec or not ind:
            return False
        if sec in ind or ind in sec:
            return True
        for k in ("半导体", "元件", "光学", "通信", "IT", "计算", "软件", "传媒", "媒体",
                  "影视", "游戏", "出版", "汽车", "军工", "航空", "机器人", "自动化",
                  "有色", "钴", "煤炭", "医药", "化工", "消费", "家电"):
            if k in sec and k in ind:
                return True
        return False
    for r in (data.get("main_lines") or [])[:8]:
        if sum(1 for x in out if x["kind"] == "主线") >= 3:
            break
        sec = str(r.get("name") or "")
        pool = [s for s in (data.get("hot_stocks") or [])
                if str(s.get("code") or "") and str(s.get("code")) not in used
                and _sector_match(sec, str(s.get("ind") or ""))]
        pool.sort(key=lambda s: -(s.get("r20") or 0))
        if pool:
            s = pool[0]
            add("主线", str(s.get("code")), s.get("name"), sec,
                r20=s.get("r20"), r5=s.get("r5"))
    for s in (data.get("hot_stocks") or []):
        code = str(s.get("code") or "")
        if code in used:
            continue
        if (s.get("r20") or 0) < 50 or (s.get("zt_times") or 0) < 3 or (s.get("max_lb") or 0) < 2:
            continue
        add("妖股", code, s.get("name"), s.get("ind"), r20=s.get("r20"),
            r5=s.get("r5"), zt=s.get("zt_times"), lb=s.get("max_lb"))
        if sum(1 for x in out if x["kind"] == "妖股") >= 2:
            break
    return out


def _advice_thesis(c, t):
    """建议逻辑/仓位文案（全部来自本次数据与当前均线）。"""
    if c["kind"] == "主线":
        return (f"{c['sector']} 20日{_pct(c.get('r20'))}、5日{_pct(c.get('r5'))}，板块领涨；"
                f"回踩 MA5 {t['ma5']:g} 缩量分批，不追高", "5–8%（主线仓）")
    if c["kind"] == "ETF":
        return (f"{c['sector']} 对应 ETF，分散个股风险；回踩 MA5 {t['ma5']:g} 分批",
                "10–15%（替代个股）")
    return (f"20日{_pct(c.get('r20'))}，涨停{c.get('zt')}次/最高{c.get('lb')}板；"
            f"纯情绪博弈，仓位≤2%，不追高", "≤2%（纯情绪）")


def _revalidate_thesis(it, t, r20, r5):
    """当日建议已移出候选时，按最新收盘行情复核文案。"""
    kind, sec = it.get("kind"), it.get("sector") or ""
    if kind == "主线":
        return (f"{sec} 最新收盘复核：20日{_pct(r20)}、5日{_pct(r5)}；"
                f"回踩 MA5 {t['ma5']:g} 缩量分批，不追高")
    if kind == "ETF":
        return f"{sec} 对应 ETF，最新收盘复核；回踩 MA5 {t['ma5']:g} 分批"
    return f"最新收盘复核：20日{_pct(r20)}；纯情绪博弈，仓位≤2%，不追高"


def build_advice(data):
    """加载历史建议→按最新行情校验→生成/刷新当日建议→保存台账。"""
    today = str(data.get("trade_date") or "")
    history = load_advice_history()
    cands = _advice_candidates(data)
    active = [it for it in history if it.get("status") in ("active", "target1_hit")]
    fetch_codes = {x["code"] for x in cands} | {str(it.get("code")) for it in active}
    fetch_codes = {c for c in fetch_codes if re.fullmatch(r"\d{6}", c)}
    klines, bench = {}, []
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(fetch_kline_bars, _sina_symbol(c)): c for c in fetch_codes}
        fb = ex.submit(fetch_kline_bars, "sh000001")
        for f, c in futs.items():
            klines[c] = f.result() or []
        bench = fb.result() or []
    for it in active:
        bars = klines.get(str(it.get("code")))
        if bars:
            _eval_advice(it, bars, bench)
    by_id = {it.get("id"): it for it in history if it.get("id")}
    current = [it for it in history if it.get("date") == today]
    counts = {}
    for it in current:
        counts[it.get("kind")] = counts.get(it.get("kind"), 0) + 1
    limits = {"主线": 3, "ETF": 2, "妖股": 2}
    new_items, refreshed = [], 0
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    cand_ids = set()
    for c in cands:
        bars = klines.get(c["code"]) or []
        t = _tech(bars)
        if not t:
            continue
        levels = _advice_levels(c["kind"], t["price"], t)
        thesis, pos = _advice_thesis(c, t)
        iid = f"{today}|{c['kind']}|{c['code']}"
        cand_ids.add(iid)
        old = by_id.get(iid)
        if old is not None:
            # 同日重跑：盘中生成、尚无后续交易日验证的建议按最新行情刷新
            rv = old.get("review") or {}
            if not rv.get("days"):
                old.update({**levels, "thesis": thesis, "position": pos,
                            "created_price": round(t["price"], 2), "updated_at": now_str,
                            "in_candidates": True})
                if isinstance(old.get("review"), dict):
                    old["review"]["entry"] = round((levels["entry_low"] + levels["entry_high"]) / 2, 3)
                refreshed += 1
            continue
        if counts.get(c["kind"], 0) >= limits.get(c["kind"], 3):
            continue
        item = {
            "id": iid, "date": today, "kind": c["kind"], "code": c["code"],
            "name": c["name"], "sector": c.get("sector") or "",
            **levels, "position": pos, "thesis": thesis,
            "conditions": "回踩区间缩量分批；跌破止损离场；目标1减半/目标2清仓；单日大涨>7%不追",
            "created_price": round(t["price"], 2), "status": "active",
            "created_at": now_str, "review": None, "in_candidates": True,
        }
        new_items.append(item)
        history.append(item)
        current.append(item)
        counts[item["kind"]] = counts.get(item["kind"], 0) + 1
    if refreshed:
        log(f"[advice] 按最新行情刷新当日建议 {refreshed} 条")

    # 同日已移出候选的建议也要按最新收盘复核，避免报告继续引用盘中旧数值
    revalidated = 0
    for it in current:
        if it.get("id") in cand_ids:
            continue
        rv = it.get("review") or {}
        if rv.get("days"):
            continue
        bars = klines.get(str(it.get("code"))) or []
        t = _tech(bars)
        if not t:
            continue
        closes = [b["c"] for b in bars]
        r20 = (closes[-1] / closes[-21] - 1) * 100 if len(closes) >= 21 else None
        r5 = (closes[-1] / closes[-6] - 1) * 100 if len(closes) >= 6 else None
        levels = _advice_levels(it.get("kind"), t["price"], t)
        it.update({**levels, "created_price": round(t["price"], 2),
                   "thesis": _revalidate_thesis(it, t, r20, r5),
                   "position": "仅跟踪（不新开仓）",
                   "updated_at": now_str, "in_candidates": False})
        if isinstance(it.get("review"), dict):
            it["review"]["entry"] = round((levels["entry_low"] + levels["entry_high"]) / 2, 3)
        revalidated += 1
    if revalidated:
        log(f"[advice] 同日建议按最新行情复核（已移出候选）{revalidated} 条")
    history = history[-500:]
    save_advice_history(history)
    reviewed = [it for it in history if isinstance(it.get("review"), dict)]
    active_now = [it for it in reviewed if it.get("status") in ("active", "target1_hit")]
    closed = [it for it in reviewed if it.get("status") in ("target2", "stopped", "stopped_after_t1", "expired")]
    hit = [it for it in reviewed if it.get("status") in ("target1_hit", "target2")]
    stopped = [it for it in reviewed if it.get("status") in ("stopped", "stopped_after_t1")]
    rets = [x["review"].get("last_ret") for x in reviewed if x["review"].get("last_ret") is not None]
    excs = [x["review"].get("excess") for x in reviewed if x["review"].get("excess") is not None]
    summary = {
        "n": len(reviewed), "active": len(active_now), "closed": len(closed),
        "hit": len(hit), "hit_rate": round(len(hit) / len(reviewed) * 100, 1) if reviewed else None,
        "stopped": len(stopped), "stop_rate": round(len(stopped) / len(reviewed) * 100, 1) if reviewed else None,
        "win_rate": round(sum(1 for x in rets if x > 0) / len(rets) * 100, 1) if rets else None,
        "avg_ret": round(sum(rets) / len(rets), 2) if rets else None,
        "avg_excess": round(sum(excs) / len(excs), 2) if excs else None,
    }
    review_items = sorted(active_now, key=lambda x: x.get("date", ""), reverse=True)
    review_items += sorted(closed, key=lambda x: x.get("date", ""), reverse=True)[:10]
    return {
        "advice": current,
        "advice_review": {"summary": summary, "items": review_items[:20]},
        "advice_note": ("数据源降级时建议仅作参考，优先核对行情；妖股高波动，严格小仓。"
                        if data.get("degraded") else ""),
    }


def detect_turns(idx, senti, industry, tdays):
    turns = []
    sh = idx.get("上证指数")
    if sh:
        bars = sh["bars"]
        closes = [b["c"] for b in bars]
        for i in range(max(1, len(bars) - 25), len(bars)):
            chg = (bars[i]["c"] / bars[i - 1]["c"] - 1) * 100
            if abs(chg) >= 2.0:
                turns.append({"date": bars[i]["d"], "type": "指数异动",
                              "text": f"上证 {chg:+.2f}%（{bars[i - 1]['c']:.0f}→{bars[i]['c']:.0f}）",
                              "strength": round(abs(chg), 1)})
        for i in range(max(20, len(bars) - 12), len(bars)):
            if closes[i] == min(closes[i - 20:i + 1]):
                turns.append({"date": bars[i]["d"], "type": "20日新低",
                              "text": f"创20日新低 {closes[i]:.0f}", "strength": 1.5})
        # 底部反转日：新低后放量大涨
        for i in range(max(21, len(bars) - 10), len(bars)):
            if closes[i] > closes[i - 1] * 1.02 and closes[i - 1] == min(closes[i - 21:i]):
                turns.append({"date": bars[i]["d"], "type": "反转日",
                              "text": f"探底后 {closes[i] / closes[i - 1] - 1:+.2%} 放量反包（前日为新低）",
                              "strength": 3.0})
    if senti:
        mx = max(senti, key=lambda x: x["zt"])
        mn = min(senti, key=lambda x: x["zt"])
        turns.append({"date": mx["date"], "type": "情绪高点",
                      "text": f"涨停 {mx['zt']} 家、炸板率 {mx['zb_rate']}%、最高 {mx['max_lb']} 板",
                      "strength": 2})
        turns.append({"date": mn["date"], "type": "情绪低点",
                      "text": f"涨停仅 {mn['zt']} 家、跌停 {mn['dt']} 家", "strength": 1.2})
        for i in range(1, len(senti)):
            a, b = senti[i - 1], senti[i]
            if a["zb_rate"] is not None and b["zb_rate"] is not None and b["zb_rate"] - a["zb_rate"] >= 20 and b["zt"] < a["zt"]:
                turns.append({"date": b["date"], "type": "情绪转弱",
                              "text": f"炸板率 {a['zb_rate']}%→{b['zb_rate']}%，涨停 {a['zt']}→{b['zt']} 家",
                              "strength": 2})
    top20 = [r["code"] for r in sorted(industry, key=lambda x: -x["r20"])[:15]]
    top5 = [r["code"] for r in sorted(industry, key=lambda x: -x["r5"])[:15]]
    overlap = len(set(top20) & set(top5))
    if overlap <= 4 and tdays:
        turns.append({"date": tdays[-1], "type": "主线切换",
                      "text": f"20日与5日涨幅前15板块仅 {overlap} 只重合，轮动加快", "strength": 1.8})
    turns.sort(key=lambda x: (x["date"], -x["strength"]))
    return turns


def print_summary(d):
    print("\n=== 指数 ===")
    for k, v in d["indexes"].items():
        print(f"{k}: {v['close']} 当日{v['day']:+.2f}% 5日{v['r5']:+.2f}% 20日{v['r20']:+.2f}% 60日{v['r60']:+.2f}%")
    print("\n=== 行业主线 ===")
    for r in d["main_lines"][:10]:
        mcap = f"{r['mcap']:.0f}亿" if r.get("mcap") is not None else "市值—"
        print(f"{r['name']}: 20日{r['r20']:+.1f}% 5日{r['r5']:+.1f}% {mcap} 领涨{r.get('lead') or '—'}")
    print("\n=== 概念主线 ===")
    for r in d["concept_main"][:10]:
        print(f"{r['name']}: 20日{r['r20']:+.1f}% 5日{r['r5']:+.1f}%")
    print("\n=== 弱势 ===")
    for r in d["weak"][:10]:
        print(f"{r['name']}: 20日{r['r20']:+.1f}% 5日{r['r5']:+.1f}%")
    print("\n=== 新启动 ===")
    for r in d["new_start"][:8]:
        print(f"{r['name']}: 5日{r['r5']:+.1f}% 20日{r['r20']:+.1f}%")
    print("\n=== 情绪 ===")
    for s in d["sentiment"]:
        print(s)
    print("\n=== 题材 ===")
    for t in d["themes"][:12]:
        print(t)
    print("\n=== 妖股 ===")
    for s in d["hot_stocks"][:15]:
        print(f"{s['name']}({s['code']}) 20日{s['r20']:+.0f}% 5日{s['r5']:+.0f}% 涨停{s['zt_times']}次 最高{s['max_lb']}板 {s['ind']}")
    print("\n=== 转折点 ===")
    for t in d["turns"]:
        print(t)
    print("\n=== 成交额 ===", d["amount"]["avg5"], d["amount"]["avg20"])


if __name__ == "__main__":
    main()
    # 一键任务：数据落盘后自动生成 HTML（--no-report 可跳过）
    if "--no-report" not in sys.argv:
        try:
            import subprocess
            gen = Path(__file__).with_name("market_pulse_report.py")
            if gen.exists():
                subprocess.run([sys.executable, str(gen)], check=False)
        except Exception as e:
            print("[report]", e)
