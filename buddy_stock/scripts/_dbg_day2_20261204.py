# -*- coding: utf-8 -*-
import sys, requests, json
sys.stdout.reconfigure(encoding="utf-8")
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"})
for d in ("20261203", "20261204"):
    r = S.get("https://push2ex.eastmoney.com/getTopicZTPool",
              params={"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt", "Pageindex": 0,
                      "pagesize": 5, "sort": "fbt:asc", "date": d}, timeout=15)
    j = r.json()
    data = j.get("data") or {}
    pool = data.get("pool") or []
    print(d, "rc", j.get("rc"), "tc", data.get("tc"), "qdate", data.get("qdate"),
          "first", [(x.get("n"), x.get("zdp"), x.get("lbc"), x.get("fbt")) for x in pool[:3]])
