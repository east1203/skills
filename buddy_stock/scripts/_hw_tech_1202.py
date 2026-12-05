# -*- coding: utf-8 -*-
"""华为链关键标的 技术位 + ETF 行情核对 2026-12-02"""
import requests, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

names = {
    "sz000158": "常山北明", "sz002197": "证通电子", "sh600410": "华胜天成",
    "sz002261": "拓维信息", "sz002642": "荣联科技", "sh603496": "恒为科技",
    "sz000062": "深圳华强", "sh688636": "智明达", "sz300339": "润和软件",
    "sz301236": "软通动力", "sz000034": "神州数码", "sz000628": "高新发展",
    "sh600498": "烽火通信", "sz002152": "广电运通", "sz000938": "紫光股份",
    "sz000977": "浪潮信息", "sh603019": "中科曙光", "sz000988": "华工科技",
    "sz002281": "光迅科技", "sz002837": "英维克",
}
res = {}
for c, nm in names.items():
    try:
        u = (f"https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
             f"?symbol={c}&scale=240&ma=no&datalen=130")
        r = requests.get(u, headers={"User-Agent": UA}, timeout=12)
        arr = r.json()
        if not isinstance(arr, list) or len(arr) < 25:
            res[c] = {"name": nm, "err": "no data"}
            continue
        closes = [float(x["close"]) for x in arr]
        highs = [float(x["high"]) for x in arr]
        lows = [float(x["low"]) for x in arr]
        n = len(closes)
        def ma(k):
            return round(sum(closes[-k:]) / k, 2) if n >= k else None
        last = closes[-1]
        hi20 = max(highs[-20:]); lo20 = min(lows[-20:])
        hi60 = max(highs[-60:]) if n >= 60 else max(highs)
        lo60 = min(lows[-60:]) if n >= 60 else min(lows)
        res[c] = {
            "name": nm, "last": last,
            "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60),
            "hi20": round(hi20, 2), "lo20": round(lo20, 2),
            "hi60": round(hi60, 2), "lo60": round(lo60, 2),
            "dd_from_hi20": round((last / hi20 - 1) * 100, 1),
            "above_ma20": round((last / ma(20) - 1) * 100, 1) if ma(20) else None,
        }
    except Exception as e:
        res[c] = {"name": nm, "err": str(e)}
    time.sleep(0.22)

# ETF 行情核对（腾讯）
etfs = ["sz159995", "sz159819", "sh588170", "sh588000", "sh515880", "sh516510", "sh512480", "sh512760"]
etf_q = {}
try:
    r = requests.get("https://qt.gtimg.cn/q=" + ",".join(etfs), headers={"User-Agent": UA}, timeout=15)
    r.encoding = "gbk"
    for line in r.text.strip().split(";"):
        line = line.strip()
        if "=" not in line or '"' not in line:
            continue
        key = line.split("=")[0].strip().replace("v_", "")
        f = line.split('"')[1].split("~")
        if len(f) < 50:
            continue
        etf_q[key] = {"name": f[1], "price": float(f[3]), "pct": float(f[32]),
                      "amount_wan": float(f[37]) if f[37] else 0}
except Exception as e:
    etf_q["err"] = str(e)

out = {"tech": res, "etf": etf_q}
with open("_hw_tech.json", "w", encoding="utf-8") as fp:
    json.dump(out, fp, ensure_ascii=False, indent=1)

for c, v in res.items():
    print(c, v.get("name"), "last=", v.get("last"), "ma20=", v.get("ma20"),
          "ma60=", v.get("ma60"), "hi20=", v.get("hi20"), "lo20=", v.get("lo20"))
print("ETF:", [(k, v.get("name"), v.get("pct"), v.get("amount_wan")) for k, v in etf_q.items()])
