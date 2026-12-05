# -*- coding: utf-8 -*-
"""补充6只标的K线并合并进 _media_ai_quotes.json"""
import json, re, time, urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
OUT = Path(r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告/分析报告/产业洞察/_media_ai_quotes.json")
EXTRA = ["300133", "002739", "601595", "601928", "603533", "301052"]

def prefix(c):
    return ("sh" if c.startswith(("6","9")) else "sz") + c

def sina_kline(sym, n=130):
    url = (f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={sym}&scale=240&ma=no&datalen={n}")
    txt = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read().decode("utf-8", errors="ignore")
    try:
        return json.loads(txt)
    except Exception:
        return json.loads(re.sub(r'([{,])(\w+):', r'\1"\2":', txt))

def stats(arr):
    closes = [float(x["close"]) for x in arr if x.get("close")]
    highs = [float(x["high"]) for x in arr if x.get("high")]
    lows = [float(x["low"]) for x in arr if x.get("low")]
    if len(closes) < 20: return None
    ma = lambda k: round(sum(closes[-k:]) / k, 2) if len(closes) >= k else None
    return {"last_date": arr[-1]["day"], "close": closes[-1], "ma5": ma(5), "ma10": ma(10),
            "ma20": ma(20), "ma60": ma(60), "hi20": round(max(highs[-20:]), 2),
            "lo20": round(min(lows[-20:]), 2), "hi60": round(max(highs[-60:]), 2),
            "lo60": round(min(lows[-60:]), 2), "hi120": round(max(highs[-120:]), 2),
            "lo120": round(min(lows[-120:]), 2)}

d = json.loads(OUT.read_text(encoding="utf-8"))
for c in EXTRA:
    try:
        s = stats(sina_kline(prefix(c)))
        if s:
            d["klines"][c] = s
            print(c, "OK", s["last_date"], "MA20", s["ma20"], "MA60", s["ma60"], "HI20", s["hi20"], "LO20", s["lo20"])
    except Exception as e:
        print(c, "FAIL", e)
    time.sleep(0.3)
OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("total klines:", len(d["klines"]))
