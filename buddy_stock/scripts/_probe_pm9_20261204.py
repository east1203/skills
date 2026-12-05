# -*- coding: utf-8 -*-
import sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})
base = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
        "pageindex": 0, "pagesize": 5, "date": "20261203"}
for ep in ("getStockChanges", "getAllStockChanges", "getTopicStockChanges", "stockChanges"):
    for extra in ({"type": "high_60d"}, {"change_type": "high_60d"}, {}):
        try:
            r = S.get("https://push2ex.eastmoney.com/" + ep, params={**base, **extra}, timeout=10)
            print(ep, extra, r.status_code, (r.text or "")[:180])
        except Exception as e:
            print(ep, extra, "FAIL", e)
