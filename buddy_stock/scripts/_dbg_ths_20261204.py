# -*- coding: utf-8 -*-
import json, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
                  "Referer": "https://data.10jqka.com.cn/"})
r = S.get("https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool",
          params={"page": 1, "limit": 5,
                  "field": "199112,10,9001,330323,330324,330325,9002,330329,133971,133970,1968584,3475914,9003,9004",
                  "filter": "HS,GEM2STAR", "order_field": "330324", "order_type": "0", "date": "20261203"},
          timeout=15)
print(r.status_code)
j = r.json()
info = ((j.get("data") or {}).get("info") or [])
print("count:", len(info), "total:", ((j.get("data") or {}).get("page")))
if info:
    print("keys:", list(info[0].keys()))
    print(json.dumps(info[0], ensure_ascii=False)[:800])
