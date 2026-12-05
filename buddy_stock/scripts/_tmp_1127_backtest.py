# -*- coding: utf-8 -*-
import requests, json, math
from pathlib import Path

S = requests.Session(); S.trust_env = False
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def kline(sym, n=3000):
    url = f"http://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={sym},day,,,{n}"
    j = S.get(url, headers={"User-Agent": UA}, timeout=30).json()
    rows = j["data"][sym].get("day") or j["data"][sym].get("qfqday")
    return [{"d": x[0], "o": float(x[1]), "c": float(x[2]), "h": float(x[3]),
             "l": float(x[4]), "v": float(x[5])} for x in rows]

def ema(vals, n):
    k = 2 / (n + 1); out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out

def stats(rows, thresh=3.0, pre_window=40, pre_thresh=-6.0):
    res = {"all": [], "oversold": []}
    for i in range(max(pre_window, 60), len(rows) - 1):
        r = (rows[i]["c"] / rows[i - 1]["c"] - 1) * 100
        if r < thresh:
            continue
        pre = (rows[i]["c"] / rows[i - pre_window]["c"] - 1) * 100
        for h in (5, 20, 60):
            if i + h < len(rows):
                fwd = (rows[i + h]["c"] / rows[i]["c"] - 1) * 100
                res["all"].append((r, pre, h, fwd))
                if pre <= pre_thresh:
                    res["oversold"].append((r, pre, h, fwd))
    out = {}
    for key, lst in res.items():
        out[key] = {}
        for h in (5, 20, 60):
            vals = [x[3] for x in lst if x[2] == h]
            if vals:
                out[key][str(h)] = {
                    "n": len(vals),
                    "win": round(sum(1 for v in vals if v > 0) / len(vals) * 100, 1),
                    "avg": round(sum(vals) / len(vals), 2),
                    "median": round(sorted(vals)[len(vals) // 2], 2),
                    "min": round(min(vals), 1), "max": round(max(vals), 1),
                }
    return out, len(res["all"])

result = {}
for sym, nm in [("sh000001", "上证指数"), ("sz399006", "创业板指"), ("sh000688", "科创50")]:
    rows = kline(sym, 2000)
    result[nm], n = stats(rows, 3.0)
    print(f"{nm}: days={len(rows)} range={rows[0]['d']}~{rows[-1]['d']} trigger_days={n}")
    for pool in ("all", "oversold"):
        print(" ", pool, json.dumps(result[nm][pool], ensure_ascii=False))

# 上证：近两次低点的 MACD DIF（底背离核查）+ 年线
rows = kline("sh000001", 900)
closes = [x["c"] for x in rows]
dif = [a - b for a, b in zip(ema(closes, 12), ema(closes, 26))]
dea = ema(dif, 9)
ma250 = sum(closes[-250:]) / 250
last = rows[-1]
print("\n上证 last", last["d"], last["c"], "MA250", round(ma250, 1),
      "dist%", round((last["c"] / ma250 - 1) * 100, 1))
# 找近60日最低收盘与10月低点
low_idx = min(range(len(rows) - 60, len(rows)), key=lambda i: closes[i])
print("60d low", rows[low_idx]["d"], closes[low_idx], "DIF", round(dif[low_idx], 2), "DEA", round(dea[low_idx], 2))
# 打印近30日 DIF/收盘
for i in range(len(rows) - 30, len(rows)):
    print(rows[i]["d"], rows[i]["c"], "DIF", round(dif[i], 2), "DEA", round(dea[i], 2),
          "MACD", round((dif[i] - dea[i]) * 2, 2), "vol", int(rows[i]["v"]))
json.dump(result, open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_1127_stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
