#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
510300(沪深300ETF) ATM 隐含波动率 + 25Δ偏度 · 逐日回补（T+0 新鲜）

数据源：上交所期权风险指标（每日每合约 Delta / 隐含波动率）
输出：报告/大盘择时/data/iv300_daily.csv
      列：date, iv_call_atm, iv_put_atm, iv_atm, skew25, expiry, dte
断点续传：每 50 天写盘，重跑自动跳过已有日期。
"""
import socket
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path

socket.setdefaulttimeout(30)
warnings.filterwarnings("ignore")

import pandas as pd
import requests

PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
DATA = PLATFORM / "报告" / "大盘择时" / "data"
OUT = DATA / "iv300_daily.csv"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
NO_PROXY = {"http": None, "https": None}

_lock = threading.Lock()


def log(m):
    with _lock:
        print(m, flush=True)


def third_friday(y, m):
    import calendar
    c = calendar.monthcalendar(y, m)
    fr = [w[calendar.FRIDAY] for w in c if w[calendar.FRIDAY] != 0]
    return date(y, m, fr[2])


# ---- 510300 ETF 收盘价 ----
def get_etf_close():
    url = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"
           "?symbol=sh510300&scale=240&ma=no&datalen=1023")
    r = requests.get(url, headers={"User-Agent": UA}, proxies=NO_PROXY, timeout=25)
    t = r.text
    import json
    arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
    return {datetime.strptime(it["day"], "%Y-%m-%d").date(): float(it["close"]) for it in arr}


ETF = get_etf_close()
log(f"510300 ETF closes: {len(ETF)} days")

# ---- 目标交易日 ----
factors = pd.read_csv(DATA / "factors_full.csv")
dates = [pd.Timestamp(d).date() for d in factors["date"]]
dates = [d for d in dates if d >= date(2024, 1, 2)]
log(f"trading days to cover: {len(dates)}")


def parse_month(cid):
    """从合约ID提取到期月：510300C2612A04300 -> (2026,12)"""
    try:
        s = cid[7:]  # C2612A04300 -> 2612A04300 / P2612M04300
        yy, mm = int(s[0:2]), int(s[2:4])
        return 2000 + yy, mm
    except Exception:
        return None


def atm_iv(df, d):
    """计算 510300 最近月期权 ATM IV（看涨/看跌插值平均）与 25Δ 偏度"""
    spot = ETF.get(d)
    if not spot:
        return None
    df = df.copy()
    df["month"] = df["CONTRACT_ID"].map(parse_month)
    df["cp"] = df["CONTRACT_ID"].str[6]  # 'C' or 'P'
    df["iv"] = pd.to_numeric(df["IMPLC_VOLATLTY"], errors="coerce")
    df["delta"] = pd.to_numeric(df["DELTA_VALUE"], errors="coerce")
    df = df[(df["iv"] > 0.01) & (df["iv"] < 2.0)]
    if not len(df):
        return None
    # 到期月 & 剩余天数
    df["expiry"] = [third_friday(y, m) if (y, m) else None for (y, m) in df["month"]]
    df = df.dropna(subset=["expiry"])
    df["dte"] = [(e - d).days for e in df["expiry"]]
    df = df[df["dte"] >= 5]
    if not len(df):
        return None
    # 最近月
    exp = sorted(df["expiry"].unique())[0]
    sub = df[df["expiry"] == exp]

    def interp_atm(side):
        s = sub[sub["cp"] == side].copy()
        if not len(s):
            return None
        # CONTRACT_ID 中 A/M 后的数字：如 510300C2612A04300 -> 4.300（元）
        ks = []
        for cid in s["CONTRACT_ID"]:
            import re
            m = re.search(r"[AM](\d+)$", str(cid))
            ks.append(int(m.group(1)) / 1000.0 if m else None)
        s["strike"] = ks
        s = s.dropna(subset=["strike"]).sort_values("strike")
        if not len(s):
            return None
        below = s[s["strike"] <= spot]
        above = s[s["strike"] >= spot]
        if len(below) and len(above):
            b = below.iloc[-1]
            a = above.iloc[0]
            if a["strike"] == b["strike"]:
                return float(b["iv"])
            w = (spot - b["strike"]) / (a["strike"] - b["strike"])
            return float(b["iv"] * (1 - w) + a["iv"] * w)
        return float(s.iloc[(s["strike"] - spot).abs().argmin()]["iv"])

    iv_c = interp_atm("C")
    iv_p = interp_atm("P")

    # 25 delta 偏度（看跌IV - 看涨IV）
    def iv_at_delta(side, target=0.25):
        s = sub[sub["cp"] == side].copy()
        s = s.dropna(subset=["delta"])
        if not len(s):
            return None
        s["ad"] = s["delta"].abs()
        s = s[(s["ad"] > 0.10) & (s["ad"] < 0.45)]
        if not len(s):
            return None
        return float(s.iloc[(s["ad"] - target).abs().argmin()]["iv"])

    skew = None
    p25, c25 = iv_at_delta("P"), iv_at_delta("C")
    if p25 and c25:
        skew = p25 - c25

    if iv_c is None and iv_p is None:
        return None
    ivs = [x for x in (iv_c, iv_p) if x is not None]
    return {
        "date": str(d),
        "iv_call_atm": iv_c,
        "iv_put_atm": iv_p,
        "iv_atm": sum(ivs) / len(ivs),
        "skew25": skew,
        "expiry": str(exp),
        "dte": int((exp - d).days),
        "spot": spot,
    }


def main():
    import akshare as ak
    done = set()
    rows = []
    if OUT.exists():
        old = pd.read_csv(OUT)
        rows = old.to_dict("records")
        done = set(str(x) for x in old["date"])
        log(f"resume: {len(done)} days already done")
    todo = [d for d in dates if str(d) not in done]

    def one(d):
        ds = d.strftime("%Y%m%d")
        for attempt in range(3):
            try:
                df = ak.option_risk_indicator_sse(date=ds)
                if df is None or not len(df):
                    return None
                return atm_iv(df, d)
            except Exception:
                continue
        return None

    if todo:
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(one, d): d for d in todo}
            cnt = 0
            for f in as_completed(futs):
                rec = f.result()
                cnt += 1
                if rec:
                    rows.append(rec)
                if cnt % 50 == 0:
                    log(f"fetched {cnt}/{len(todo)}")
                    pd.DataFrame(rows).sort_values("date").to_csv(OUT, index=False, encoding="utf-8-sig")
    out = pd.DataFrame(rows).sort_values("date").drop_duplicates(subset=["date"], keep="last")
    out.to_csv(OUT, index=False, encoding="utf-8-sig")
    ok = out.dropna(subset=["iv_atm"])
    log(f"saved {len(out)} rows (iv_atm valid {len(ok)}), range {ok['date'].iloc[0]} ~ {ok['date'].iloc[-1]}")
    print(out.tail(6).to_string())


if __name__ == "__main__":
    main()
