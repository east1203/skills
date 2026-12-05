# -*- coding: utf-8 -*-
"""Probe data sources for A-share crowding report. One-shot, no cache."""
import json
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
H = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}


def kline(secid, name, lmt=4):
    url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
    p = {"secid": secid, "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
         "klt": "101", "fqt": "1", "end": "20500101", "lmt": str(lmt)}
    try:
        d = requests.get(url, params=p, headers=H, timeout=15).json()
        data = d.get("data") or {}
        ks = data.get("klines") or []
        print(f"[KLINE] {name} {secid} n={len(ks)}")
        for k in ks[-2:]:
            print("   ", k)
    except Exception as e:
        print(f"[KLINE] {name} {secid} ERR {e}")


def margin():
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    for rn in ["RPT_MARGIN_MARKETSUM", "RPT_MARGIN_MARKETSUM_DEPT",
               "RPT_MARGIN_DAILYSUM", "RPT_MARGIN_MARKET_SUM"]:
        p = {"reportName": rn, "columns": "ALL", "pageNumber": "1",
             "pageSize": "3", "sortColumns": "TRADE_DATE", "sortTypes": "-1",
             "source": "WEB", "client": "WEB"}
        try:
            d = requests.get(url, params=p, headers=H, timeout=15).json()
            if d.get("result") and d["result"].get("data"):
                row = d["result"]["data"][0]
                print(f"[MARGIN] {rn} OK keys={list(row.keys())}")
                print("   ", {k: row[k] for k in list(row)[:8]})
                return rn
            else:
                print(f"[MARGIN] {rn} empty msg={d.get('message')}")
        except Exception as e:
            print(f"[MARGIN] {rn} ERR {e}")
    return None


def ztpool():
    url = "https://push2ex.eastmoney.com/getTopicZTPool"
    p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
         "Pageindex": "0", "pagesize": "5", "sort": "fbt:asc", "date": "20261120"}
    try:
        d = requests.get(url, params=p, headers=H, timeout=15).json()
        data = d.get("data") or {}
        print(f"[ZT] total={data.get('total')} pool_n={len(data.get('pool') or [])} msg={d.get('message')}")
        if data.get("pool"):
            print("   ", {k: data["pool"][0].get(k) for k in ["c", "n", "lbc", "zdp", "fund"]})
    except Exception as e:
        print(f"[ZT] ERR {e}")


def industry():
    url = "https://push2.eastmoney.com/api/qt/clist/get"
    p = {"pn": "1", "pz": "8", "po": "1", "np": "1", "fltt": "2", "invt": "2",
         "fid": "f6", "fs": "m:90+t:2+f:!50",
         "fields": "f2,f3,f6,f8,f12,f14,f20,f62"}
    try:
        d = requests.get(url, params=p, headers=H, timeout=15).json()
        rows = ((d.get("data") or {}).get("diff")) or []
        print(f"[IND] n={len(rows)} total={((d.get('data') or {}).get('total'))}")
        for r in rows[:5]:
            print("   ", r)
    except Exception as e:
        print(f"[IND] ERR {e}")


def ulist():
    url = "https://push2.eastmoney.com/api/qt/ulist.np/get"
    p = {"fltt": "2", "invt": "2",
         "secids": "1.000001,0.399001,1.000985,1.000300,0.399006",
         "fields": "f2,f3,f6,f8,f12,f14,f20"}
    try:
        d = requests.get(url, params=p, headers=H, timeout=15).json()
        rows = ((d.get("data") or {}).get("diff")) or []
        print(f"[ULIST] n={len(rows)}")
        for r in rows:
            print("   ", r)
    except Exception as e:
        print(f"[ULIST] ERR {e}")


if __name__ == "__main__":
    print("=== KLINE ===")
    for secid, name in [("1.000985", "中证全指"), ("1.000001", "上证指数"),
                        ("0.399006", "创业板指"), ("1.000300", "沪深300"),
                        ("1.932000", "中证2000"), ("1.000852", "中证1000"),
                        ("0.899050", "北证50")]:
        kline(secid, name)
    print("=== MARGIN ===")
    margin()
    print("=== ZT ===")
    ztpool()
    print("=== INDUSTRY ===")
    industry()
    print("=== ULIST ===")
    ulist()
