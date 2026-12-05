# -*- coding: utf-8 -*-
import requests, urllib.request, json, time
from datetime import datetime

CODE = "688519"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
out = {"code": CODE, "ts": datetime.now().strftime("%Y-%m-%d %H:%M")}

# ---------- 1. realtime quote ----------
try:
    url = f"https://qt.gtimg.cn/q=sh{CODE}"
    req = urllib.request.Request(url); req.add_header("User-Agent", "Mozilla/5.0")
    data = urllib.request.urlopen(req, timeout=10).read().decode("gbk")
    vals = data.split('"')[1].split("~")
    def f(i, d=0):
        try: return float(vals[i])
        except: return d
    out["quote"] = {
        "name": vals[1], "price": f(3), "last_close": f(4), "open": f(5),
        "chg_pct": f(32), "high": f(33), "low": f(34), "amount_wan": f(37),
        "turnover_pct": f(38), "pe_ttm": f(39), "amplitude_pct": f(43),
        "float_mcap_yi": f(44), "mcap_yi": f(45), "pb": f(46),
        "limit_up": f(47), "limit_down": f(48), "vol_ratio": f(49),
        "pe_static": f(52), "shares_wan": f(45)/f(3)*100 if f(3) else 0,
    }
except Exception as e:
    out["quote"] = {"error": str(e)}

# ---------- 2. daily kline (tencent qfq, 600d) ----------
try:
    u = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh{CODE},day,,,600,qfq"
    d = requests.get(u, headers={"User-Agent": UA}, timeout=20).json()
    node = d["data"][f"sh{CODE}"]
    arr = node.get("qfqday") or node.get("day")
    rows = []
    for r in arr:
        rows.append({"d": r[0], "o": float(r[1]), "c": float(r[2]), "h": float(r[3]),
                     "l": float(r[4]), "v": float(r[5])})
    closes = [r["c"] for r in rows]
    import statistics
    def ma(n): return round(sum(closes[-n:])/n, 2) if len(closes) >= n else None
    last = rows[-1]
    out["kline"] = {
        "n": len(rows), "first": rows[0]["d"], "last": last,
        "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60), "ma120": ma(120),
        "recent20": rows[-20:],
        "last60": rows[-60:],
        "hi_252": max(r["h"] for r in rows[-252:]),
        "lo_252": min(r["l"] for r in rows[-252:]),
        "hi_date": max(rows[-252:], key=lambda x: x["h"])["d"],
        "lo_date": min(rows[-252:], key=lambda x: x["l"])["d"],
        "hi_all": max(rows, key=lambda x: x["h"])["h"],
        "hi_all_date": max(rows, key=lambda x: x["h"])["d"],
    }
    # yearly closes
    ym = {}
    for r in rows:
        ym[r["d"]] = r["c"]
    out["kline_first_date"] = rows[0]["d"]
except Exception as e:
    out["kline"] = {"error": str(e)}

# ---------- 3. sina financials (full fields) ----------
def sina_full(code, source):
    prefix = "sh" if code.startswith("6") else "sz"
    url = "https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    p = {"paperCode": f"{prefix}{code}", "source": source, "type": "0", "page": "1", "num": "24"}
    d = requests.get(url, params=p, headers={"User-Agent": UA}, timeout=20).json()
    blk = d.get("result", {}).get("data", {})
    rl = blk.get("report_list", {})
    desc = {rd.get("date_value", ""): rd.get("date_description", "") for rd in blk.get("report_date", [])}
    rows = []
    for k in sorted(rl.keys(), reverse=True):
        rep = rl[k]
        if not isinstance(rep, dict): continue
        row = {"date": k, "desc": desc.get(k, ""), "pub": rep.get("publish_date", "")}
        for it in rep.get("data", []):
            v = it.get("item_value")
            try: row[it.get("item_field")] = float(v) if v not in (None, "", "None") else None
            except: row[it.get("item_field")] = v
        rows.append(row)
    return rows

for src, key in [("lrb", "income"), ("fzb", "balance"), ("llb", "cash")]:
    try:
        out[key] = sina_full(CODE, src)
    except Exception as e:
        out[key] = {"error": str(e)}

# ---------- 4. margin (eastmoney) ----------
def em(report, filt, ps=20, sc="", st="-1"):
    p = {"reportName": report, "columns": "ALL", "filter": filt, "pageNumber": "1",
         "pageSize": str(ps), "sortColumns": sc, "sortTypes": st, "source": "WEB", "client": "WEB"}
    r = requests.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
                     params=p, headers={"User-Agent": UA}, timeout=15).json()
    return (r.get("result") or {}).get("data") or []

try:
    out["margin"] = em("RPT_RZRQ_LSHJ", f'(SCODE="{CODE}")', 40, "DATE", "-1")[:40]
except Exception as e:
    out["margin"] = {"error": str(e)}

# ---------- 5. holders ----------
try:
    out["holders"] = em("RPT_F10_EH_FREEHOLDERS", f'(SECUCODE="{CODE}.SH")', 15, "END_DATE,HOLDER_RANK", "-1")
except Exception as e:
    out["holders"] = {"error": str(e)}
try:
    out["holdernum"] = em("RPT_HOLDERNUM_DETAIL", f'(SECURITY_CODE="{CODE}")', 12, "END_DATE", "-1")
except Exception as e:
    out["holdernum"] = {"error": str(e)}

# ---------- 6. reports ----------
try:
    u = "https://reportapi.eastmoney.com/report/list"
    p = {"pageSize": 20, "pageNo": 1, "beginTime": "2025-01-01", "endTime": "2026-12-31",
         "qType": 0, "code": CODE}
    d = requests.get(u, params=p, headers={"User-Agent": UA}, timeout=15).json()
    out["reports"] = [{"title": x.get("title"), "org": x.get("orgSName"), "date": x.get("publishDate","")[:10],
                       "rating": x.get("emRatingName"), "eps": x.get("predictThisYearEps"),
                       "pe": x.get("predictThisYearPe")} for x in (d.get("data") or [])][:20]
except Exception as e:
    out["reports"] = {"error": str(e)}

with open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_nanya.json", "w", encoding="utf-8") as fp:
    json.dump(out, fp, ensure_ascii=False, default=str)
print("DONE", out.get("quote", {}).get("name"), out.get("quote", {}).get("price"))
print("income rows:", len(out.get("income") or []) if isinstance(out.get("income"), list) else out.get("income"))
if isinstance(out.get("income"), list) and out["income"]:
    print("latest income keys sample:", sorted([k for k in out["income"][0].keys() if not k.startswith('_')])[:60])
