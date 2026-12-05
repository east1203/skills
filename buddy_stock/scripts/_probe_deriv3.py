#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测：逐合约期货K线 + QVIX 各品种覆盖（一次性探测脚本）"""
import socket

socket.setdefaulttimeout(30)
import warnings
warnings.filterwarnings("ignore")

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
NO_PROXY = {"http": None, "https": None}

print("=== 1. 新浪逐合约期货K线 ===")
for sym in ["IF2612", "IF2701", "IM2612"]:
    url = f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_{sym}=/InnerFuturesNewService.getDailyKLine?symbol={sym}"
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://finance.sina.com.cn/futures/quotes/IF0.shtml"},
                         proxies=NO_PROXY, timeout=20)
        t = r.text
        print(f"[{sym}] status={r.status_code} len={len(t)}\n  head={t[:180]!r}\n  tail={t[-160:]!r}")
    except Exception as e:
        print(f"[{sym}] ERR {type(e).__name__}: {e}")

print("\n=== 2. QVIX 各品种 ===")
import akshare as ak
for fn in ["index_option_50etf_qvix", "index_option_300etf_qvix", "index_option_500etf_qvix",
           "index_option_300index_qvix", "index_option_1000index_qvix", "index_option_cyb_qvix",
           "index_option_kcb_qvix", "index_option_100etf_qvix", "index_option_50index_qvix"]:
    try:
        df = getattr(ak, fn)()
        valid = df.dropna(subset=["close"])
        print(f"[{fn}] rows={len(df)} range={df.iloc[0,0]}~{df.iloc[-1,0]} last_valid={valid.iloc[-1,0]} close={valid.iloc[-1,4]}")
    except Exception as e:
        print(f"[{fn}] ERR {type(e).__name__}: {e}")

print("\n=== 3. optbbs 源页面新鲜度 ===")
for url in ["http://1.optbbs.com/s/vix.shtml?50ETF",
            "https://hq.sinajs.cn/list=sh000300,sh000852,sh000905,sh000016"]:
    try:
        h = {"User-Agent": UA}
        if "sinajs" in url:
            h["Referer"] = "https://finance.sina.com.cn"
        r = requests.get(url, headers=h, proxies=NO_PROXY, timeout=20)
        print(f"[{url}] len={len(r.content)} head={r.text[:200]!r}")
    except Exception as e:
        print(f"[{url}] ERR {type(e).__name__}: {e}")
