#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
大盘择时数据缓存构建（一次性/可重复执行，幂等）

产出（报告/大盘择时/data/）：
  index_daily.csv     指数日线（沪深300/上证/上证50/中证500/中证1000）
  qvix_daily.csv      QVIX 波动率指数历史（50ETF/300ETF/500ETF/创业板/科创50）
  contracts_raw.json  逐合约期货日K原始数据（IF/IH/IC/IM，覆盖 2023-12 ~ 2027-06）
  basis_daily.csv     日频基差（年化）+ 各品种合计持仓量/主力成交量
  option_daily.csv    期权每日统计（沪深两所 PCR，2024-01 起）

用法: py _build_deriv_cache.py [--force]
"""
import argparse
import json
import math
import re
import socket
import sys
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from pathlib import Path

socket.setdefaulttimeout(30)
warnings.filterwarnings("ignore")

import pandas as pd
import requests

PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
DATA = PLATFORM / "报告" / "大盘择时" / "data"
DATA.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
HEAD = {"User-Agent": UA}

INDEXES = {
    "sh000300": "沪深300",
    "sh000001": "上证指数",
    "sh000016": "上证50",
    "sh000905": "中证500",
    "sh000852": "中证1000",
}
FUT_INDEX = {"IF": "sh000300", "IH": "sh000016", "IC": "sh000905", "IM": "sh000852"}
PRODUCTS = ["IF", "IH", "IC", "IM"]

_start = date(2024, 1, 1)
_today = date.today()
# 合约覆盖：回测起点前一年 ~ 未来两个季月
MONTHS = []
y, m = 2023, 12
while (y, m) <= (2027, 6):
    MONTHS.append((y, m))
    m += 1
    if m > 12:
        y, m = y + 1, 1

_print_lock = threading.Lock()


def log(msg):
    with _print_lock:
        print(msg, flush=True)


def third_friday(y, m):
    import calendar
    c = calendar.monthcalendar(y, m)
    fridays = [w[calendar.FRIDAY] for w in c if w[calendar.FRIDAY] != 0]
    return date(y, m, fridays[2])


def get(url, referer=None, timeout=25):
    h = dict(HEAD)
    if referer:
        h["Referer"] = referer
    return requests.get(url, headers=h, proxies=NO_PROXY, timeout=timeout)


# ---------------- 1. 指数日线 ----------------
def fetch_indexes():
    path = DATA / "index_daily.csv"
    rows = {}
    for code, name in INDEXES.items():
        url = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"
               f"?symbol={code}&scale=240&ma=no&datalen=1023")
        try:
            t = get(url).text
            arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
            for it in arr:
                rows.setdefault(it["day"], {})[code] = float(it["close"])
            log(f"[index] {name} {len(arr)} rows, {arr[0]['day']}~{arr[-1]['day']}")
        except Exception as e:
            log(f"[index] {name} ERR {e}")
    df = pd.DataFrame([{"date": d, **v} for d, v in sorted(rows.items())])
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


# ---------------- 2. QVIX ----------------
def fetch_qvix():
    import akshare as ak
    fns = {
        "qvix_50etf": ak.index_option_50etf_qvix,
        "qvix_300etf": ak.index_option_300etf_qvix,
        "qvix_500etf": ak.index_option_500etf_qvix,
        "qvix_cyb": ak.index_option_cyb_qvix,
        "qvix_kcb": ak.index_option_kcb_qvix,
    }
    merged = {}
    for name, fn in fns.items():
        try:
            df = fn()
            df = df.dropna(subset=["close"])
            df = df[df["close"] > 0]
            for _, r in df.iterrows():
                merged.setdefault(str(r["date"]), {})[name] = float(r["close"])
            log(f"[qvix] {name} {len(df)} rows, {df.iloc[0]['date']}~{df.iloc[-1]['date']}")
        except Exception as e:
            log(f"[qvix] {name} ERR {e}")
    df = pd.DataFrame([{"date": d, **v} for d, v in sorted(merged.items())])
    df.to_csv(DATA / "qvix_daily.csv", index=False, encoding="utf-8-sig")
    return df


# ---------------- 3. 逐合约期货K线 ----------------
def fetch_contracts(force=False):
    path = DATA / "contracts_raw.json"
    if path.exists() and not force:
        raw = json.loads(path.read_text(encoding="utf-8"))
        log(f"[contracts] reuse cache {len(raw)} contracts")
        return raw
    raw = {}
    tasks = []
    for p in PRODUCTS:
        for (yy, mm) in MONTHS:
            tasks.append(f"{p}{yy % 100:02d}{mm:02d}")

    def one(sym):
        url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_"
               f"{sym}=/InnerFuturesNewService.getDailyKLine?symbol={sym}")
        for _ in range(3):
            try:
                t = get(url, referer="https://finance.sina.com.cn/futures/quotes/IF0.shtml").text
                s, e = t.index("("), t.rindex(")")
                arr = json.loads(t[s + 1: e])
                if not arr:
                    return sym, None
                out = [{"d": it["d"], "c": float(it["c"]), "v": float(it["v"]), "p": float(it["p"])} for it in arr]
                return sym, out
            except Exception:
                continue
        return sym, None

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(one, s): s for s in tasks}
        done = 0
        for f in as_completed(futs):
            sym, arr = f.result()
            done += 1
            if arr:
                raw[sym] = arr
    log(f"[contracts] fetched {len(raw)}/{len(tasks)} symbols")
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    return raw


def build_basis(raw, idx_df):
    idx_df = idx_df.copy()
    idx_df["date"] = pd.to_datetime(idx_df["date"]).dt.date
    idx_close = {r["date"]: r for _, r in idx_df.iterrows()}
    dates = sorted(idx_close.keys())
    expiry = {}
    for (yy, mm) in MONTHS:
        expiry[(yy, mm)] = third_friday(yy, mm)

    def front_month(d):
        for (yy, mm) in MONTHS:
            if expiry[(yy, mm)] >= d:
                return (yy, mm)
        return None

    # 预解析各合约按日索引
    parsed = {}
    for sym, arr in raw.items():
        p = sym[:2]
        parsed[sym] = {datetime.strptime(it["d"], "%Y-%m-%d").date(): it for it in arr}

    months_by_product = MONTHS[:]
    out_rows = []
    for d in dates:
        if d < _start:
            continue
        row = {"date": d}
        for p in PRODUCTS:
            fm = front_month(d)
            if not fm:
                continue
            fsym = f"{p}{fm[0] % 100:02d}{fm[1]:02d}"
            contr = parsed.get(fsym, {}).get(d)
            idx_code = FUT_INDEX[p]
            idx_px = idx_close[d].get(idx_code)
            if contr and idx_px:
                exp = expiry[fm]
                dte = max((exp - d).days, 1)
                basis = contr["c"] / idx_px - 1.0
                row[f"{p.lower()}_basis"] = basis * 100  # %
                row[f"{p.lower()}_basis_ann"] = basis * 365.0 / dte * 100  # 年化 %
                row[f"{p.lower()}_dte"] = dte
                row[f"{p.lower()}_front_vol"] = contr["v"]
                row[f"{p.lower()}_front_oi"] = contr["p"]
            # 合计持仓量（所有在交易合约）
            oi_total, vol_total = 0.0, 0.0
            for (yy, mm) in months_by_product:
                sym = f"{p}{yy % 100:02d}{mm:02d}"
                it = parsed.get(sym, {}).get(d)
                if it:
                    oi_total += it["p"]
                    vol_total += it["v"]
            if oi_total > 0:
                row[f"{p.lower()}_oi_total"] = oi_total
                row[f"{p.lower()}_vol_total"] = vol_total
        out_rows.append(row)
    df = pd.DataFrame(out_rows)
    df.to_csv(DATA / "basis_daily.csv", index=False, encoding="utf-8-sig")
    log(f"[basis] {len(df)} rows -> basis_daily.csv")
    return df


# ---------------- 4. 期权每日统计（SSE+SZSE PCR） ----------------
def fetch_option_daily(idx_df):
    path = DATA / "option_daily.csv"
    import akshare as ak

    dates = [d for d in pd.to_datetime(idx_df["date"]).dt.date if d >= _start]
    existing = {}
    if path.exists():
        try:
            old = pd.read_csv(path)
            for _, r in old.iterrows():
                existing[str(r["date"])[:10]] = r.to_dict()
        except Exception:
            pass
    todo = [d for d in dates if str(d) not in existing]
    log(f"[opt] total {len(dates)} trading days, need fetch {len(todo)}")

    def one(d):
        ds = d.strftime("%Y%m%d")
        rec = {"date": str(d)}
        try:
            sse = ak.option_daily_stats_sse(date=ds)
            if sse is not None and len(sse):
                for _, r in sse.iterrows():
                    code = str(r["合约标的代码"])
                    call_v = float(r["认购成交量"]); put_v = float(r["认沽成交量"])
                    call_oi = float(r["未平仓认购合约数"]); put_oi = float(r["未平仓认沽合约数"])
                    rec[f"sse_{code}_call_vol"] = call_v
                    rec[f"sse_{code}_put_vol"] = put_v
                    rec[f"sse_{code}_call_oi"] = call_oi
                    rec[f"sse_{code}_put_oi"] = put_oi
                rec["sse_ok"] = 1
        except Exception:
            rec["sse_ok"] = 0
        try:
            szse = ak.option_daily_stats_szse(date=ds)
            if szse is not None and len(szse):
                for _, r in szse.iterrows():
                    code = str(r["合约标的代码"])
                    call_v = float(str(r["认购成交量"]).replace(",", ""))
                    put_v = float(str(r["认沽成交量"]).replace(",", ""))
                    call_oi = float(str(r["未平仓认购合约数"]).replace(",", ""))
                    put_oi = float(str(r["未平仓认沽合约数"]).replace(",", ""))
                    rec[f"szse_{code}_call_vol"] = call_v
                    rec[f"szse_{code}_put_vol"] = put_v
                    rec[f"szse_{code}_call_oi"] = call_oi
                    rec[f"szse_{code}_put_oi"] = put_oi
                rec["szse_ok"] = 1
        except Exception:
            rec["szse_ok"] = 0
        return rec

    results = list(existing.values())
    if todo:
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = {ex.submit(one, d): d for d in todo}
            done = 0
            for f in as_completed(futs):
                rec = f.result()
                results.append(rec)
                done += 1
                if done % 50 == 0:
                    log(f"[opt] fetched {done}/{len(todo)}")
    df = pd.DataFrame(results).sort_values("date")
    # 去重（date 为准）
    df = df.drop_duplicates(subset=["date"], keep="last")
    df.to_csv(path, index=False, encoding="utf-8-sig")
    ok = int(df.get("sse_ok", pd.Series(dtype=float)).fillna(0).sum())
    log(f"[opt] {len(df)} rows -> option_daily.csv (sse_ok={ok})")
    return df


def main():
    force = "--force" in sys.argv
    log(f"== 构建大盘择时缓存 == {_today}")
    idx = fetch_indexes()
    fetch_qvix()
    raw = fetch_contracts(force=force)
    build_basis(raw, idx)
    fetch_option_daily(idx)
    log("== done ==")


if __name__ == "__main__":
    main()
