# -*- coding: utf-8 -*-
"""Probe round 5: csindex sectors + long history, margin alternates, ulist boards."""
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def s(ref=None):
    x = requests.Session(); x.trust_env = True
    x.headers.update({"User-Agent": UA})
    if ref:
        x.headers.update({"Referer": ref})
    return x


def cs(code, start, end):
    try:
        r = s("https://www.csindex.com.cn/").get(
            "https://www.csindex.com.cn/csindex-home/perf/index-perf",
            params={"indexCode": code, "startDate": start, "endDate": end}, timeout=25)
        data = r.json().get("data") or []
        if data:
            a = data[0]; z = data[-1]
            print(f"  {code} {z.get('indexNameCn'):<8s} n={len(data):4d} {a.get('tradeDate')}~{z.get('tradeDate')} "
                  f"lastVal={z.get('tradingValue')}亿 close={z.get('close')} pct={z.get('changePct')}")
        else:
            print(f"  {code} EMPTY")
    except Exception as e:
        print(f"  {code} ERR {type(e).__name__} {str(e)[:40]}")


def cs_sectors():
    print("=== CSINDEX SECTORS 000928-000937 ===")
    for i in range(28, 38):
        cs(f"0009{i}", "20260101", "20261123")
    print("--- alt CSI style/industry codes ---")
    for code in ["000922", "000923", "000924", "000925", "000926", "000927",
                 "H30184", "930782", "000914"]:
        cs(code, "20260101", "20261123")


def cs_long():
    print("=== CSINDEX LONG RANGE 000985 ===")
    cs("000985", "20210101", "20261123")
    cs("932000", "20230101", "20261123")


def margin_alt():
    print("=== MARGIN ALTERNATES ===")
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    names = ["RPT_MARGIN_MARKETSTATISTICS", "RPTA_WEB_RZRQ_MARKETSTAT", "RPT_MARGIN_MKTSUM",
             "RPT_RZRQ_MARKET", "RPTA_WEB_RZRQ_ZJ", "RPT_MARGIN_ZONGHE"]
    for rn in names:
        try:
            d = s().get(url, params={"reportName": rn, "columns": "ALL", "pageNumber": "1",
                                     "pageSize": "3", "source": "WEB", "client": "WEB"}, timeout=12).json()
            data = (d.get("result") or {}).get("data")
            if data:
                print(f"  {rn} OK keys={list(data[0].keys())[:12]} {data[0]}")
        except Exception:
            pass
    # SZSE 汇总
    for cat in ["1837_xxpl", "1837"]:
        try:
            r = s("http://www.szse.cn/").get("http://www.szse.cn/api/report/ShowReport/data",
                params={"SHOWTYPE": "JSON", "CATALOGID": cat, "txtDate": "2026-11-20",
                        "tab1PAGENO": "1"}, timeout=15)
            txt = r.text[:160]
            print(f"  SZSE {cat} status={r.status_code} {txt}")
        except Exception as e:
            print(f"  SZSE {cat} ERR {type(e).__name__}")


def ulist_boards():
    print("=== ULIST BOARDS ===")
    secids = "90.BK0447,90.BK0475,90.BK0428,90.BK0493"
    try:
        d = s().get("https://push2.eastmoney.com/api/qt/ulist.np/get",
                    params={"fltt": "2", "invt": "2", "secids": secids,
                            "fields": "f2,f3,f6,f8,f12,f14,f20,f62"}, timeout=15).json()
        rows = ((d.get("data") or {}).get("diff")) or []
        print(f"  n={len(rows)}")
        for r in rows:
            print("   ", r)
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:50])


if __name__ == "__main__":
    cs_sectors()
    cs_long()
    margin_alt()
    ulist_boards()
