# -*- coding: utf-8 -*-
import sys, json
sys.stdout.reconfigure(encoding="utf-8")
import holdings_guide as hg
for fn in (hg.fetch_kline_symbol, hg.fetch_kline_sina, hg.fetch_kline_em):
    try:
        rows = fn("sh000001", 30)
        print(fn.__name__, len(rows), rows[-1]["date"] if rows else None)
    except Exception as e:
        print(fn.__name__, "FAIL", e)
print("resolve:", hg._resolve_market_day("2026-12-04")[:3])
print("pool THS 12-04:", hg._fetch_pool("ZT", "2026-12-04")[1:])
print("pool THS 12-03:", hg._fetch_pool("ZT", "2026-12-03")[1:])
