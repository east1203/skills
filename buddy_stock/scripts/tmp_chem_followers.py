# -*- coding: utf-8 -*-
"""化工涨停潮：跟风股/连板梯队/炸板率补充扫描"""
import json, re, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

STOCKS = [
    ("600500", "中化国际"), ("600579", "中化装备"), ("002549", "凯美特气"),
    ("002971", "和远气体"), ("003002", "壶化股份"), ("002783", "凯龙股份"),
    ("000525", "红太阳"), ("300641", "正丹股份"), ("301212", "联盛化学"),
    ("301518", "长华化学"), ("920304", "迪尔化工"), ("600722", "金牛化工"),
    ("601678", "滨化股份"), ("600810", "神马股份"), ("002054", "德美化工"),
    ("000545", "金浦钛业"), ("688584", "中巨芯"),
]

def sym(code):
    if code.startswith("92"):
        return "bj" + code
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    return "sz" + code

def fetch_quotes(codes):
    out = {}
    for i in range(0, len(codes), 25):
        chunk = codes[i:i+25]
        url = "https://qt.gtimg.cn/q=" + ",".join(sym(c) for c in chunk)
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=15)
            txt = r.content.decode("gbk", "ignore")
            for line in txt.split(";"):
                line = line.strip()
                if "=" not in line:
                    continue
                key = line.split("=", 1)[0].replace("v_", "")
                val = line.split("=", 1)[1].strip().strip('"')
                p = val.split("~")
                if len(p) < 6:
                    continue
                code = key[2:] if key[:2] in ("sh", "sz", "bj") else key
                try:
                    price, prev = float(p[3]), float(p[4])
                except Exception:
                    continue
                rec = {"name": p[1], "price": price, "prev": prev,
                       "chg": round((price/prev-1)*100, 2) if prev else None}
                if len(p) > 49:
                    def f(i):
                        try:
                            return float(p[i]) if p[i] not in ("", "-", "0.00") else None
                        except Exception:
                            return None
                    rec.update({"turn": f(38), "pe": f(39), "float_cap": f(44),
                                "total_cap": f(45), "pb": f(46), "vol_ratio": f(49)})
                out[code] = rec
        except Exception as e:
            print("quote err", e)
        time.sleep(0.25)
    return out

def kline(code, n=130):
    s = sym(code)
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={s}&scale=240&ma=no&datalen={n}")
    for a in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=15)
            txt = r.text.strip()
            if not txt or txt == "null":
                return None
            txt = re.sub(r"([{,])(\w+):", r'\1"\2":', txt)
            return json.loads(txt)
        except Exception:
            time.sleep(0.8 * (a + 1))
    return None

def ma(vals, n):
    return round(sum(vals[-n:]) / n, 3) if len(vals) >= n else None

def zt_count(date):
    url = ("https://push2ex.eastmoney.com/getTopicZTPool?"
           f"ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=500"
           f"&sort=fbt:asc&date={date}&_=1764000000000")
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json()
        pool = (d.get("data") or {}).get("pool") or []
        return len(pool)
    except Exception:
        return None

def zb_count(date):
    url = ("https://push2ex.eastmoney.com/getTopicZBPool?"
           f"ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=500"
           f"&sort=fbt:asc&date={date}&_=1764000000000")
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json()
        pool = (d.get("data") or {}).get("pool") or []
        return len(pool)
    except Exception:
        return None

quotes = fetch_quotes([c for c, _ in STOCKS])
rows = []
for code, name in STOCKS:
    q = quotes.get(code, {})
    row = {"code": code, "name": name, **(q or {})}
    k = kline(code)
    if k and len(k) >= 20:
        closes = [float(x["close"]) for x in k]
        highs = [float(x["high"]) for x in k]
        lows = [float(x["low"]) for x in k]
        vols = [float(x["volume"]) for x in k]
        row.update({"ma5": ma(closes, 5), "ma10": ma(closes, 10), "ma20": ma(closes, 20), "ma60": ma(closes, 60),
                    "hi20": round(max(highs[-20:]), 2), "lo20": round(min(lows[-20:]), 2),
                    "hi60": round(max(highs[-60:]), 2), "lo60": round(min(lows[-60:]), 2),
                    "ret5": round((closes[-1]/closes[-6]-1)*100, 2) if len(closes) >= 6 else None,
                    "ret20": round((closes[-1]/closes[-21]-1)*100, 2) if len(closes) >= 21 else None,
                    "vol_ratio20": round(vols[-1]/(sum(vols[-20:])/20), 2) if sum(vols[-20:]) else None})
    rows.append(row)
    time.sleep(0.2)

res = {"rows": rows, "zt_1202": zt_count("20261202"), "zt_1203": zt_count("20261203"),
       "zb_1203": zb_count("20261203")}
path = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_chem_followers.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved", path, res["zt_1202"], res["zt_1203"], res["zb_1203"])
