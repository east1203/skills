# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding="utf-8")
import requests
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
params = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt", "Pageindex": 0,
          "pagesize": 600, "sort": "fbt:asc", "date": "20261203"}
# A: explicit proxies None, no trust_env
s1 = requests.Session(); s1.headers.update({"User-Agent": UA})
r1 = s1.get("https://push2ex.eastmoney.com/getTopicZTPool", params=params, timeout=15,
           proxies={"http": None, "https": None})
print("A", r1.status_code, r1.text[:220])
# B: trust_env False, no proxies arg
s2 = requests.Session(); s2.trust_env = False; s2.headers.update({"User-Agent": UA})
r2 = s2.get("https://push2ex.eastmoney.com/getTopicZTPool", params=params, timeout=15)
print("B", r2.status_code, r2.text[:220])
# C: with referer
r3 = s1.get("https://push2ex.eastmoney.com/getTopicZTPool", params=params, timeout=15,
           proxies={"http": None, "https": None}, headers={"Referer": "https://quote.eastmoney.com/"})
print("C", r3.status_code, r3.text[:220])
