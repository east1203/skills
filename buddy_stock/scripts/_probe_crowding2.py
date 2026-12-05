# -*- coding: utf-8 -*-
"""Probe round 2: kline hosts, clist retry, csindex, margin, northbound."""
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
H = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}


def get(url, params=None, headers=None, tries=3, timeout=20):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=headers or H, timeout=timeout)
            return r
        except Exception as e:
            last = e
            time.sleep(0.8 * (i + 1))
    raise last


def test_kline():
    print("=== KLINE HOSTS ===")
    hosts = [
        "https://push2his.eastmoney.com/api/qt/stock/kline/get",
        "https://push2.eastmoney.com/api/qt/stock/kline/get",
        "http://push2his.eastmoney.com/api/qt/stock/kline/get",
    ]
    p = {"secid": "1.000985", "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
         "klt": "101", "fqt": "1", "end": "20500101", "lmt": "5"}
    for u in hosts:
        try:
            r = get(u, p)
            d = r.json()
            ks = ((d.get("data") or {}).get("klines")) or []
            print(f"  {u.split('/')[2]:28s} -> n={len(ks)} {ks[-1] if ks else d.get('data')}")
        except Exception as e:
            print(f"  {u.split('/')[2]:28s} -> ERR {type(e).__name__}")


def test_clist():
    print("=== CLIST RETRY ===")
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    p = {"pn": "1", "pz": "5", "po": "1", "np": "1", "fltt": "2", "invt": "2",
         "fid": "f6", "fs": "m:90 t:2", "fields": "f2,f3,f6,f8,f12,f14,f20,f62"}
    try:
        d = get(url, p).json()
        rows = ((d.get("data") or {}).get("diff")) or []
        print(f"  n={len(rows)} total={((d.get('data') or {}).get('total'))}")
        for r in rows[:5]:
            print("   ", r)
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:80])


def test_csindex():
    print("=== CSINDEX ===")
    url = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
    p = {"indexCode": "000985", "startDate": "2026-10-01", "endDate": "2026-11-23"}
    try:
        r = get(url, p, headers={"User-Agent": UA, "Referer": "https://www.csindex.com.cn/"}, tries=2)
        print("  status", r.status_code, "len", len(r.text))
        d = r.json()
        data = d.get("data")
        print("  top keys", list(d.keys()))
        if isinstance(data, list) and data:
            print("  row0", data[0])
            print("  rowN", data[-1])
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:120])


def test_margin():
    print("=== MARGIN DATACENTER ===")
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    names = ["RPT_RZRQ_LSHJ", "RPTA_WEB_RZRQ_LSHJ", "RPT_MARGIN_OVERVIEW",
             "RPT_MARGIN_DAILY", "RPT_MARGIN_TRADE_SUMMARY", "RPT_MARGIN_SUMMARY",
             "RPT_MARGIN_ACCOUNT_INFO", "RPTA_WEB_RZRQ_GGMX"]
    for rn in names:
        p = {"reportName": rn, "columns": "ALL", "pageNumber": "1", "pageSize": "3",
             "source": "WEB", "client": "WEB"}
        try:
            d = get(url, p, tries=2).json()
            res = d.get("result") or {}
            data = res.get("data")
            if data:
                print(f"  {rn} OK keys={list(data[0].keys())[:12]}")
                print("     ", data[0])
            else:
                print(f"  {rn} empty msg={str(d.get('message'))[:40]}")
        except Exception as e:
            print(f"  {rn} ERR {type(e).__name__}")


def test_sse_margin():
    print("=== SSE MARGIN ===")
    url = "http://query.sse.com.cn/marketdata/tradedata/queryMargin.do"
    p = {"isPagination": "true", "tabType": "mxtype", "beginDate": "2026-11-01",
         "endDate": "2026-11-23", "pageHelp.pageSize": "30", "pageHelp.pageNo": "1",
         "pageHelp.beginPage": "1", "pageHelp.cacheSize": "1", "pageHelp.endPage": "1"}
    hdr = {"User-Agent": UA, "Referer": "http://www.sse.com.cn/"}
    try:
        d = get(url, p, headers=hdr, tries=2).json()
        rows = ((d.get("pageHelp") or {}).get("data")) or []
        print(f"  n={len(rows)}")
        for r in rows[:3]:
            print("   ", r)
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:120])


def test_north():
    print("=== NORTHBOUND ===")
    url = "https://push2.eastmoney.com/api/qt/kamt/get"
    p = {"fields1": "f1,f2,f3,f4", "fields2": "f51,f52,f53,f54,f55,f56"}
    try:
        d = get(url, p, tries=2).json()
        print("  ", d.get("data"))
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:80])


if __name__ == "__main__":
    test_kline()
    test_clist()
    test_csindex()
    test_margin()
    test_sse_margin()
    test_north()
