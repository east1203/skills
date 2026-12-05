# -*- coding: utf-8 -*-
"""2026-12-03 化工板块收盘扫描：行情+均线+题材分组"""
import json, re, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

STOCKS = [
    # 指数
    ("000001", "上证指数", "INDEX"), ("399001", "深证成指", "INDEX"), ("399006", "创业板指", "INDEX"), ("000688", "科创50", "INDEX"),
    # ETF
    ("159870", "化工ETF鹏华", "ETF"), ("516020", "化工ETF华宝", "ETF"), ("512660", "军工ETF国泰", "ETF"),
    ("159995", "芯片ETF华夏", "ETF"), ("588170", "科创半导体ETF", "ETF"),
    # 特化/民爆
    ("002226", "江南化工", "特化/民爆"), ("002246", "北化股份", "特化/民爆"),
    ("002096", "易普力", "特化/民爆"), ("002683", "广东宏大", "特化/民爆"),
    ("002037", "保利联合", "特化/民爆"), ("002497", "雅化集团", "特化/民爆"),
    ("603227", "雪峰科技", "特化/民爆"), ("000519", "中兵红箭", "特化/民爆"),
    # 电子特气/电子化学品
    ("688268", "华特气体", "电子特气"), ("688146", "中船特气", "电子特气"),
    ("002409", "雅克科技", "电子特气"), ("300346", "南大光电", "电子特气"),
    ("600378", "昊华科技", "电子特气"), ("688106", "金宏气体", "电子特气"),
    ("300655", "晶瑞电材", "电子特气"), ("603650", "彤程新材", "电子特气"),
    ("300236", "上海新阳", "电子特气"), ("688019", "安集科技", "电子特气"),
    ("300054", "鼎龙股份", "电子特气"),
    # 氟化工/制冷剂
    ("600160", "巨化股份", "氟化工"), ("603379", "三美股份", "氟化工"),
    ("002407", "多氟多", "氟化工"), ("605020", "永和股份", "氟化工"),
    ("002915", "中欣氟材", "氟化工"),
    # 磷化工
    ("600096", "云天化", "磷化工"), ("600141", "兴发集团", "磷化工"),
    ("002312", "川发龙蟒", "磷化工"), ("002895", "川恒股份", "磷化工"),
    ("000902", "新洋丰", "磷化工"), ("600470", "六国化工", "磷化工"),
    # 钛白粉/纯碱
    ("002601", "龙佰集团", "钛白粉/纯碱"), ("002145", "中核钛白", "钛白粉/纯碱"),
    ("000683", "远兴能源", "钛白粉/纯碱"), ("600409", "三友化工", "钛白粉/纯碱"),
    ("600328", "中盐化工", "钛白粉/纯碱"),
    # 农化
    ("600486", "扬农化工", "农化"), ("002258", "利尔化学", "农化"),
    ("600596", "新安股份", "农化"), ("000553", "安道麦A", "农化"),
    # 大化工/聚氨酯/炼化
    ("600309", "万华化学", "大化工"), ("600426", "华鲁恒升", "大化工"),
    ("600989", "宝丰能源", "大化工"), ("002648", "卫星化学", "大化工"),
    ("600346", "恒力石化", "大化工"), ("000301", "东方盛虹", "大化工"),
    ("601233", "桐昆股份", "大化工"), ("603225", "新凤鸣", "大化工"),
    ("600143", "金发科技", "大化工"), ("002250", "联化科技", "大化工"),
    # 航空材料/新材料
    ("600862", "中航高科", "新材料"), ("300699", "光威复材", "新材料"),
    ("300777", "中简科技", "新材料"), ("300487", "蓝晓科技", "新材料"),
]

def sym(code):
    if code.startswith(("000001", "000688")):
        return "sh" + code
    if code.startswith(("399",)):
        return "sz" + code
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
                rec = {"name": p[1], "price": price, "prev": prev,
                       "chg": round((price/prev-1)*100, 2) if prev else None}
                if len(p) > 49:
                    def f(i):
                        try:
                            return float(p[i]) if p[i] not in ("", "-", "0.00") else None
                        except Exception:
                            return None
                    rec.update({"turn": f(38), "pe": f(39), "amplitude": f(43),
                                "float_cap": f(44), "total_cap": f(45), "pb": f(46),
                                "vol_ratio": f(49)})
                out[code] = rec
        except Exception as e:
            print("quote err", e)
        time.sleep(0.25)
    return out

def fetch_kline(code, n=140):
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
            return json.loads(txt)
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return None

def ma(vals, n):
    return round(sum(vals[-n:]) / n, 3) if len(vals) >= n else None

quotes = fetch_quotes([c for c, _, _ in STOCKS])
rows = []
for code, name, theme in STOCKS:
    q = quotes.get(code, {})
    row = {"code": code, "name": name, "theme": theme, **(q or {})}
    if theme not in ("INDEX", "ETF"):
        k = fetch_kline(code)
        if k and len(k) >= 20:
            closes = [float(x["close"]) for x in k]
            highs = [float(x["high"]) for x in k]
            lows = [float(x["low"]) for x in k]
            vols = [float(x["volume"]) for x in k]
            row["last_date"] = k[-1]["day"]
            row["ma5"] = ma(closes, 5); row["ma10"] = ma(closes, 10)
            row["ma20"] = ma(closes, 20); row["ma60"] = ma(closes, 60)
            row["hi20"] = round(max(highs[-20:]), 3); row["lo20"] = round(min(lows[-20:]), 3)
            row["hi60"] = round(max(highs[-60:]), 3); row["lo60"] = round(min(lows[-60:]), 3)
            row["ret5"] = round((closes[-1]/closes[-6]-1)*100, 2) if len(closes) >= 6 else None
            row["ret20"] = round((closes[-1]/closes[-21]-1)*100, 2) if len(closes) >= 21 else None
            row["ret60"] = round((closes[-1]/closes[-61]-1)*100, 2) if len(closes) >= 61 else None
            row["chg_last6"] = [round((closes[i]/closes[i-1]-1)*100, 2) for i in range(len(closes)-6, len(closes))]
            row["vol_today"] = vols[-1]
            row["vol_ma20"] = round(sum(vols[-20:]) / 20, 0)
            row["vol_ratio20"] = round(vols[-1] / (sum(vols[-20:]) / 20), 2) if sum(vols[-20:]) else None
        rows.append(row)
        time.sleep(0.2)

# 题材聚合
themes = {}
for r in rows:
    if r["theme"] in ("INDEX", "ETF"):
        continue
    t = r["theme"]
    d = themes.setdefault(t, {"n": 0, "chgs": [], "up": 0, "limitup": 0, "turn": []})
    d["n"] += 1
    if r.get("chg") is not None:
        d["chgs"].append(r["chg"])
        if r["chg"] > 0: d["up"] += 1
        if r["chg"] >= 9.8: d["limitup"] += 1
    if r.get("turn") is not None:
        d["turn"].append(r["turn"])
for t, d in themes.items():
    d["avg"] = round(sum(d["chgs"])/len(d["chgs"]), 2) if d["chgs"] else None
    d["max"] = round(max(d["chgs"]), 2) if d["chgs"] else None
    d["min"] = round(min(d["chgs"]), 2) if d["chgs"] else None
    d["turn_avg"] = round(sum(d["turn"])/len(d["turn"]), 2) if d["turn"] else None
    d.pop("chgs"); d.pop("turn")

out = {"generated": "2026-12-03 18:40", "rows": rows, "themes": themes}
path = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_chem_scan_1203.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("saved", path, "rows", len(rows))
