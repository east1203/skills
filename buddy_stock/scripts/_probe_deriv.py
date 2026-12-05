#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探测期权/期货择时数据源可用性（一次性探测脚本）"""
import json
import sys

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
TIMEOUT = 15


def probe(name, url, headers=None, head=260, tail=None):
    try:
        h = {"User-Agent": UA}
        if headers:
            h.update(headers)
        r = requests.get(url, headers=h, proxies=NO_PROXY, timeout=TIMEOUT)
        txt = r.text
        out = f"[{name}] status={r.status_code} len={len(txt)}\n  head: {txt[:head]!r}"
        if tail:
            out += f"\n  tail: {txt[-tail:]!r}"
        print(out)
        return txt
    except Exception as e:
        print(f"[{name}] ERR {type(e).__name__}: {e}")
        return None


print("=== 0. 环境 ===")
try:
    import akshare as ak
    print("akshare OK", ak.__version__)
    fns = sorted([x for x in dir(ak) if "option" in x.lower() or "qvix" in x.lower()])
    print("option fns:", fns)
except Exception as e:
    print("akshare NOT available:", e)
try:
    import pandas as pd
    print("pandas OK", pd.__version__)
except Exception as e:
    print("pandas NOT available:", e)

print("\n=== 1. QVIX 期权之家 ===")
probe("qvix_today", "http://1.85.10.55:8001/webdata/today_QVIX.js", head=500, tail=200)
probe("qvix_history", "http://1.85.10.55:8001/webdata/history_QVIX.js", head=400, tail=300)

print("\n=== 2. 新浪股指期货主力连续日K ===")
for sym in ["IF0", "IH0", "IC0", "IM0"]:
    probe(
        f"sina_fut_{sym}",
        f"https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_{sym}=/InnerFuturesNewService.getDailyKLine?symbol={sym}",
        headers={"Referer": "https://finance.sina.com.cn/futures/quotes/IF0.shtml"},
        head=220, tail=160,
    )

print("\n=== 3. 中金所持仓排名 / 日行情 ===")
probe("cffex_ccpm_IF", "http://www.cffex.com.cn/sj/ccpm/202612/02/IF.xml", head=400)
probe("cffex_hqsj", "http://www.cffex.com.cn/sj/hqsj/rtj/202612/02/index.xml", head=400)

print("\n=== 4. 新浪指数现货K线 ===")
probe(
    "sina_idx_300",
    "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData?symbol=sh000300&scale=240&ma=no&datalen=5",
    head=500,
)

print("\n=== 5. 东财期权一览(实时, m:10) ===")
probe(
    "em_option_list",
    "https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=5&po=1&np=1&fltt=2&invt=2&fid=f3&fs=m:10&fields=f12,f13,f14,f2,f3,f108,f161,f301",
    head=600,
)

print("\n=== 6. 上交所期权每日统计(网站查询) ===")
probe(
    "sse_option_stat",
    "http://query.sse.com.cn/commonQuery.do?sqlId=COMMON_SSE_ZQPZ_YSP_QQSCBLL_TJ&isPagination=false",
    headers={"Referer": "http://www.sse.com.cn/"},
    head=500,
)
probe(
    "sse_option_pcr_qvix_page",
    "http://www.sse.com.cn/market/othersdata/optiondata/",
    headers={"Referer": "http://www.sse.com.cn/"},
    head=300,
)

print("\n=== 7. 新浪期权合约行情/K线 ===")
probe("sina_opt_quote", "https://hq.sinajs.cn/list=CON_OP_10009527", headers={"Referer": "https://finance.sina.com.cn"}, head=300)
probe(
    "sina_opt_kline",
    "https://stock.finance.sina.com.cn/futures/api/openapi.php/StockOptionService.getStockOptionDailyKLine?symbol=10009527",
    headers={"Referer": "https://finance.sina.com.cn"},
    head=400,
)

print("\n=== 8. 中金所日行情 TXT 接口 ===")
probe("cffex_quote_IF", "http://www.cffex.com.cn/quote_IF.txt", head=400)
