# -*- coding: utf-8 -*-
import json, requests, glob, os
from pathlib import Path

S = requests.Session(); S.trust_env = False
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def kline(sym, n=200):
    url = f"http://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={sym},day,,,{n}"
    j = S.get(url, headers={"User-Agent": UA}, timeout=20).json()
    rows = j["data"][sym].get("day") or j["data"][sym].get("qfqday")
    return [{"d": x[0], "o": float(x[1]), "c": float(x[2]), "h": float(x[3]),
             "l": float(x[4]), "v": float(x[5])} for x in rows]

def ma(vals, n, i):
    if i + 1 < n: return None
    return round(sum(vals[i - n + 1:i + 1]) / n, 2)

rows = kline("sh000001", 220)
closes = [x["c"] for x in rows]
data = []
for i, r in enumerate(rows[-100:]):
    j = len(rows) - 100 + i
    data.append({"d": r["d"][5:], "c": round(r["c"], 2), "v": round(r["v"] / 1e6, 2),
                 "ma20": ma(closes, 20, j), "ma60": ma(closes, 60, j)})

# 涨停/成交额序列
base = r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股盘后简报\data"
sent = []
for f in sorted(glob.glob(os.path.join(base, "2026-1*.json")))[-22:]:
    try:
        d = json.load(open(f, encoding="utf-8"))
        sh = [x for x in d["indices"] if x["name"] == "上证指数"][0]
        b = d.get("breadth", {})
        sent.append({"d": d["date"][5:], "ret": sh["ret"], "amt": round(d["total_amount"] / 1e8),
                     "zt": b.get("zt"), "up": b.get("up"), "down": b.get("down")})
    except Exception:
        pass

# 两融
d27 = json.load(open(os.path.join(base, "2026-11-27.json"), encoding="utf-8"))
margin = [{"d": x["date"][5:], "rzye": round(x["rzye"] / 1e8)} for x in d27["margin"]["hist"][-90:]]

# 持仓
hold = json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_1127_out.json", encoding="utf-8"))["holdings"]
cost = {"002415": 34.005, "300378": 34.5206, "600699": 21.8291, "300223": 95.5933,
        "01810": 22.6553, "301536": 100.2077, "000938": 22.1433, "688008": 128.6763,
        "000977": 43.765, "300661": 73.025, "300308": 396.56, "300502": 198.5}
shares = {"002415": 4000, "300378": 4100, "600699": 6100, "300223": 1200, "01810": 3600,
          "301536": 900, "000938": 3000, "688008": 400, "000977": 1000, "300661": 600,
          "300308": 100, "300502": 100}
tot_now = tot_prev = 0
for h in hold:
    c = cost.get(h["code"]); h["cost"] = c
    h["pnl"] = round((h["price"] / c - 1) * 100, 1) if c else None
    h["value"] = round(h["price"] * shares.get(h["code"], 0))
    h["prev_value"] = round(h["prev"] * shares.get(h["code"], 0))
    tot_now += h["value"]; tot_prev += h["prev_value"]
port_ret = round((tot_now / tot_prev - 1) * 100, 2)

# 板块
sectors_top = [{"name": s["name"], "ret": s["ret"]} for s in d27["sectors"]["top"]]
sectors_bottom = [{"name": s["name"], "ret": s["ret"]} for s in d27["sectors"]["bottom"][:6]]

out = {"index": data, "sent": sent, "margin": margin, "holdings": hold,
       "port_ret": port_ret, "sectors_top": sectors_top, "sectors_bottom": sectors_bottom,
       "etf": {"d1": 411.7, "d5": 1067.0, "d20": 4575.5, "cum": 7834.0},
       "global": d27["global"]}
json.dump(out, open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_1127_js.json", "w", encoding="utf-8"), ensure_ascii=False)
print("portfolio weighted ret", port_ret, "% ; value", tot_now)
print("index points", len(data), "sent", len(sent), "margin", len(margin))
for h in sorted(hold, key=lambda x: -x["pct"]):
    print(h["name"], h["pct"], "pnl%", h["pnl"], "value", h["value"])
