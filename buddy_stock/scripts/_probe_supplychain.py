# -*- coding: utf-8 -*-
"""Probe 物产中大/厦门象屿/建发股份: quotes, financials (RPT_LICO_FN_CPD), klines."""
import json
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA, "Referer": "https://gu.qq.com/"})
CODES = {"600704": "物产中大", "600057": "厦门象屿", "600153": "建发股份"}


def tx_quote():
    syms = ",".join("sh" + c for c in CODES)
    r = S.get("https://qt.gtimg.cn/q=" + syms, timeout=15)
    t = r.content.decode("gbk", "ignore")
    for line in t.split(";"):
        if "=" not in line:
            continue
        p = line.split("=", 1)[1].strip().strip('"').split("~")
        if len(p) > 46:
            print(f"  {p[1]} {p[2]} px={p[3]} pct={p[32]}% pe={p[39]} pb={p[46]} mcap={p[45]}亿 turn={p[38]}%")


def em_fin(code):
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    for rn in ["RPT_LICO_FN_CPD", "RPT_F10_FINANCE_MAINFINADATA"]:
        p = {"reportName": rn, "columns": "ALL", "filter": f'(SECURITY_CODE="{code}")',
             "pageNumber": "1", "pageSize": "8", "sortColumns": "REPORTDATE",
             "sortTypes": "-1", "source": "WEB", "client": "WEB"}
        try:
            d = S.get(url, params=p, timeout=15).json()
            data = ((d.get("result") or {}).get("data")) or []
            if data:
                print(f"  [{rn}] keys={list(data[0].keys())[:20]}")
                for row in data[:4]:
                    print("    ", {k: row.get(k) for k in ("REPORTDATE", "REPORTNAME", "TOTAL_OPERATE_INCOME",
                          "PARENT_NETPROFIT", "WEIGHTAVG_ROE", "GROSS_PROFIT_RATIO", "DEBT_ASSET_RATIO",
                          "BASIC_EPS", "BPS", "TOTAL_OPERATE_INCOME_YOY", "PARENT_NETPROFIT_YOY") if k in row})
                return True
            else:
                print(f"  [{rn}] empty {d.get('message')}")
        except Exception as e:
            print(f"  [{rn}] ERR {type(e).__name__} {str(e)[:50]}")
    return False


def kline(code, name):
    sym = "sh" + code
    try:
        r = S.get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                  params={"param": f"{sym},day,,,800,qfq"}, timeout=20)
        node = (r.json().get("data") or {}).get(sym) or {}
        arr = node.get("day") or node.get("qfqday") or []
        if not arr:
            print(f"  {name} kline empty"); return
        closes = [float(x[2]) for x in arr]
        last = closes[-1]
        def ret(n): return round((last / closes[-1-n]-1)*100, 1) if len(closes) > n else None
        def ma(n): return round(sum(closes[-n:])/n, 2) if len(closes) >= n else None
        print(f"  {name} last={last} MA20={ma(20)} MA60={ma(60)} 20d={ret(20)}% 60d={ret(60)}% 250d={ret(250)}% 52wH={max(closes[-250:])} 52wL={min(closes[-250:])}")
    except Exception as e:
        print(f"  {name} kline ERR {e}")


if __name__ == "__main__":
    print("=== QUOTES ===")
    tx_quote()
    for code, name in CODES.items():
        print(f"=== FIN {name} {code} ===")
        em_fin(code)
        time.sleep(0.2)
    print("=== KLINE ===")
    for code, name in CODES.items():
        kline(code, name)
