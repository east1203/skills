# -*- coding: utf-8 -*-
import json, requests, math
from pathlib import Path

S = requests.Session()
S.trust_env = False  # bypass system proxy
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

OUT = Path(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_1127_out.json")

# ---------- 1. holdings quotes ----------
holdings = [
    ("sz002415", "海康威视"), ("sz300378", "鼎捷数智"), ("sh600699", "均胜电子"),
    ("sz300223", "北京君正"), ("hk01810", "小米集团-W"), ("sz301536", "星宸科技"),
    ("sz000938", "紫光股份"), ("sh688008", "澜起科技"), ("sz000977", "浪潮信息"),
    ("sz300661", "圣邦股份"), ("sz300308", "中际旭创"), ("sz300502", "新易盛"),
]
codes = ",".join(c for c, _ in holdings)
r = S.get("http://qt.gtimg.cn/q=" + codes, headers={"User-Agent": UA}, timeout=15)
r.encoding = "gbk"
quotes = {}
for line in r.text.strip().split(";"):
    if "=" not in line:
        continue
    key = line.split("=")[0].strip().replace("v_", "")
    f = line.split('="')[1].split("~") if '="' in line else []
    if len(f) < 50:
        continue
    def fl(i):
        try:
            return float(f[i])
        except Exception:
            return None
    quotes[key] = {
        "name": f[1], "price": fl(3), "prev": fl(4),
        "pct": fl(32), "turn": fl(38),
        "pe": fl(39), "amp": fl(43),
        "mcap": fl(45), "pb": fl(46),
    }

hold_rows = []
for code, nm in holdings:
    q = quotes.get(code)
    if q:
        hold_rows.append({"code": code[2:], "name": nm, **q})

# ---------- 2. index klines + technicals ----------
def kline(sym, n=180):
    url = f"http://web.ifzq.gtimg.cn/appstock/app/kline/kline?param={sym},day,,,{n}"
    j = S.get(url, headers={"User-Agent": UA}, timeout=20).json()
    data = j["data"][sym]
    rows = data.get("day") or data.get("qfqday")
    return [{"d": x[0], "o": float(x[1]), "c": float(x[2]), "h": float(x[3]),
             "l": float(x[4]), "v": float(x[5])} for x in rows]

def ema(vals, n):
    k = 2 / (n + 1); out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out

def rsi(closes, n=14):
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0)); losses.append(max(-d, 0))
    ag = sum(gains[:n]) / n; al = sum(losses[:n]) / n
    out = []
    for i in range(n, len(gains)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
        rs = ag / al if al else 999
        out.append(100 - 100 / (1 + rs))
    return out

def kdj(rows, n=9):
    k, d, out = 50, 50, []
    for i in range(len(rows)):
        lo = min(x["l"] for x in rows[max(0, i - n + 1):i + 1])
        hi = max(x["h"] for x in rows[max(0, i - n + 1):i + 1])
        rsv = (rows[i]["c"] - lo) / (hi - lo) * 100 if hi > lo else 50
        k = 2 / 3 * k + rsv / 3
        d = 2 / 3 * d + k / 3
        out.append((k, d, 3 * k - 2 * d))
    return out

def analyze(sym):
    rows = kline(sym, 180)
    closes = [x["c"] for x in rows]; vols = [x["v"] for x in rows]
    n = len(rows)
    ma = {p: sum(closes[-p:]) / p for p in (5, 10, 20, 60) if n >= p}
    e12, e26 = ema(closes, 12), ema(closes, 26)
    dif = [a - b for a, b in zip(e12, e26)]
    dea = ema(dif, 9)
    macd = [(a - b) * 2 for a, b in zip(dif, dea)]
    # BOLL 20
    m20 = sum(closes[-20:]) / 20
    var = sum((c - m20) ** 2 for c in closes[-20:]) / 20
    std = math.sqrt(var)
    r = rsi(closes)
    kd = kdj(rows)
    v20 = sum(vols[-20:]) / 20
    last = rows[-1]
    # 20-day high check
    hi20 = max(x["h"] for x in rows[-21:-1])
    return {
        "sym": sym, "name": None, "last": last,
        "ma5": ma.get(5), "ma10": ma.get(10), "ma20": ma.get(20), "ma60": ma.get(60),
        "dif": dif[-1], "dea": dea[-1], "macd": macd[-1], "macd_prev": macd[-2],
        "dif_prev": dif[-2], "dea_prev": dea[-2],
        "rsi6": rsi(closes, 6)[-1], "rsi14": r[-1], "rsi14_prev": r[-2],
        "k": kd[-1][0], "d": kd[-1][1], "j": kd[-1][2],
        "boll_up": m20 + 2 * std, "boll_mid": m20, "boll_low": m20 - 2 * std,
        "vol": last["v"], "v20": v20, "vol_ratio": last["v"] / v20,
        "hi20": hi20, "new_hi20": last["c"] > hi20,
        "hist": rows[-45:],
    }

idx = {}
for sym, nm in [("sh000001", "上证指数"), ("sz399001", "深证成指"),
                ("sz399006", "创业板指"), ("sh000688", "科创50"),
                ("sh000300", "沪深300"), ("sz399050", "北证50")]:
    try:
        a = analyze(sym); a["name"] = nm; idx[sym] = a
    except Exception as e:
        idx[sym] = {"sym": sym, "name": nm, "err": str(e)}

json.dump({"holdings": hold_rows, "indices": idx}, open(OUT, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("saved", OUT)

for sym, a in idx.items():
    if "err" in a:
        print(a["name"], "ERR", a["err"]); continue
    print(f"{a['name']}: close={a['last']['c']:.2f} vol_ratio={a['vol_ratio']:.2f} "
          f"MA5={a.get('ma5',0):.1f} MA10={a.get('ma10',0):.1f} MA20={a.get('ma20',0):.1f} MA60={a.get('ma60',0):.1f} "
          f"DIF={a['dif']:.2f} DEA={a['dea']:.2f} MACD={a['macd']:.2f}(prev {a['macd_prev']:.2f}) "
          f"RSI6={a['rsi6']:.1f} RSI14={a['rsi14']:.1f} K={a['k']:.1f} D={a['d']:.1f} J={a['j']:.1f} "
          f"BOLL={a['boll_low']:.0f}/{a['boll_mid']:.0f}/{a['boll_up']:.0f} new_hi20={a['new_hi20']}")

print("\nHoldings 11/27:")
for h in sorted(hold_rows, key=lambda x: -x["pct"]):
    print(f"{h['name']}({h['code']}) {h['pct']:+.2f}% price={h['price']} PE={h['pe']}")
