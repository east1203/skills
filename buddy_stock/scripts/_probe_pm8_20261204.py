# -*- coding: utf-8 -*-
import json, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})
r = S.get("https://push2ex.eastmoney.com/getTopicQSPool",
          params={"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
                  "Pageindex": 0, "pagesize": 3, "sort": "zdp:desc", "date": "20261203"},
          timeout=12)
j = r.json()
pool = ((j.get("data") or {}).get("pool")) or []
print("keys:", list(pool[0].keys()) if pool else [])
print("sample:", json.dumps(pool[:2], ensure_ascii=False))
