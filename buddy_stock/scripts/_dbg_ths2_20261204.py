# -*- coding: utf-8 -*-
import sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
                  "Referer": "https://data.10jqka.com.cn/"})
base = {"page": 1, "limit": 5, "filter": "HS,GEM2STAR", "order_field": "330324", "order_type": "0", "date": "20261203"}
for ep in ("open_limit_pool", "lower_limit_pool", "down_limit_pool", "limit_down_pool", "zb_pool"):
    try:
        r = S.get("https://data.10jqka.com.cn/dataapi/limit_up/" + ep, params=base, timeout=12)
        txt = r.text[:160].replace("\n", " ")
        print(ep, r.status_code, txt)
    except Exception as e:
        print(ep, "FAIL", e)
