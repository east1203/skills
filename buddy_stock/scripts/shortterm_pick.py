#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
短线捕捉 · 盘后全市场短线选股引擎

数据源（已实测可用，均直连禁用代理）：
  全市场快照  : 新浪 Market_Center.getHQNodeData（node=hs_a，GBK）
  日K         : 新浪 CN_MarketData.getKLineData（指数/个股，最多 120 日）
  涨停/炸板/跌停: 东财 push2ex getTopicZTPool / getTopicZBPool / getTopicDTPool
  实时标记     : 由 server.py 用腾讯行情完成（本脚本不负责）

输出：
  报告/短线捕捉/data/runs/YYYY-MM-DD.json   当日建议（YYYY-MM-DD = 筛选所用交易日）
  报告/短线捕捉/data/state.json             runs 索引（保留 fills/settings，由服务端维护）

用法：
  py shortterm_pick.py --capital 100000 --max-pos 3 --per-max 0.35
  py shortterm_pick.py --date 2026-11-24 --dry-run
"""
import argparse
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path

try:
    import requests
except Exception as e:  # pragma: no cover
    print("[fatal] requests 未安装:", e)
    sys.exit(1)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HOME = Path.home()
REPORT_ROOT = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform" / "报告"
BASE = REPORT_ROOT / "短线捕捉"
DATA_DIR = BASE / "data"
RUNS_DIR = DATA_DIR / "runs"
STATE_PATH = DATA_DIR / "state.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
SINA_HEADERS = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"}
EM_HEADERS = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}

SINA_LIST = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
SINA_KLINE = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
EM_POOL = "https://push2ex.eastmoney.com/{}"

PRESCREEN_N = 150
MIN_AMOUNT_YI = 2.0
MIN_TURN, MAX_TURN = 2.0, 30.0
MIN_FLOAT_MCAP_YI, MAX_FLOAT_MCAP_YI = 30.0, 800.0
MIN_PRICE = 2.0
SCORE_PASS = 70.0


# ------------------------------------------------------------------ utils
def log(msg):
    print(msg, flush=True)


def http_get(url, params=None, headers=None, encoding="utf-8", tries=3, timeout=18):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=headers or SINA_HEADERS,
                             timeout=timeout, proxies=NO_PROXY)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            raw = r.content
            text = raw.decode(encoding, errors="replace")
            return text
        except Exception as e:
            last = e
            time.sleep(0.4 + i * 0.5)
    raise last


def get_json(url, params, headers=None, encoding="utf-8", tries=3, timeout=18):
    txt = http_get(url, params, headers, encoding, tries, timeout)
    txt = txt.strip()
    if not txt or txt == "null":
        return None
    return json.loads(txt)


def nfloat(v, default=None):
    try:
        if v in ("", "-", None):
            return default
        x = float(v)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def read_json(path):
    try:
        if Path(path).exists():
            return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def sina_symbol(code):
    code = str(code)
    if code.startswith(("6", "9")):
        return "sh" + code
    if code.startswith(("8", "4", "92")):
        return "bj" + code
    return "sz" + code


def limit_pct(code, name=""):
    code = str(code)
    if "ST" in (name or "").upper() or "退" in (name or ""):
        return 5.0
    if code.startswith(("300", "301", "302", "688", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0


def next_weekday(ymd):
    d = datetime.strptime(ymd, "%Y-%m-%d")
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


def is_weekday(ymd):
    return datetime.strptime(ymd, "%Y-%m-%d").weekday() < 5


# ------------------------------------------------------------------ data
def fetch_universe():
    """新浪全市场快照，约 56 页 × 100，线程池并发。"""
    base_params = {
        "sort": "changepercent", "asc": 0, "node": "hs_a", "symbol": "",
        "_s_r_a": "page",
    }

    def page(n):
        params = dict(base_params, page=n, num=100)
        data = get_json(SINA_LIST, params, SINA_HEADERS, "gbk", tries=3, timeout=20)
        return data if isinstance(data, list) else []

    rows = []
    fails = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(page, i): i for i in range(1, 61)}
        for fut in as_completed(futs):
            try:
                rows.extend(fut.result())
            except Exception:
                fails += 1
    # 去重
    uniq = {}
    for r in rows:
        code = str(r.get("code") or "").strip()
        if re.fullmatch(r"\d{6}", code):
            uniq[code] = r
    out = []
    for code, r in uniq.items():
        name = str(r.get("name") or "").strip()
        if "�" in name:
            continue
        out.append({
            "code": code,
            "name": name,
            "symbol": str(r.get("symbol") or sina_symbol(code)),
            "price": nfloat(r.get("trade")),
            "prev": nfloat(r.get("settlement")),
            "open": nfloat(r.get("open")),
            "high": nfloat(r.get("high")),
            "low": nfloat(r.get("low")),
            "pct": nfloat(r.get("changepercent"), 0.0),
            "volume": nfloat(r.get("volume"), 0.0),
            "amount": nfloat(r.get("amount"), 0.0),
            "turnover": nfloat(r.get("turnoverratio"), 0.0),
            "float_mcap_yi": (nfloat(r.get("nmc"), 0.0) or 0.0) / 1e4,
            "total_mcap_yi": (nfloat(r.get("mktcap"), 0.0) or 0.0) / 1e4,
            "pe": nfloat(r.get("per")),
            "pb": nfloat(r.get("pb")),
        })
    return out, fails


def fetch_pool(kind, date_ymd):
    """kind: ZT / ZB / DT"""
    name = {"ZT": "getTopicZTPool", "ZB": "getTopicZBPool", "DT": "getTopicDTPool"}[kind]
    params = {
        "ut": "7eea3edcaed734bea9cbfc24409ed989",
        "dpt": "wz.ztzt",
        "Pageindex": 0,
        "pagesize": 1000,
        "sort": "fbt:asc",
        "date": date_ymd.replace("-", ""),
    }
    try:
        d = get_json(EM_POOL.format(name), params, EM_HEADERS, "utf-8", tries=3, timeout=20)
        pool = ((d or {}).get("data") or {}).get("pool") or []
        return pool if isinstance(pool, list) else []
    except Exception:
        return []


def fetch_kline(symbol, datalen=120):
    try:
        d = get_json(SINA_KLINE, {"symbol": symbol, "scale": 240, "ma": "no", "datalen": datalen},
                     SINA_HEADERS, "utf-8", tries=2, timeout=15)
        if not isinstance(d, list):
            return []
        out = []
        for x in d:
            o = nfloat(x.get("open"))
            h = nfloat(x.get("high"))
            lo = nfloat(x.get("low"))
            c = nfloat(x.get("close"))
            v = nfloat(x.get("volume"), 0.0)
            if None in (o, h, lo, c):
                continue
            out.append({"day": x.get("day"), "open": o, "high": h, "low": lo, "close": c, "volume": v})
        return out
    except Exception:
        return []


def fetch_index(daymap, code="sh000001", n=120):
    bars = fetch_kline(code, n)
    if not bars:
        return None
    return {"code": code, "bars": bars, "day": bars[-1]["day"]}


def tencent_index_bar(symbol="sh000001"):
    """腾讯指数/个股快照，用于午间或日K未更新时补齐当日 bar。"""
    try:
        r = requests.get("https://qt.gtimg.cn/q=" + symbol, timeout=8,
                         headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"},
                         proxies=NO_PROXY)
        r.encoding = "gbk"
        line = r.text.strip()
        if '="' not in line:
            return None
        f = line.split('="', 1)[1].rstrip('";').split("~")
        if len(f) < 35:
            return None
        price = nfloat(f[3])
        prev = nfloat(f[4])
        if not price:
            return None
        day = (f[30] or "")[:8]
        day = f"{day[:4]}-{day[4:6]}-{day[6:8]}" if len(day) >= 8 else ""
        vol = (nfloat(f[6], 0.0) or 0.0) * 100  # 手 -> 股
        return {
            "day": day,
            "open": nfloat(f[5]) or prev or price,
            "high": nfloat(f[33]) or price,
            "low": nfloat(f[34]) or price,
            "close": price,
            "volume": vol,
        }
    except Exception:
        return None


def ensure_today_bar(bars, run_date, symbol):
    if bars and bars[-1]["day"] == run_date:
        return bars
    b = tencent_index_bar(symbol)
    if b and b["day"] == run_date:
        return list(bars) + [b]
    return bars


def merge_stock_today_bar(bars, row, run_date):
    if bars and bars[-1]["day"] == run_date:
        return bars
    if not row.get("price"):
        return bars
    b = {
        "day": run_date,
        "open": row.get("open") or row["price"],
        "high": row.get("high") or row["price"],
        "low": row.get("low") or row["price"],
        "close": row["price"],
        "volume": row.get("volume") or 0.0,
    }
    return list(bars) + [b]


# ------------------------------------------------------------------ indicators
def ma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n


def ema_series(vals, n):
    if not vals:
        return []
    k = 2.0 / (n + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(out[-1] + k * (v - out[-1]))
    return out


def macd_latest(closes):
    if len(closes) < 35:
        return None
    d12 = ema_series(closes, 12)
    d26 = ema_series(closes, 26)
    dif = [a - b for a, b in zip(d12, d26)]
    dea = ema_series(dif, 9)
    bar = [(a - b) * 2 for a, b in zip(dif, dea)]
    return {"dif": dif[-1], "dea": dea[-1], "bar": bar[-1],
            "cross_up": dif[-1] > dea[-1] and dif[-2] <= dea[-2] if len(dif) >= 2 else False,
            "above_zero": dif[-1] > 0}


def atr_pct(bars, n=14):
    if len(bars) < n + 1:
        return None
    trs = []
    for i in range(len(bars) - n, len(bars)):
        b, p = bars[i], bars[i - 1]
        trs.append(max(b["high"] - b["low"], abs(b["high"] - p["close"]), abs(b["low"] - p["close"])))
    return sum(trs) / n / bars[-1]["close"] * 100


# ------------------------------------------------------------------ filters
def base_filter(row, allow_bse=False, allow_gem=True, allow_star=True,
                session="close", min_amount_yi=MIN_AMOUNT_YI):
    code, name = row["code"], row["name"]
    upname = name.upper()
    if not name or "ST" in upname or "退" in name:
        return False, "ST/退市"
    if name[0] in ("N", "C") and len(name) > 2:
        return False, "新股"
    if code.startswith(("8", "4", "92")) and not allow_bse:
        return False, "北交所"
    if code.startswith(("300", "301", "302")) and not allow_gem:
        return False, "创业板未启用"
    if code.startswith(("688", "689")) and not allow_star:
        return False, "科创板未启用"
    if not row["price"] or row["price"] <= 0:
        return False, "停牌/无价"
    if row["price"] < MIN_PRICE:
        return False, "低价股"
    mid = session == "midday"
    amount_floor = min_amount_yi * (0.55 if mid else 1.0) * 1e8
    turn_lo, turn_hi = (0.8, 18.0) if mid else (MIN_TURN, MAX_TURN)
    if not row["volume"] or row["amount"] < amount_floor:
        return False, "成交额不足"
    if not (turn_lo <= row["turnover"] <= turn_hi):
        return False, "换手不适宜"
    if not (MIN_FLOAT_MCAP_YI <= row["float_mcap_yi"] <= MAX_FLOAT_MCAP_YI):
        return False, "流通市值不适宜"
    return True, ""


def cheap_score(row, zt_codes, session="close"):
    pct = row["pct"]
    code = row["code"]
    scale = 2.0 if session == "midday" else 1.0
    amt_yi = row["amount"] / 1e8 * scale
    t = row["turnover"] * scale
    mc = row["float_mcap_yi"]
    hi, lo, close = row["high"], row["low"], row["price"]

    if code in zt_codes:
        pct_s = 1.0
    elif 2 <= pct < 9.5:
        pct_s = 0.55 + pct / 25.0
    elif 0 <= pct < 2:
        pct_s = 0.3 + pct / 10.0
    elif -5 < pct < 0:
        pct_s = 0.12 + (pct + 5) / 5 * 0.2
    else:
        pct_s = 0.15

    amt_s = max(0.0, min(1.0, (math.log10(max(amt_yi, 1)) - math.log10(MIN_AMOUNT_YI)) /
                         (math.log10(60) - math.log10(MIN_AMOUNT_YI))))
    turn_s = max(0.0, 1.0 - abs(t - 8.0) / 24.0)
    mc_s = 1.0 if 40 <= mc <= 300 else (0.65 if 30 <= mc < 40 or 300 < mc <= 500 else 0.35)
    if hi and lo and hi > lo:
        pos_s = (close - lo) / (hi - lo)
    else:
        pos_s = 0.5

    return 0.30 * pct_s + 0.20 * amt_s + 0.15 * turn_s + 0.15 * mc_s + 0.20 * pos_s


# ------------------------------------------------------------------ scoring
def score_stock(row, bars, zt_map, dt_codes, zb_codes, yzt_codes, sector_zt, params):
    """返回 (score, sub_scores, method, flags, reasons) 或 None"""
    session = params.get("session", "close")
    mid = session == "midday"
    bars = merge_stock_today_bar(bars, row, params["run_date"])
    if len(bars) < 45:
        return None
    closes = [b["close"] for b in bars]
    vols = [b["volume"] for b in bars]
    highs = [b["high"] for b in bars]
    lows = [b["low"] for b in bars]
    today = bars[-1]
    if today["day"] != params["run_date"]:
        return None  # 今日停牌/无成交

    close = closes[-1]
    ma5, ma10, ma20, ma60 = ma(closes, 5), ma(closes, 10), ma(closes, 20), ma(closes, 60)
    if not all((ma5, ma10, ma20)):
        return None
    ma20_prev = sum(closes[-25:-5]) / 20
    ma20_slope = (ma20 - ma20_prev) / ma20_prev * 100 if ma20_prev else 0
    ret20 = (close / closes[-21] - 1) * 100 if len(closes) >= 21 and closes[-21] else 0
    dist_ma20 = (close / ma20 - 1) * 100
    dist_ma10 = (close / ma10 - 1) * 100
    vol_base = sum(vols[-6:-1]) / 5 if len(vols) >= 6 else vols[-1]
    vol_ratio_raw = vols[-1] / vol_base if vol_base else 0
    # 午间只有半日量，按 ×2 折算为全日估算量能
    vol_ratio = vol_ratio_raw * (2.0 if mid else 1.0)
    high20 = max(highs[-21:-1]) if len(highs) >= 21 else max(highs[:-1] or [close])
    high60 = max(highs[-61:-1]) if len(highs) >= 61 else max(highs[:-1] or [close])
    new_high20 = close > high20
    new_high60 = close > high60
    low5 = min(lows[-5:]) if len(lows) >= 5 else today["low"]
    prev_close = closes[-2] if len(closes) >= 2 else close
    amp = (today["high"] - today["low"]) / prev_close * 100 if prev_close else 0
    close_pos = ((close - today["low"]) / (today["high"] - today["low"])
                 if today["high"] > today["low"] else 0.5)
    upper_shadow = ((today["high"] - max(today["open"], close)) /
                    (today["high"] - today["low"])
                    if today["high"] > today["low"] else 0)
    macd = macd_latest(closes)
    atr = atr_pct(bars)
    avg_price = (row["amount"] / row["volume"]) if row.get("volume") else None
    code = row["code"]
    is_zt = code in zt_map
    zt_row = zt_map.get(code) or {}
    lbc = int(zt_row.get("lbc") or 1) if is_zt else 0
    hybk = str(zt_row.get("hybk") or "")
    sec_n = sector_zt.get(hybk, 0) if hybk else 0
    seal_ratio = 0.0
    if is_zt and float(zt_row.get("amount") or 0) > 0:
        seal_ratio = float(zt_row.get("fund") or 0) / float(zt_row.get("amount") or 1)

    flags, reasons = [], []
    if code.startswith(("300", "301", "302", "688", "689")):
        flags.append("20cm 波动，需对应权限")
    if lbc >= 4:
        flags.append(f"{lbc}连板高位，仅小仓试错")
    if int(zt_row.get("zbc") or 0) > 0:
        flags.append(f"今日炸板 {int(zt_row.get('zbc') or 0)} 次")
    if is_zt and today["high"] - today["low"] < 0.01:
        flags.append("一字板，次日难买入")
    if row["float_mcap_yi"] < 50:
        flags.append("小市值，波动大")
    if row["amount"] / 1e8 < 5:
        flags.append("成交额偏低，流动性一般")
    if ret20 > 50:
        flags.append("20日涨幅较大，追高风险")
    if dist_ma20 > 15:
        flags.append("偏离MA20过远")

    # ---------- 趋势 25
    trend = 0.0
    if close > ma5:
        trend += 3
    if ma5 > ma10:
        trend += 3
    if ma10 > ma20:
        trend += 4
    if ma60 and ma20 > ma60:
        trend += 2
    if ma20_slope > 0:
        trend += 4
    if 3 <= ret20 <= 50:
        trend += 3
    if dist_ma20 <= 15:
        trend += 3
    if macd and macd.get("above_zero"):
        trend += 2
    if new_high20:
        trend += 1
    trend = min(25.0, trend)

    # ---------- 量价 25
    volume = 0.0
    if 1.3 <= vol_ratio <= 3.5:
        volume += 8
    elif 1.0 <= vol_ratio < 1.3 or 3.5 < vol_ratio <= 5:
        volume += 6
    elif vol_ratio > 5:
        volume += 3
    elif vol_ratio >= 0.6:
        volume += 2
    if new_high20 and vol_ratio >= 1.3:
        volume += 7
        reasons.append("放量突破20日新高")
    if dist_ma10 <= 2 and vol_ratio < 0.8 and close > ma20:
        volume += 5
        reasons.append("缩量回踩MA10不破")
    if close_pos >= 0.7:
        volume += 3
    if upper_shadow <= 0.25:
        volume += 2
    volume = min(25.0, volume)

    # ---------- 龙头/情绪 25
    emotion = 0.0
    if is_zt:
        emotion += 6
        if 2 <= lbc <= 4:
            emotion += 6
            reasons.append(f"{lbc}连板，处情绪主升段")
        elif lbc >= 5:
            emotion += 3
            reasons.append(f"{lbc}连板高位")
        else:
            emotion += 3
            reasons.append("首板涨停")
        if sec_n >= 5:
            emotion += 5
            reasons.append(f"所属{hybk}板块涨停{sec_n}家，主线明确")
        elif sec_n >= 3:
            emotion += 4
            reasons.append(f"所属{hybk}板块涨停{sec_n}家")
        elif sec_n >= 2:
            emotion += 2
        if seal_ratio >= 0.5:
            emotion += 4
            reasons.append("封单/成交额占比高，封板强")
        elif seal_ratio >= 0.2:
            emotion += 3
        else:
            emotion += 1
        fbt = str(zt_row.get("fbt") or "")
        if fbt and len(fbt) <= 6 and fbt.isdigit() and int(fbt) <= 100000:
            emotion += 2
            reasons.append("早盘封板，资金坚决")
    else:
        emotion += 6
        if ret20 > 15:
            emotion += 5
        if sec_n >= 3:
            emotion += 5
            reasons.append(f"所属{hybk}方向涨停{sec_n}家，有板块效应")
        elif sec_n >= 1:
            emotion += 2
        if close_pos >= 0.7:
            emotion += 4
        if vol_ratio >= 1.5:
            emotion += 3
        if code in yzt_codes:
            emotion += 2
            reasons.append("昨日涨停今日未破位")
    emotion = min(25.0, emotion)

    # ---------- 结构 25
    structure = 0.0
    rng20 = (max(highs[-20:]) - min(lows[-20:])) / close * 100 if len(closes) >= 20 else 100
    if new_high60:
        structure += 8
        reasons.append("创60日新高，上方无套牢盘")
    elif new_high20:
        structure += 6
    elif rng20 < 25 and close > ma20:
        structure += 3
    if new_high60:
        structure += 6
    else:
        room = (high60 - close) / close * 100 if high60 else 0
        structure += 5 if room > 15 else (3 if room > 5 else 1)
    stop_gap = (close - low5) / close * 100 if close else 99
    if stop_gap <= 8:
        structure += 5
    elif stop_gap <= 12:
        structure += 3
    else:
        structure += 1
    if atr is not None:
        structure += 3 if atr <= 6 else (2 if atr <= 9 else 1)
    if today["low"] > prev_close * 1.0 and close > today["open"]:
        structure += 3
    structure = min(25.0, structure)

    score = trend + volume + emotion + structure

    # ---------- 风险调整
    if lbc >= 6:
        score = min(score, 75.0)
    if ret20 > 60:
        score -= 8
    if is_zt and today["high"] - today["low"] < 0.01:
        score -= 6
    if amp > 15:
        score -= 3
        flags.append("振幅过大")
    if code in dt_codes:
        return None
    if code in zb_codes and int((zt_map.get(code) or {}).get("zbc") or 0) >= 2:
        score -= 4

    # ---------- 午间专项：可买性 + 午后延续性
    if mid:
        lp = limit_pct(code, row["name"])
        limit_price = (prev_close or close) * (1 + lp / 100)
        sealed = is_zt and int(zt_row.get("zbc") or 0) == 0 and close >= limit_price - 0.02
        if sealed:
            return None  # 封死涨停，午后基本买不到
        if is_zt and int(zt_row.get("zbc") or 0) > 0:
            flags.append("今日曾炸板，回封后才考虑")
        if avg_price and close < avg_price * 0.985:
            score -= 6
            flags.append("午前跌破均价线")
        if close_pos < 0.35:
            score -= 5
            flags.append("午前收在低位")
        if row["pct"] > lp * 0.75:
            score -= 6
            flags.append("上午涨幅过大，午后追高风险")
        if (avg_price and close >= avg_price and close_pos >= 0.6
                and 2 <= row["pct"] <= lp * 0.7):
            score += 3
            reasons.append("上午强于均价线，午后有望延续")

    # ---------- 方法归因
    if is_zt and lbc >= 2 and sec_n >= 3:
        method = "龙头战法"
    elif is_zt:
        method = "情绪交易"
    elif new_high20 and vol_ratio >= 1.5:
        method = "趋势交易"
    elif dist_ma10 <= 2 and vol_ratio < 0.8:
        method = "量价交易"
    else:
        pillar_max = max([("趋势交易", trend), ("量价交易", volume), ("情绪交易", emotion)], key=lambda x: x[1])
        method = pillar_max[0]

    if not reasons:
        reasons.append("趋势/量价结构达标")
    return max(0.0, min(100.0, score)), {
        "trend": round(trend, 1), "volume": round(volume, 1),
        "emotion": round(emotion, 1), "structure": round(structure, 1),
    }, method, flags[:5], reasons[:4]


# ------------------------------------------------------------------ sentiment
def piece(v, pts):
    """pts: [(threshold, score)] 递减；v <= threshold 取对应分。"""
    for t, s in pts:
        if v >= t:
            return s
    return pts[-1][1]


def compute_sentiment(zt, zb, dt, snapshot_by_code, prev_zt, sh, gem, amount_ratio, session="close"):
    mid = session == "midday"
    zt_n, zb_n, dt_n = len(zt), len(zb), len(dt)
    seal_rate = zt_n / (zt_n + zb_n) * 100 if (zt_n + zb_n) else 0
    zb_rate = 100 - seal_rate
    max_board = max([int(x.get("lbc") or 1) for x in zt] or [0])

    prev_codes = [str(x.get("c")) for x in prev_zt]
    zt_codes_today = {str(x.get("c")) for x in zt}
    promote = (sum(1 for c in prev_codes if c in zt_codes_today) / len(prev_codes) * 100) if prev_codes else None
    yvals = []
    for c in prev_codes:
        row = snapshot_by_code.get(c)
        if row:
            yvals.append(row["pct"])
    yzt_avg = sum(yvals) / len(yvals) if yvals else None

    ups = sum(1 for r in snapshot_by_code.values() if r["pct"] > 0)
    downs = sum(1 for r in snapshot_by_code.values() if r["pct"] < 0)
    breadth = ups / downs if downs else (3.0 if ups else 1.0)

    comps = {}
    zt_curve = ([(45, 1.0), (32, 0.85), (22, 0.65), (13, 0.4), (8, 0.2), (0, 0.05)]
                if mid else
                [(80, 1.0), (55, 0.85), (35, 0.65), (20, 0.4), (12, 0.2), (0, 0.05)])
    comps["涨停家数"] = piece(zt_n, zt_curve)
    comps["封板率"] = piece(seal_rate, [(80, 1.0), (65, 0.8), (50, 0.55), (35, 0.3), (0, 0.1)])
    if promote is None:
        comps["晋级率"] = 0.5
    else:
        comps["晋级率"] = piece(promote, [(45, 1.0), (30, 0.8), (20, 0.6), (10, 0.35), (0, 0.1)])
    if yzt_avg is None:
        comps["昨涨停今表现"] = 0.5
    else:
        comps["昨涨停今表现"] = piece(yzt_avg, [(4, 1.0), (1, 0.75), (-1, 0.55), (-3, 0.3), (-99, 0.08)])
    comps["涨跌家数"] = piece(breadth, [(1.5, 1.0), (1.1, 0.78), (0.9, 0.55), (0.6, 0.3), (0, 0.08)])

    def idx_score(idx, w=1.0):
        if not idx:
            return 0.5
        closes = [b["close"] for b in idx["bars"]]
        m20 = ma(closes, 20)
        chg = (closes[-1] / closes[-2] - 1) * 100 if len(closes) >= 2 else 0
        above = closes[-1] > m20 if m20 else False
        if above and chg > 0:
            return 1.0
        if above:
            return 0.72
        if chg > 0:
            return 0.5
        return 0.2

    comps["上证位置"] = idx_score(sh)
    comps["创业板位置"] = idx_score(gem)

    weights = {"涨停家数": .15, "封板率": .12, "晋级率": .13, "昨涨停今表现": .15,
               "涨跌家数": .15, "上证位置": .15, "创业板位置": .15}
    score = sum(comps[k] * weights[k] for k in weights) * 100

    # 结构性惩罚：普跌 + 炸板多于涨停，说明赚钱效应集中且脆弱
    if breadth < 0.7:
        score -= 8
    if zb_n > zt_n:
        score -= 5
    if seal_rate < 50 and zt_n < (28 if mid else 40):
        score -= 3
    score = max(0.0, min(100.0, score))

    sh_above = comps["上证位置"] >= 0.7
    gem_above = comps["创业板位置"] >= 0.7
    reasons = []
    reasons.append(f"涨停 {zt_n} 家 / 跌停 {dt_n} 家 / 炸板 {zb_n} 家，封板率 {seal_rate:.0f}%")
    reasons.append(f"最高 {max_board} 板，晋级率 {'—' if promote is None else f'{promote:.0f}%'}，昨涨停今均 {'—' if yzt_avg is None else f'{yzt_avg:+.1f}%'}")
    reasons.append(f"涨跌比 {breadth:.2f}，上证{'在' if sh_above else '跌破'}MA20，创业板{'在' if gem_above else '跌破'}MA20")
    if amount_ratio:
        reasons.append(f"沪指量能 {amount_ratio:.2f}×20日均量")
    if mid:
        reasons.append("午间口径：半日数据，量能/成交额按 ×2 折算为全日估算")

    if mid:
        block = score < 22 or zt_n < 10 or (not sh_above and not gem_above and zt_n < 14)
        caution_cut, normal_cut = 36, 55
    else:
        block = score < 30 or zt_n < 15 or (not sh_above and not gem_above and zt_n < 20)
        caution_cut, normal_cut = 45, 65

    if block:
        gate, max_picks, scale = "block", 0, 0.0
        level = "冰点/退潮"
        reasons.insert(0, "闸门：情绪冰点或双指数跌破MA20，建议空仓等待")
    elif score < caution_cut:
        gate, max_picks, scale = "caution", 1, 0.3
        level = "偏弱"
        reasons.insert(0, "闸门：情绪偏弱，最多 1 只、轻仓试错")
    elif score < normal_cut:
        gate, max_picks, scale = "normal", 2, 0.6
        level = "中性"
        reasons.insert(0, "闸门：情绪中性，最多 2 只、中等仓位")
    else:
        gate, max_picks, scale = "pass", 3, 1.0
        level = "偏强"
        reasons.insert(0, "闸门：情绪偏强，可按计划上限配置")

    return {
        "score": round(score, 1), "level": level, "gate": gate,
        "max_picks": max_picks, "target_position_scale": scale,
        "components": {
            "zt": zt_n, "dt": dt_n, "zb": zb_n,
            "seal_rate": round(seal_rate, 1), "zb_rate": round(zb_rate, 1),
            "max_board": max_board,
            "breadth_up": ups, "breadth_down": downs, "breadth_ratio": round(breadth, 2),
            "yzt_promote_rate": None if promote is None else round(promote, 1),
            "yzt_avg_ret": None if yzt_avg is None else round(yzt_avg, 2),
            "sh_above_ma20": bool(sh_above), "gem_above_ma20": bool(gem_above),
            "amount_vs_ma20": None if amount_ratio is None else round(amount_ratio, 2),
        },
        "reasons": reasons,
    }


# ------------------------------------------------------------------ plans
def build_plan(pick, capital, per_max, scale, budget_cap=None, session="close", avg_price=None):
    close = pick["price"]
    method = pick["method"]
    if session == "midday":
        ref = avg_price or close
        entry_low, entry_high = round(min(ref, close) * 0.995, 2), round(min(close * 1.02, ref * 1.03), 2)
        hold = "1"
        chase_note = "午后开盘高于买入上沿 +3% 放弃"
    elif method in ("龙头战法", "情绪交易"):
        entry_low, entry_high = round(close * 0.98, 2), round(close * 1.03, 2)
        hold = "1-2"
        chase_note = "高开超过 +5% 放弃"
    elif method == "量价交易":
        entry_low, entry_high = round(min(close * 0.995, pick.get("ma10", close) * 1.005), 2), round(close * 1.015, 2)
        hold = "2-4"
        chase_note = "高开超过 +4% 放弃"
    else:
        entry_low, entry_high = round(close * 0.99, 2), round(close * 1.015, 2)
        hold = "3-5"
        chase_note = "高开超过 +4% 放弃"
    if entry_high <= entry_low:
        entry_high = round(entry_low * 1.02, 2)

    mid = (entry_low + entry_high) / 2
    low5 = pick.get("low5") or close * 0.95
    stop = max(min(entry_low * 0.93, low5 * 0.98), entry_low * 0.90)
    stop = round(stop, 2)
    r = mid - stop
    t1 = round(mid + 1.5 * r, 2)
    t2 = round(mid + 2.5 * r, 2)
    high60 = pick.get("high60")
    if high60 and pick.get("new_high60") is False and t2 > high60 * 1.05:
        t2 = round(high60 * 1.05, 2)
        if t2 <= t1:
            t2 = round(t1 * 1.06, 2)

    budget = capital * per_max * (scale if scale else 1.0)
    if budget_cap is not None:
        budget = min(budget, budget_cap)
    shares = int(budget // mid // 100) * 100
    if shares < 100:
        shares = 0

    if session == "midday":
        buy_window = "今日 13:00–14:30"
        action = (f"{buy_window} 在 {entry_low}~{entry_high} 分批买入；午后开盘涨超 +3% 放弃；"
                  f"跌破 {stop} 次日止损；触及 {t1} 减半、{t2} 清仓；T+1 次日冲高不破分时均价则止盈")
        sell_hint = "T+1：次日可卖，冲高卖出"
    else:
        buy_window = "次日开盘"
        action = (f"次日 {entry_low}~{entry_high} 区间可参与；{chase_note}；"
                  f"跌破 {stop} 止损；触及 {t1} 减半、{t2} 清仓；持有 {hold} 个交易日")
        sell_hint = "买入后次日可卖"
    return {
        "entry_low": entry_low, "entry_high": entry_high, "stop": stop,
        "target1": t1, "target2": t2, "hold_days": hold,
        "buy_window": buy_window, "sell_hint": sell_hint,
        "suggested_shares": shares,
        "suggested_cost": round(shares * mid, 2),
        "position_pct": round(shares * mid / capital * 100, 1) if capital else 0,
        "action": action,
    }


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="", help="筛选所用交易日，默认最近交易日")
    ap.add_argument("--capital", type=float, default=100000)
    ap.add_argument("--max-pos", type=int, default=3)
    ap.add_argument("--per-max", type=float, default=0.35)
    ap.add_argument("--min-amount", type=float, default=MIN_AMOUNT_YI)
    ap.add_argument("--no-gem", action="store_true")
    ap.add_argument("--no-star", action="store_true")
    ap.add_argument("--allow-bse", action="store_true")
    ap.add_argument("--session", choices=["close", "midday"], default="close",
                    help="close=盘后（次日建议）；midday=上午休市后（当日下午买入）")
    ap.add_argument("--allow-anytime", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    capital = max(1000.0, min(args.capital or 100000.0, 1e8))
    max_pos = max(1, min(int(args.max_pos or 3), 5))
    per_max = max(0.1, min(float(args.per_max or 0.35), 1.0))
    min_amount = max(0.5, min(float(args.min_amount or MIN_AMOUNT_YI), 50.0))
    warnings = []

    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    session = args.session
    req_date = args.date.strip() or today
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", req_date):
        print("[fatal] --date 格式应为 YYYY-MM-DD")
        sys.exit(1)

    # ---------- 指数（确定交易日/当日 bar）
    log("[1/8] 读取指数与交易日…")
    sh = fetch_index({}, "sh000001", 120)
    if not sh:
        log("[fatal] 上证指数K线获取失败，无法确定交易日")
        sys.exit(1)
    gem = fetch_index({}, "sz399006", 120)

    if session == "midday":
        run_date = today
        if not is_weekday(run_date):
            log("[error] 非交易日，午间模式不生成建议")
            if not args.dry_run:
                _write_error_run(run_date, run_date, args, warnings,
                                 "非交易日，无法生成午间建议", session="midday")
            print("RESULT_JSON " + json.dumps({"run_id": f"{run_date}-midday",
                                               "status": "data_error", "picks_n": 0},
                                              ensure_ascii=False))
            return
        sh["bars"] = ensure_today_bar(sh["bars"], run_date, "sh000001")
        if gem:
            gem["bars"] = ensure_today_bar(gem["bars"], run_date, "sz399006")
        if args.date.strip() and args.date.strip() != today:
            warnings.append(f"午间模式仅支持当日数据，已改用 {today}")
        hm = now.hour * 60 + now.minute
        if not (690 <= hm <= 870):  # 11:30–14:30
            if not args.allow_anytime:
                log("[error] 午间筛选仅限交易日 11:30–14:30 使用")
                if not args.dry_run:
                    _write_error_run(run_date, run_date, args, warnings,
                                     "午间筛选仅限交易日 11:30–14:30（上午收盘后至下午盘中）；"
                                     "收盘后请使用盘后筛选", session="midday")
                print("RESULT_JSON " + json.dumps({"run_id": f"{run_date}-midday",
                                                   "status": "data_error", "picks_n": 0},
                                                  ensure_ascii=False))
                return
            warnings.append("非午间时段强制运行（测试），数据为最新盘中/收盘行情，非上午收盘口径")
        if sh["bars"][-1]["day"] != run_date:
            warnings.append("指数日K未含当日，情绪位置按最新可得数据判断")
        trade_date = run_date
    else:
        last_day = sh["bars"][-1]["day"]
        if last_day != req_date:
            warnings.append(f"请求日期 {req_date} 非最近交易日，已使用 {last_day} 收盘数据")
        if is_weekday(last_day) and today == last_day and now.hour < 15:
            warnings.append("当前为盘中时段，数据未收盘，建议 15:05 后重跑")
        run_date = last_day
        trade_date = next_weekday(run_date)

    sell_date_hint = next_weekday(trade_date)
    run_id = run_date if session == "close" else f"{run_date}-midday"

    sh_closes = [b["close"] for b in sh["bars"]]
    sh_vols = [b["volume"] for b in sh["bars"]]
    amount_ratio = None
    if len(sh_vols) >= 21:
        base = sum(sh_vols[-21:-1]) / 20
        amount_ratio = sh_vols[-1] / base if base else None
        if amount_ratio and session == "midday" and sh["bars"][-1]["day"] == run_date:
            amount_ratio *= 2  # 半日量折算

    # ---------- 全市场快照
    log("[2/8] 拉取全市场快照…")
    universe, page_fails = fetch_universe()
    if len(universe) < 4000:
        log(f"[error] 全市场快照仅 {len(universe)} 只（失败页 {page_fails}），本次不生成建议")
        result = {"run_id": run_id, "session": session, "run_date": run_date,
                  "status": "data_error", "picks_n": 0}
        if not args.dry_run:
            _write_error_run(run_date, trade_date, args, warnings,
                             f"全市场快照不足（{len(universe)} 只），请稍后重试", session=session)
        print("RESULT_JSON " + json.dumps(result, ensure_ascii=False))
        return
    snapshot = {r["code"]: r for r in universe}
    log(f"      快照 {len(universe)} 只，失败页 {page_fails}")

    # ---------- 涨停池
    prev_day = sh["bars"][-2]["day"] if len(sh["bars"]) >= 2 else run_date
    log(f"[3/8] 拉取涨停/炸板/跌停池 {run_date}…")
    zt = fetch_pool("ZT", run_date)
    zb = fetch_pool("ZB", run_date)
    dt = fetch_pool("DT", run_date)
    prev_zt = fetch_pool("ZT", prev_day)
    if not zt:
        warnings.append("涨停池为空/获取失败，情绪判断可能失真")
    zt_map = {str(x.get("c")): x for x in zt if x.get("c")}
    zt_codes = set(zt_map)
    zb_codes = {str(x.get("c")) for x in zb if x.get("c")}
    dt_codes = {str(x.get("c")) for x in dt if x.get("c")}
    yzt_codes = {str(x.get("c")) for x in prev_zt if x.get("c")}
    sector_zt = {}
    for x in zt:
        h = str(x.get("hybk") or "")
        if h:
            sector_zt[h] = sector_zt.get(h, 0) + 1
    log(f"      涨停 {len(zt)} / 炸板 {len(zb)} / 跌停 {len(dt)}，昨日涨停 {len(prev_zt)}")

    # ---------- 情绪
    log("[4/8] 计算情绪闸门…")
    senti = compute_sentiment(zt, zb, dt, snapshot, prev_zt, sh, gem, amount_ratio, session=session)
    log(f"      情绪分 {senti['score']} · {senti['level']} · 闸门 {senti['gate']}")

    # ---------- 预筛
    log("[5/8] 基础过滤与预筛…")
    passed = []
    stats = {"total": len(universe), "after_gate": 0, "prescreened": 0, "kline_ok": 0, "kline_fail": 0}
    amount_floor = min_amount * (0.55 if session == "midday" else 1.0) * 1e8
    for r in universe:
        ok, _ = base_filter(r, allow_bse=args.allow_bse,
                            allow_gem=not args.no_gem, allow_star=not args.no_star,
                            session=session, min_amount_yi=min_amount)
        if not ok:
            continue
        stats["after_gate"] += 1
        r["_cheap"] = cheap_score(r, zt_codes, session)
        passed.append(r)
    passed.sort(key=lambda x: x["_cheap"], reverse=True)
    candidates = passed[:PRESCREEN_N]
    # 涨停池股票必须进入候选
    have = {r["code"] for r in candidates}
    for code in zt_codes:
        r = snapshot.get(code)
        if r and code not in have:
            ok, _ = base_filter(r, allow_bse=args.allow_bse,
                                allow_gem=not args.no_gem, allow_star=not args.no_star,
                                session=session, min_amount_yi=min_amount)
            if ok and r["amount"] >= amount_floor:
                candidates.append(r)
                have.add(code)

    # 午间：已封死涨停的股票午后基本买不到，直接排除
    sealed_skipped = 0
    if session == "midday":
        kept = []
        for r in candidates:
            zr = zt_map.get(r["code"])
            if zr and int(zr.get("zbc") or 0) == 0 and r.get("prev"):
                lp = limit_pct(r["code"], r["name"])
                if r["price"] >= r["prev"] * (1 + lp / 100) - 0.02:
                    sealed_skipped += 1
                    continue
            kept.append(r)
        candidates = kept
        if sealed_skipped:
            warnings.append(f"午间排除 {sealed_skipped} 只已封死涨停（午后难以买入），只推荐可成交标的")
    stats["sealed_skipped"] = sealed_skipped
    stats["prescreened"] = len(candidates)
    log(f"      过滤后 {stats['after_gate']} 只，预筛 {stats['prescreened']} 只")

    # ---------- K线
    log("[6/8] 拉取候选日K…")
    params = {"run_date": run_date, "session": session}

    def load_cand(r):
        return r["code"], fetch_kline(r["symbol"], 120)

    klines = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(load_cand, r): r["code"] for r in candidates}
        for fut in as_completed(futs):
            try:
                code, bars = fut.result()
                if bars:
                    klines[code] = bars
                    stats["kline_ok"] += 1
                else:
                    stats["kline_fail"] += 1
            except Exception:
                stats["kline_fail"] += 1
    log(f"      日K成功 {stats['kline_ok']} / 失败 {stats['kline_fail']}")

    # ---------- 打分
    log("[7/8] 四维打分…")
    scored = []
    for r in candidates:
        bars = klines.get(r["code"])
        if not bars:
            continue
        res = score_stock(r, bars, zt_map, dt_codes, zb_codes, yzt_codes, sector_zt, params)
        if not res:
            continue
        score, subs, method, flags, reasons = res
        closes = [b["close"] for b in bars]
        highs = [b["high"] for b in bars]
        lows = [b["low"] for b in bars]
        scored.append({
            "row": r, "score": score, "sub_scores": subs, "method": method,
            "risk_flags": flags, "reasons": reasons,
            "ma10": ma(closes, 10), "low5": min(lows[-5:]),
            "avg_price": (r["amount"] / r["volume"]) if r.get("volume") else None,
            "high60": max(highs[-61:-1]) if len(highs) >= 61 else max(highs[:-1]),
            "new_high60": closes[-1] > (max(highs[-61:-1]) if len(highs) >= 61 else max(highs[:-1])),
        })
    scored.sort(key=lambda x: x["score"], reverse=True)
    log(f"      有效评分 {len(scored)} 只，最高 {scored[0]['score']:.1f}" if scored else "      无有效评分")

    # ---------- 选股
    log("[8/8] 组合选择与仓位…")
    sentiment_max = senti["max_picks"]
    limit_n = min(max_pos, sentiment_max, 3)
    threshold = SCORE_PASS
    if senti["gate"] == "caution":
        threshold = 75.0
    picks, chosen_sec, chosen_lbc4 = [], {}, 0
    budget_left = capital
    for it in scored:
        if len(picks) >= limit_n:
            break
        if it["score"] < threshold:
            continue
        zt_row = zt_map.get(it["row"]["code"]) or {}
        sec = str(zt_row.get("hybk") or "")
        lbc = int(zt_row.get("lbc") or 0)
        if sec and chosen_sec.get(sec):
            # 同行业最多 1 只，除非分数明显更高
            if it["score"] < chosen_sec[sec] + 10:
                continue
        if lbc >= 4 and chosen_lbc4 >= 1:
            continue
        plan = build_plan({
            "price": it["row"]["price"], "method": it["method"],
            "ma10": it["ma10"], "low5": it["low5"],
            "high60": it["high60"], "new_high60": it["new_high60"],
        }, capital, per_max, senti["target_position_scale"], budget_cap=budget_left,
            session=session, avg_price=it.get("avg_price"))
        if not plan["suggested_shares"]:
            continue
        if plan["suggested_cost"] > budget_left:
            continue
        plan["position_pct"] = round(plan["suggested_cost"] / capital * 100, 1)
        if sec:
            chosen_sec[sec] = it["score"]
        if lbc >= 4:
            chosen_lbc4 += 1
        budget_left -= plan["suggested_cost"]
        r = it["row"]
        zt_name = zt_row.get("n")
        picks.append({
            "code": r["code"], "symbol": r["symbol"], "name": r["name"],
            "board": ("star" if r["code"].startswith(("688", "689")) else
                      "gem" if r["code"].startswith(("300", "301", "302")) else
                      "bse" if r["code"].startswith(("8", "4", "92")) else "main"),
            "method": it["method"], "score": round(it["score"], 1),
            "sub_scores": it["sub_scores"],
            "price": r["price"], "pct": r["pct"], "limit_pct": limit_pct(r["code"], r["name"]),
            "turnover": r["turnover"], "amount_yi": round(r["amount"] / 1e8, 2),
            "amount_yi_est": round(r["amount"] / 1e8 * (2 if session == "midday" else 1), 2),
            "float_mcap_yi": round(r["float_mcap_yi"], 1),
            "session": session,
            "is_zt": r["code"] in zt_codes,
            "lbc": lbc or None,
            "hybk": (zt_row.get("hybk") or None),
            "risk_flags": it["risk_flags"], "reasons": it["reasons"],
            **plan,
        })

    near_miss = []
    for it in scored:
        if it["score"] < threshold:
            if len(near_miss) >= 3:
                break
            near_miss.append({
                "code": it["row"]["code"], "name": it["row"]["name"],
                "method": it["method"], "score": round(it["score"], 1),
                "why_rejected": "分数未达阈值" if it["score"] < threshold else "组合约束/资金不足",
            })

    status = "ok" if picks else "no_pick"
    if senti["gate"] == "block":
        status_note = f"情绪闸门关闭（{senti['level']}），今日不提供建议，建议空仓或持有现金等待情绪修复。"
    elif not picks and scored and scored[0]["score"] >= threshold:
        status_note = (f"有标的达到入选阈值 {threshold:.0f} 分，但可用资金不足以买入一手（或组合约束未通过），"
                       f"请提高可用资金或减少单票上限后重跑。")
    elif not picks:
        status_note = (f"情绪分 {senti['score']}（{senti['level']}），无个股达到入选阈值 {threshold:.0f} 分，"
                       f"今日不给建议。可关注 near_miss 中的观察标的。")
    else:
        status_note = f"情绪{senti['level']}，按计划最多 {limit_n} 只、总仓位约 {100 - round(budget_left / capital * 100)}%。"
    if session == "midday":
        status_note = "午间建议（截至上午收盘，下午开盘可买）。" + status_note

    record = {
        "schema": 2,
        "session": session,
        "run_id": run_id,
        "run_date": run_date,
        "trade_date": trade_date,
        "sell_date_hint": sell_date_hint,
        "generated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "params": {
            "capital": capital, "max_pos": max_pos, "per_max": per_max,
            "min_amount_yi": min_amount, "session": session,
            "allow_gem": not args.no_gem, "allow_star": not args.no_star,
            "allow_bse": args.allow_bse,
        },
        "status": status,
        "status_note": status_note,
        "universe": stats,
        "sentiment": senti,
        "picks": picks,
        "near_miss": near_miss,
        "warnings": warnings,
        "disclaimer": "规则化筛选，仅供研究参考，不构成投资建议；短线交易风险高，请严格执行止损。",
    }

    if args.dry_run:
        log("[dry-run] 不写文件")
        print("RESULT_JSON " + json.dumps({
            "run_id": run_id, "session": session,
            "run_date": run_date, "trade_date": trade_date, "status": status,
            "picks_n": len(picks), "sentiment": senti["score"], "gate": senti["gate"],
        }, ensure_ascii=False))
        for p in picks:
            log(f"  · {p['code']} {p['name']} [{p['method']}] {p['score']}分 "
                f"买入 {p['entry_low']}~{p['entry_high']} 止损 {p['stop']} "
                f"{p['suggested_shares']}股/{p['suggested_cost']:.0f}元")
        return

    # ---------- 写文件
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_path = RUNS_DIR / f"{run_id}.json"
    if run_path.exists():
        try:
            bak = RUNS_DIR / f"{run_id}.bak-{now.strftime('%H%M%S')}.json"
            bak.write_text(run_path.read_text(encoding="utf-8"), encoding="utf-8")
        except Exception:
            pass
    write_json_atomic(run_path, record)

    state = read_json(STATE_PATH) or {}
    state.setdefault("schema", 2)
    state.setdefault("settings", {"capital": capital, "max_pos": max_pos, "per_max": per_max})
    state.setdefault("fills", [])
    runs = [r for r in (state.get("runs") or [])
            if (r.get("run_id") or r.get("run_date")) != run_id]
    runs.append({
        "run_id": run_id, "session": session,
        "run_date": run_date, "trade_date": trade_date,
        "generated_at": record["generated_at"], "status": status,
        "picks_n": len(picks), "sentiment_score": senti["score"],
        "gate": senti["gate"],
        "codes": [p["code"] for p in picks],
        "file": f"runs/{run_id}.json",
    })
    runs.sort(key=lambda r: (r.get("run_date", ""), 0 if r.get("session", "close") == "close" else 1))
    state["runs"] = runs[-400:]
    state["updated"] = now.strftime("%Y-%m-%d %H:%M:%S")
    write_json_atomic(STATE_PATH, state)

    log(f"[done] {run_id} 建议 {len(picks)} 只，已保存 {run_path}")
    for p in picks:
        log(f"  · {p['code']} {p['name']} [{p['method']}] {p['score']}分 "
            f"买入 {p['entry_low']}~{p['entry_high']} 止损 {p['stop']} "
            f"目标 {p['target1']}/{p['target2']} {p['suggested_shares']}股")
    print("RESULT_JSON " + json.dumps({
        "run_id": run_id, "session": session,
        "run_date": run_date, "trade_date": trade_date, "status": status,
        "picks_n": len(picks), "file": str(run_path),
    }, ensure_ascii=False))


def _write_error_run(run_date, trade_date, args, warnings, note, session="close"):
    now = datetime.now()
    run_id = run_date if session == "close" else f"{run_date}-midday"
    record = {
        "schema": 2, "session": session, "run_id": run_id,
        "run_date": run_date, "trade_date": trade_date,
        "generated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "params": {"capital": args.capital, "max_pos": args.max_pos, "per_max": args.per_max,
                   "session": session},
        "status": "data_error", "status_note": note,
        "universe": {}, "sentiment": {}, "picks": [], "near_miss": [],
        "warnings": warnings, "disclaimer": "规则化筛选，仅供研究参考，不构成投资建议。",
    }
    try:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        write_json_atomic(RUNS_DIR / f"{run_id}.json", record)
        state = read_json(STATE_PATH) or {}
        state.setdefault("schema", 2)
        state.setdefault("settings", {"capital": args.capital, "max_pos": args.max_pos, "per_max": args.per_max})
        state.setdefault("fills", [])
        runs = [r for r in (state.get("runs") or [])
                if (r.get("run_id") or r.get("run_date")) != run_id]
        runs.append({"run_id": run_id, "session": session,
                     "run_date": run_date, "trade_date": trade_date,
                     "generated_at": record["generated_at"], "status": "data_error",
                     "picks_n": 0, "sentiment_score": None, "codes": [],
                     "file": f"runs/{run_id}.json"})
        runs.sort(key=lambda r: (r.get("run_date", ""), 0 if r.get("session", "close") == "close" else 1))
        state["runs"] = runs[-400:]
        state["updated"] = now.strftime("%Y-%m-%d %H:%M:%S")
        write_json_atomic(STATE_PATH, state)
    except Exception as e:
        log("[warn] 写入错误记录失败:", e)


if __name__ == "__main__":
    main()
