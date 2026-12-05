# -*- coding: utf-8 -*-
"""5月19日实控人变更预告行情复盘 + 两家公司最新财报"""
import json, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

def sym(code):
    return ("sh" if code.startswith(("5", "6", "9")) else ("bj" if code.startswith("8") else "sz")) + code

def kline_range(code, start, end):
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
           f"param={sym(code)},day,{start},{end},320,qfq")
    for a in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=15)
            d = r.json().get("data", {}).get(sym(code), {})
            k = d.get("qfqday") or d.get("day") or []
            return [{"date": x[0], "close": float(x[2]), "high": float(x[3]), "low": float(x[4]), "vol": float(x[5])} for x in k]
        except Exception:
            time.sleep(1.2 * (a + 1))
    return []

def event_ret(k, t0, windows=(1, 3, 5, 10, 20, 40)):
    idx = next((i for i, x in enumerate(k) if x["date"] >= t0), None)
    if idx is None or idx == 0:
        return None
    base = k[idx - 1]["close"]
    out = {"T0": k[idx]["date"], "base": base}
    for n in windows:
        j = idx + n - 1
        out[f"T+{n}"] = round((k[j]["close"] / base - 1) * 100, 2) if j < len(k) else None
    seg = k[idx:idx + 60]
    out["max60"] = round((max(x["high"] for x in seg) / base - 1) * 100, 2) if seg else None
    out["min60"] = round((min(x["low"] for x in seg) / base - 1) * 100, 2) if seg else None
    out["last"] = round((k[-1]["close"] / base - 1) * 100, 2)
    out["last_date"] = k[-1]["date"]
    return out

def financial(code):
    url = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
    params = {
        "reportName": "RPT_LICO_FN_CPD",
        "columns": "SECURITY_CODE,SECURITY_NAME_ABBR,REPORT_DATE,TOTAL_OPERATE_INCOME,YSTZ,PARENT_NETPROFIT,SJLTZ,BASIC_EPS,WEIGHTAVG_ROE,XSMLL",
        "filter": f'(SECURITY_CODE="{code}")',
        "pageNumber": "1", "pageSize": "6",
        "sortColumns": "REPORT_DATE", "sortTypes": "-1",
        "source": "WEB", "client": "WEB",
    }
    try:
        r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=15)
        d = r.json()
        return d.get("result", {}).get("data", []) if d.get("result") else []
    except Exception:
        return []

res = {"events": [], "financials": {}}
for code, name in [("002226", "江南化工"), ("002246", "北化股份")]:
    k = kline_range(code, "2026-04-01", "2026-12-10")
    res["events"].append({"code": code, "name": name, "ret_0519": event_ret(k, "2026-05-19"),
                          "ret_1202": event_ret(k, "2026-12-02")})
    res["financials"][name] = financial(code)
    time.sleep(0.5)

out = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_may_event_fin.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved", out)
