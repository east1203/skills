# -*- coding: utf-8 -*-
"""利安隆300596 2026-12-04 刷新：实时行情 + 日K(前复权) + 均线/52周/波段点"""
import requests, json, io, sys
from datetime import datetime
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

CODE = "sz300596"
UA = {"User-Agent": "Mozilla/5.0"}
out = {"fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

# ---- 1. 实时/收盘行情 ----
try:
    r = requests.get(f"https://qt.gtimg.cn/q={CODE}", timeout=10, headers=UA)
    r.encoding = "gbk"
    f = r.text.split("=",1)[1].strip().strip('";').split("~")
    def g(i):
        try: return float(f[i])
        except: return None
    q = {
        "name": f[1], "code": f[2], "price": g(3), "prev": g(4), "open": g(5),
        "high": g(33), "low": g(34), "pct": g(32), "change": g(31),
        "amount_wan": g(37),           # 成交额(万)
        "turnover": g(38),             # 换手率 %
        "pe_ttm": g(39), "amplitude": g(43),
        "float_mktcap": g(44),         # 流通市值(亿)
        "total_mktcap": g(45),         # 总市值(亿)
        "pb": g(46),
        "volratio": g(49),
        "high52": g(68), "low52": g(69) if len(f)>69 else None,
        "time": f[30] if len(f)>30 else None,
    }
    out["quote"] = q
except Exception as e:
    out["quote_err"] = str(e)

# ---- 2. 日K 前复权 ----
kl = []
try:
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={CODE},day,,,320,qfq"
    r = requests.get(url, timeout=12, headers=UA)
    j = r.json()
    data = j["data"][CODE]
    arr = data.get("qfqday") or data.get("day")
    for row in arr:
        # [date, open, close, high, low, volume]
        kl.append({"d": row[0], "o": float(row[1]), "c": float(row[2]),
                   "h": float(row[3]), "l": float(row[4]), "v": float(row[5])})
    out["kline_n"] = len(kl)
except Exception as e:
    out["kline_err"] = str(e)

# ---- 3. 均线/统计 ----
def ma(n):
    if len(kl) < n: return None
    return round(sum(x["c"] for x in kl[-n:]) / n, 2)

if kl:
    closes = [x["c"] for x in kl]
    out["ma"] = {"MA5": ma(5), "MA10": ma(10), "MA20": ma(20), "MA60": ma(60), "MA120": ma(120)}
    # 近250日(约52周)高/低(收盘)
    recent = kl[-250:] if len(kl) >= 250 else kl
    hi = max(recent, key=lambda x: x["c"]); lo = min(recent, key=lambda x: x["c"])
    out["wk52"] = {"hi": hi["c"], "hi_date": hi["d"], "lo": lo["c"], "lo_date": lo["d"]}
    # 最近8日
    out["last8"] = [{"d":x["d"],"c":x["c"],"pct":round((x["c"]/kl[i-1]["c"]-1)*100,2) if i>0 else None,"v":x["v"]} for i,x in enumerate(kl) if i>=len(kl)-8]
    # 2026年内关键点(用于绘图，抽稀)
    y2026 = [x for x in kl if x["d"] >= "2026-01-01"]
    if y2026:
        out["y2026_first"] = y2026[0]["d"]; out["y2026_first_c"] = y2026[0]["c"]
        # 找2026高低
        h26 = max(y2026, key=lambda x:x["c"]); l26 = min(y2026, key=lambda x:x["c"])
        out["y2026_hi"] = {"d":h26["d"],"c":h26["c"]}; out["y2026_lo"]={"d":l26["d"],"c":l26["c"]}
        # 抽稀点(每约3日1点) 传给前端
        pts = []
        step = max(1, len(y2026)//78)
        for idx in range(0, len(y2026), step):
            pts.append([y2026[idx]["d"], y2026[idx]["c"]])
        if pts[-1][0] != y2026[-1]["d"]:
            pts.append([y2026[-1]["d"], y2026[-1]["c"]])
        out["chart_pts"] = pts
        out["y2026_n"] = len(y2026)

print(json.dumps(out, ensure_ascii=False, indent=1))
