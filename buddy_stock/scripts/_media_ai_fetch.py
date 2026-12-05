# -*- coding: utf-8 -*-
"""传媒/AI应用产业看板数据抓取：腾讯实时行情 + 新浪/腾讯K线均线"""
import json, re, time, urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
OUT = Path(r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告/分析报告/产业洞察/_media_ai_quotes.json")

A_CODES = ["688111","002230","300624","300418","601360","300058","002027","301171","600556","002400",
           "300413","300251","300133","300364","603103","002739","601595","002555","002517","002558",
           "002602","603444","002624","601098","601928","600373","603533","301052"]
HK_CODES = ["00772","01024","01357","02400"]

def prefix(c):
    return ("sh" if c.startswith(("6","9")) else "bj" if c.startswith("8") else "sz") + c

def tencent_quotes(codes):
    out = {}
    for i in range(0, len(codes), 20):
        batch = codes[i:i+20]
        url = "https://qt.gtimg.cn/q=" + ",".join(batch)
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read().decode("gbk", errors="ignore")
        except Exception as e:
            print("quote batch fail", batch, e); continue
        for line in data.strip().split(";"):
            if '"' not in line: continue
            key = line.split("=")[0].split("_")[-1]
            vals = line.split('"')[1].split("~")
            if len(vals) < 47: continue
            out[key] = vals
        time.sleep(0.3)
    return out

def f(x):
    try: return float(x)
    except: return None

def parse_a(v):
    return {"name": v[1], "price": f(v[3]), "chg": f(v[32]), "turn": f(v[38]), "pe": f(v[39]),
            "mcap": f(v[45]) or f(v[44]), "pb": f(v[46]), "raw44": f(v[44]), "raw45": f(v[45])}

def parse_hk(v):
    return {"name": v[1], "price": f(v[3]), "chg": f(v[32]), "turn": f(v[38]), "pe": f(v[39]),
            "mcap": f(v[45]) or f(v[44]), "pb": f(v[46]), "raw44": f(v[44]), "raw45": f(v[45])}

def sina_kline(sym, n=130):
    url = (f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={sym}&scale=240&ma=no&datalen={n}")
    txt = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read().decode("utf-8", errors="ignore")
    try:
        arr = json.loads(txt)
    except Exception:
        txt2 = re.sub(r'([{,])(\w+):', r'\1"\2":', txt)
        arr = json.loads(txt2)
    return arr

def hk_kline(code, n=130):
    url = f"https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get?param=hk{code},day,,,{n},qfq"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15).read().decode("utf-8", errors="ignore"))
    obj = d["data"]["hk" + code]
    arr = obj.get("qfqday") or obj.get("day") or []
    return [{"day": x[0], "open": x[1], "close": x[2], "high": x[3], "low": x[4], "volume": x[5]} for x in arr]

def stats(arr):
    closes = [float(x["close"]) for x in arr if x.get("close")]
    highs = [float(x["high"]) for x in arr if x.get("high")]
    lows = [float(x["low"]) for x in arr if x.get("low")]
    if len(closes) < 20: return None
    def ma(k): return round(sum(closes[-k:]) / k, 2) if len(closes) >= k else None
    return {"last_date": arr[-1]["day"], "close": closes[-1],
            "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60),
            "hi20": round(max(highs[-20:]), 2), "lo20": round(min(lows[-20:]), 2),
            "hi60": round(max(highs[-60:]), 2), "lo60": round(min(lows[-60:]), 2),
            "hi120": round(max(highs[-120:]), 2), "lo120": round(min(lows[-120:]), 2)}

quotes = {}
qa = tencent_quotes([prefix(c) for c in A_CODES])
for c in A_CODES:
    if "sz" + c in qa: quotes[c] = parse_a(qa["sz" + c])
    elif "sh" + c in qa: quotes[c] = parse_a(qa["sh" + c])
qhk = tencent_quotes(["hk" + c for c in HK_CODES])
for c in HK_CODES:
    if "hk" + c in qhk: quotes[c] = parse_hk(qhk["hk" + c]); quotes[c]["hk"] = True

KL_A = ["300413","002027","688111","002555","002517","300058","002624","002558","300364","300251",
        "300624","301171","603103","002230","002602","603444","601098","300418"]
KL_HK = ["00772","01024","01357","02400"]
kl = {}
for c in KL_A:
    try:
        s = stats(sina_kline(prefix(c)))
        if s: kl[c] = s
    except Exception as e:
        print("kline fail", c, e)
    time.sleep(0.25)
for c in KL_HK:
    try:
        s = stats(hk_kline(c))
        if s: kl[c] = s
    except Exception as e:
        print("hk kline fail", c, e)
    time.sleep(0.3)

OUT.write_text(json.dumps({"quotes": quotes, "klines": kl, "fetched": time.strftime("%Y-%m-%d %H:%M")},
                          ensure_ascii=False, indent=1), encoding="utf-8")

print(f"quotes={len(quotes)} klines={len(kl)} -> {OUT.name}")
for c, v in quotes.items():
    k = kl.get(c, {})
    print(f"{c} {v['name'][:8]:<8} P={v['price']} CHG={v['chg']}% PE={v['pe']} PB={v['pb']} MCAP={v['mcap']} "
          f"MA20={k.get('ma20')} MA60={k.get('ma60')} HI20={k.get('hi20')} LO20={k.get('lo20')} HI60={k.get('hi60')} LO60={k.get('lo60')}")
