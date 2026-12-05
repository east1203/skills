# -*- coding: utf-8 -*-
import json, re, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})

# 1) THS cxg page -> find api path
for u, ref in [("https://data.10jqka.com.cn/rank/cxg/", "https://data.10jqka.com.cn/"),
               ("https://data.10jqka.com.cn/rank/cxg/index.html", "https://data.10jqka.com.cn/")]:
    try:
        r = S.get(u, headers={"Referer": ref}, timeout=15)
        r.encoding = "gbk"
        print("PAGE", u, r.status_code, len(r.text))
        apis = set(re.findall(r'["\'](/dataapi/[^"\']+)["\']', r.text))
        print("dataapi:", list(apis)[:10])
        apis2 = set(re.findall(r'(dataapi/[a-z_/]+)', r.text))
        print("apis2:", list(apis2)[:10])
        if r.status_code == 200:
            print("head:", r.text[:300].replace("\n", " "))
    except Exception as e:
        print("PAGE FAIL", u, e)

# 2) push2ex 创新高 pool
for ep in ("getTopicCXGPool", "getTopicXGPool", "getTopicNewHighPool"):
    try:
        r = S.get("https://push2ex.eastmoney.com/" + ep,
                  params={"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
                          "Pageindex": 0, "pagesize": 5, "sort": "p:desc", "date": "20261203"},
                  timeout=12)
        print(ep, r.status_code, r.text[:200])
    except Exception as e:
        print(ep, "FAIL", e)

# 3) sina extra indices
try:
    r = S.get("https://hq.sinajs.cn/list=int_cac40,int_cac,int_stoxx50e,int_hangseng,gb_$hxc,gb_$ndx,hf_SI",
              headers={"Referer": "https://finance.sina.com.cn/"}, timeout=10)
    r.encoding = "gbk"
    print("\nsina2:", r.text)
except Exception as e:
    print("sina2 FAIL", e)

# 4) 东财 创新高/新高? datacenter report candidates
for rn in ("RPT_CXG", "RPT_STOCK_NEWHIGH", "RPT_HIGH_STOCK"):
    try:
        r = S.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
                  params={"reportName": rn, "columns": "ALL", "pageNumber": 1, "pageSize": 3,
                          "source": "WEB", "client": "WEB"}, timeout=10)
        j = r.json()
        print(rn, "ok" if j.get("result") else ("empty:" + str(j.get("message"))))
    except Exception as e:
        print(rn, "FAIL", e)
