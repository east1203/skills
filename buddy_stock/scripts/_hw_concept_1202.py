# -*- coding: utf-8 -*-
"""华为概念炒作行情数据采集 2026-12-02"""
import requests, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
out = {}

# ---------- 1. 东财涨停池 ----------
try:
    url = "https://push2ex.eastmoney.com/getTopicZTPool"
    params = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
              "Pageindex": 0, "pagesize": 500, "sort": "fbt:asc", "date": "20261202"}
    r = requests.get(url, params=params, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
    d = r.json()
    pool = (d.get("data") or {}).get("pool") or []
    zt = []
    for p in pool:
        zt.append({
            "code": p.get("c"), "name": p.get("n"), "lbc": p.get("lbc"),
            "amount": p.get("amount"), "fund": p.get("fund"), "hybk": p.get("hybk"),
            "fbt": p.get("fbt"), "lbt": p.get("lbt"), "zbc": p.get("zbc"),
            "zdp": p.get("zdp"), "mkt": p.get("m"),
        })
    out["zt_total"] = len(zt)
    out["zt_pool"] = zt
except Exception as e:
    out["zt_err"] = str(e)

# ---------- 2. 腾讯批量行情 ----------
codes = [
    "sz000158", "sz002197", "sh600410", "sz002261", "sz002642", "sh603496",
    "sz000062", "sh688636", "bj430564", "sz300339", "sz301236", "sz300229",
    "sz000034", "sz000628", "sh600498", "sz002152", "sh600839", "sz002837",
    "sh688041", "sh603019", "sz000977", "sh688256", "sz002335", "sz300624",
]
try:
    qurl = "https://qt.gtimg.cn/q=" + ",".join(codes)
    r = requests.get(qurl, headers={"User-Agent": UA}, timeout=15)
    r.encoding = "gbk"
    quotes = {}
    for line in r.text.strip().split(";"):
        line = line.strip()
        if "=" not in line or '"' not in line:
            continue
        key = line.split("=")[0].strip().replace("v_", "")
        f = line.split('"')[1].split("~")
        if len(f) < 50:
            continue
        try:
            quotes[key] = {
                "name": f[1], "price": float(f[3]), "prev": float(f[4]),
                "chg": float(f[31]), "pct": float(f[32]),
                "turnover": float(f[38]) if f[38] else 0,
                "pe_ttm": float(f[39]) if f[39] else None,
                "amp": float(f[43]) if f[43] else 0,
                "float_mv": float(f[44]) if f[44] else 0,
                "total_mv": float(f[45]) if f[45] else 0,
                "pb": float(f[46]) if f[46] else None,
                "vol_ratio": float(f[49]) if f[49] else 0,
                "amount_wan": float(f[37]) if f[37] else 0,
            }
        except Exception:
            continue
    out["quotes"] = quotes
except Exception as e:
    out["quote_err"] = str(e)

# ---------- 3. 东财概念板块涨幅（找华为相关） ----------
try:
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    params = {"pn": 1, "pz": 100, "po": 1, "np": 1, "fltt": 2, "invt": 2,
              "fid": "f3", "fs": "m:90+t:3", "fields": "f2,f3,f4,f12,f14,f62,f104,f105,f128,f140"}
    r = requests.get(url, params=params, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
    d = r.json()
    items = ((d.get("data") or {}).get("diff") or [])
    boards = []
    for it in items:
        nm = str(it.get("f14", ""))
        if "华为" in nm or "鸿蒙" in nm or "算力" in nm or "昇腾" in nm:
            boards.append({"code": it.get("f12"), "name": nm, "pct": it.get("f3"),
                           "main_in": it.get("f62"), "up": it.get("f104"), "down": it.get("f105"),
                           "leader": it.get("f128"), "leader_pct": it.get("f140")})
    out["hw_boards"] = boards
    out["boards_top"] = [{"name": it.get("f14"), "pct": it.get("f3"), "main_in": it.get("f62")}
                         for it in items[:15]]
except Exception as e:
    out["board_err"] = str(e)

# ---------- 4. 新浪日K：本轮涨幅（自10-31收盘起） ----------
kline_codes = ["sz000158", "sz002197", "sh600410", "sz002261", "sz002642",
               "sh603496", "sz000062", "sh688636", "sz300339", "sz301236",
               "sz000034", "sz000628", "sh600498", "sz002152"]
kl = {}
for c in kline_codes:
    try:
        u = f"https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={c}&scale=240&ma=no&datalen=45"
        r = requests.get(u, headers={"User-Agent": UA}, timeout=12)
        arr = r.json()
        if isinstance(arr, list) and len(arr) >= 5:
            closes = [float(x["close"]) for x in arr]
            dates = [x["day"] for x in arr]
            # 2026-10-31 之后第一个交易日收盘
            base_idx = next((i for i, dd in enumerate(dates) if dd >= "2026-10-31"), 0)
            base = closes[base_idx]
            last = closes[-1]
            hi = max(closes[base_idx:])
            kl[c] = {"base_date": dates[base_idx], "base": base, "last": last,
                     "gain_pct": round((last / base - 1) * 100, 1),
                     "hi_since": round((hi / base - 1) * 100, 1),
                     "last5": [round(x, 2) for x in closes[-5:]],
                     "peak_close": hi}
    except Exception as e:
        kl[c] = {"err": str(e)}
    time.sleep(0.25)
out["kline"] = kl

with open("_hw_data.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

print("OK zt_total=", out.get("zt_total"), " quotes=", len(out.get("quotes", {})),
      " boards=", len(out.get("hw_boards", [])), " kline=", len(out.get("kline", {})))
print("boards:", [b["name"] + " " + str(b["pct"]) for b in out.get("hw_boards", [])])
