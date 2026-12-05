# -*- coding: utf-8 -*-
"""临时扫描：特种化工央企相关标的行情+均线"""
import json, re, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

STOCKS = [
    ("002226", "江南化工"), ("002246", "北化股份"),
    ("002096", "易普力"), ("002683", "广东宏大"), ("002497", "雅化集团"),
    ("002037", "保利联合"), ("603227", "雪峰科技"), ("000519", "中兵红箭"),
    ("600435", "北方导航"), ("600184", "光电股份"), ("600967", "内蒙一机"),
    ("600343", "航天动力"), ("600501", "航天晨光"), ("002389", "航天彩虹"),
    ("688268", "华特气体"), ("688146", "中船特气"), ("300346", "南大光电"),
    ("002409", "雅克科技"), ("688106", "金宏气体"), ("600378", "昊华科技"),
    ("300655", "晶瑞电材"), ("300236", "上海新阳"), ("603650", "彤程新材"),
    ("600862", "中航高科"), ("300699", "光威复材"), ("300777", "中简科技"),
    ("301238", "瑞泰新材"), ("603010", "万盛股份"), ("603181", "皇马科技"),
    ("688157", "松井股份"),
    ("512660", "军工ETF"), ("512810", "国防军工ETF"), ("159870", "化工ETF"),
    ("516020", "半导体材料ETF"), ("159995", "芯片ETF"), ("588170", "科创半导体ETF"),
]

def sym(code):
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    if code.startswith("8"):
        return "bj" + code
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
                if price <= 0:
                    continue
                rec = {"name": p[1], "price": price, "prev": prev,
                       "chg": round((price/prev-1)*100, 2) if prev else None}
                if len(p) > 46:
                    def f(i):
                        try:
                            return float(p[i]) if p[i] not in ("", "-", "0.00") else None
                        except Exception:
                            return None
                    rec.update({"turn": f(38), "pe": f(39), "float_cap": f(44),
                                "total_cap": f(45), "pb": f(46) if p[46] not in ("", "-") else None})
                out[code] = rec
        except Exception as e:
            print("quote err", e)
        time.sleep(0.3)
    return out

def fetch_kline(code, n=130):
    s = sym(code)
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           f"CN_MarketData.getKLineData?symbol={s}&scale=240&ma=no&datalen={n}")
    for attempt in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=15)
            txt = r.text.strip()
            if not txt or txt == "null":
                return None
            txt = re.sub(r"([{,])(\w+):", r'\1"\2":', txt)
            arr = json.loads(txt)
            return arr
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return None

def ma(vals, n):
    if len(vals) < n:
        return None
    return round(sum(vals[-n:]) / n, 3)

quotes = fetch_quotes([c for c, _ in STOCKS])
results = []
for code, name in STOCKS:
    q = quotes.get(code, {})
    k = fetch_kline(code)
    row = {"code": code, "name": name, **(q or {})}
    if k and len(k) >= 20:
        closes = [float(x["close"]) for x in k]
        highs = [float(x["high"]) for x in k]
        lows = [float(x["low"]) for x in k]
        row["last_date"] = k[-1]["day"]
        row["ma5"] = ma(closes, 5); row["ma10"] = ma(closes, 10)
        row["ma20"] = ma(closes, 20); row["ma60"] = ma(closes, 60)
        row["hi20"] = round(max(highs[-20:]), 3)
        row["lo20"] = round(min(lows[-20:]), 3)
        row["hi60"] = round(max(highs[-60:]), 3)
        row["lo60"] = round(min(lows[-60:]), 3)
        row["ret5"] = round((closes[-1]/closes[-6]-1)*100, 2) if len(closes) >= 6 else None
        row["ret20"] = round((closes[-1]/closes[-21]-1)*100, 2) if len(closes) >= 21 else None
        row["ret60"] = round((closes[-1]/closes[-61]-1)*100, 2) if len(closes) >= 61 else None
        row["chg_last10"] = [round((closes[i]/closes[i-1]-1)*100, 2) for i in range(len(closes)-10, len(closes))]
        row["vol_last5"] = [float(x["volume"]) for x in k[-5:]]
        row["vol_ma20"] = round(sum(float(x["volume"]) for x in k[-20:]) / 20, 0)
    results.append(row)
    time.sleep(0.25)

out_path = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_techchem_scan.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("saved", out_path, "rows", len(results))
