# -*- coding: utf-8 -*-
"""ETF 技术位核对"""
import requests, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
etfs = {"sh588000": "科创50ETF华夏", "sh515880": "通信ETF国泰", "sh516510": "云计算ETF易方达",
        "sz159995": "芯片ETF华夏", "sz159819": "人工智能ETF易方达", "sh588170": "科创半导体ETF华夏",
        "sh512480": "半导体ETF国联安", "sh512760": "芯片ETF国泰"}
res = {}
for c, nm in etfs.items():
    try:
        u = (f"https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
             f"?symbol={c}&scale=240&ma=no&datalen=90")
        r = requests.get(u, headers={"User-Agent": UA}, timeout=12)
        arr = r.json()
        closes = [float(x["close"]) for x in arr]
        n = len(closes)
        ma = lambda k: round(sum(closes[-k:]) / k, 3) if n >= k else None
        res[c] = {"name": nm, "last": closes[-1], "ma20": ma(20), "ma60": ma(60),
                  "hi20": round(max(closes[-20:]), 3), "lo20": round(min(closes[-20:]), 3)}
    except Exception as e:
        res[c] = {"name": nm, "err": str(e)}
    time.sleep(0.2)
json.dump(res, open("_hw_etf.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(k, v.get("name"), v.get("last"), "MA20", v.get("ma20"), "MA60", v.get("ma60"), "hi20", v.get("hi20"))
