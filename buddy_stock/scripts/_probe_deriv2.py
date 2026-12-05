#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测 akshare 期权接口：QVIX / 每日统计 / 风险指标（一次性探测脚本）"""
import inspect
import socket
import traceback

socket.setdefaulttimeout(30)

try:
    import akshare as ak
    print("akshare", ak.__version__)
except Exception as e:
    print("no akshare:", e)
    raise SystemExit(1)


def src(fn_name, maxlen=1200):
    try:
        fn = getattr(ak, fn_name)
        s = inspect.getsource(fn)
        print(f"\n--- source {fn_name} ---\n{s[:maxlen]}")
    except Exception as e:
        print(f"src {fn_name} ERR {e}")


# 1) QVIX 源码 + 实测
src("index_option_50etf_qvix", 900)
try:
    df = ak.index_option_50etf_qvix()
    print("\n[50etf_qvix] shape:", df.shape, "cols:", list(df.columns))
    print(df.head(3).to_string())
    print(df.tail(3).to_string())
except Exception:
    traceback.print_exc()

try:
    df = ak.index_option_1000index_qvix()
    print("\n[1000index_qvix] shape:", df.shape, "cols:", list(df.columns))
    print("head date:", df.iloc[0, 0] if len(df) else None, "tail date:", df.iloc[-1, 0] if len(df) else None)
except Exception:
    traceback.print_exc()

# 2) 期权每日统计（SSE / SZSE）
src("option_daily_stats_sse", 1500)
for d in ("20261202", "20251201"):
    try:
        df = ak.option_daily_stats_sse(date=d)
        print(f"\n[sse_stats {d}] shape:", df.shape, "cols:", list(df.columns))
        print(df.head(4).to_string())
    except Exception as e:
        print(f"[sse_stats {d}] ERR {type(e).__name__}: {e}")

src("option_daily_stats_szse", 1500)
try:
    df = ak.option_daily_stats_szse(date="20261202")
    print("\n[szse_stats] shape:", df.shape, "cols:", list(df.columns))
    print(df.head(3).to_string())
except Exception as e:
    print("[szse_stats] ERR", type(e).__name__, e)

# 3) SSE 风险指标
src("option_risk_indicator_sse", 900)
try:
    df = ak.option_risk_indicator_sse(date="20261202")
    print("\n[risk_indicator] shape:", df.shape, "cols:", list(df.columns))
    print(df.head(6).to_string())
except Exception as e:
    print("[risk_indicator] ERR", type(e).__name__, e)

# 4) CFFEX 月度历史数据 zip 探测
import requests
NO_PROXY = {"http": None, "https": None}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
for url in [
    "http://www.cffex.com.cn/sj/hqsj/rtj/202611/202611.zip",
    "http://www.cffex.com.cn/sj/hqsj/rtj/202611/202611.csv",
    "http://www.cffex.com.cn/quote_IM.txt",
]:
    try:
        r = requests.get(url, headers={"User-Agent": UA}, proxies=NO_PROXY, timeout=20)
        print(f"\n[{url}] status={r.status_code} len={len(r.content)} head={r.content[:120]!r}")
    except Exception as e:
        print(f"\n[{url}] ERR {type(e).__name__}: {e}")
