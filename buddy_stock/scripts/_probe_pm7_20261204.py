# -*- coding: utf-8 -*-
import json, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})

# clist fid=f109 (历史新高?) 全A
p = {"po": 1, "np": 1, "fltt": 2, "invt": 2, "fid": "f109", "pn": 1, "pz": 15,
     "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
     "fields": "f2,f3,f12,f14,f15,f16,f17,f18,f24,f25,f104,f105,f109,f110,f111"}
try:
    d = S.get("https://push2.eastmoney.com/api/qt/clist/get", params=p, timeout=15,
              headers={"Referer": "https://quote.eastmoney.com/"}).json()
    data = d.get("data") or {}
    rows = data.get("diff") or []
    print("total:", data.get("total"))
    for x in rows[:8]:
        print(x)
except Exception as e:
    print("clist FAIL", e)

# 强势股池 getTopicQSPool? 试探
for ep in ("getTopicQSPool", "getTopicStrongPool", "getTopicCXGPool"):
    try:
        r = S.get("https://push2ex.eastmoney.com/" + ep,
                  params={"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
                          "Pageindex": 0, "pagesize": 5, "sort": "zdp:desc", "date": "20261203"},
                  timeout=12)
        print(ep, r.status_code, (r.text or "")[:160])
    except Exception as e:
        print(ep, "FAIL", e)
