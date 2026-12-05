# -*- coding: utf-8 -*-
"""Probe round 4: csindex fields, margin aggregate, board quotes, zt fields."""
import json
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def s(trust=True, ref=None):
    x = requests.Session(); x.trust_env = trust
    x.headers.update({"User-Agent": UA})
    if ref:
        x.headers.update({"Referer": ref})
    return x


def csindex_fields():
    print("=== CSINDEX FIELDS ===")
    ss = s(True, "https://www.csindex.com.cn/")
    for code in ["000985", "000300", "000905", "000852", "932000", "000016", "000688", "000001", "399006"]:
        try:
            r = ss.get("https://www.csindex.com.cn/csindex-home/perf/index-perf",
                       params={"indexCode": code, "startDate": "20260101", "endDate": "20261123"},
                       timeout=25)
            data = r.json().get("data") or []
            if data:
                row = data[-1]
                print(f"  {code} n={len(data)} keys={list(row.keys())}")
                print(f"      last={row}")
            else:
                print(f"  {code} EMPTY")
        except Exception as e:
            print(f"  {code} ERR {type(e).__name__} {str(e)[:50]}")


def sse_margin():
    print("=== SSE MARGIN (akshare params) ===")
    url = "http://query.sse.com.cn/marketdata/tradedata/queryMargin.do"
    p = {"isPagination": "true", "tabType": "mxtype", "detailsDate": "",
         "beginDate": "2026-11-01", "endDate": "2026-11-23", "stockCode": "",
         "pageHelp.pageSize": "2222", "pageHelp.pageNo": "1", "pageHelp.beginPage": "1",
         "pageHelp.cacheSize": "1", "pageHelp.endPage": "1"}
    try:
        d = s(True, "http://www.sse.com.cn/").get(url, params=p, timeout=20).json()
        rows = ((d.get("pageHelp") or {}).get("data")) or []
        print(f"  n={len(rows)}")
        for r in rows[-2:]:
            print("   ", r)
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:80])


def ggmmx_sum():
    print("=== GGMMX SUM 2026-11-20 ===")
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPTA_WEB_RZRQ_GGMX",
         "columns": "DATE,MARKET,RZRQYE,RZYE,RQYE,RZMRE",
         "filter": "(DATE='2026-11-20')", "pageNumber": "1", "pageSize": "8000",
         "sortColumns": "RZRQYE", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
    t0 = time.time()
    try:
        r = s(True).get(url, params=p, timeout=60)
        d = r.json()
        res = d.get("result") or {}
        data = res.get("data") or []
        pages = res.get("pages"); count = res.get("count")
        tot = sum(float(x.get("RZRQYE") or 0) for x in data)
        rzye = sum(float(x.get("RZYE") or 0) for x in data)
        rzmre = sum(float(x.get("RZMRE") or 0) for x in data)
        mkts = {}
        for x in data:
            mkts[x.get("MARKET")] = mkts.get(x.get("MARKET"), 0) + float(x.get("RZRQYE") or 0)
        print(f"  rows={len(data)} pages={pages} count={count} secs={time.time()-t0:.1f}")
        print(f"  两融余额合计={tot/1e8:.0f}亿 融资余额={rzye/1e8:.0f}亿 融资买入={rzmre/1e8:.1f}亿")
        print(f"  分市场={ {k: round(v/1e8) for k,v in mkts.items()} }")
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:80])


def board_probe():
    print("=== BOARD ===")
    # 单板块 quote
    for secid in ["90.BK0447", "90.BK0475"]:
        try:
            d = s(True).get("https://push2.eastmoney.com/api/qt/stock/get",
                            params={"secid": secid, "fltt": "2", "invt": "2",
                                    "fields": "f2,f3,f6,f8,f12,f14,f104,f105,f128,f136"},
                            timeout=15).json()
            print(f"  stock/get {secid} -> {d.get('data')}")
        except Exception as e:
            print(f"  stock/get {secid} ERR {type(e).__name__}")
    # clist.np 变体
    for path in ["clist.np/get", "clist/get"]:
        try:
            d = s(True).get(f"https://push2.eastmoney.com/api/qt/{path}",
                            params={"pn": "1", "pz": "5", "po": "1", "np": "1", "fltt": "2",
                                    "invt": "2", "fid": "f6", "fs": "m:90 t:2",
                                    "fields": "f2,f3,f6,f8,f12,f14"},
                            timeout=15).json()
            rows = ((d.get("data") or {}).get("diff")) or []
            print(f"  {path} n={len(rows)} {rows[0] if rows else None}")
        except Exception as e:
            print(f"  {path} ERR {type(e).__name__} {str(e)[:50]}")


def zt_probe():
    print("=== ZT POOL FIELDS ===")
    url = "https://push2ex.eastmoney.com/getTopicZTPool"
    for d in ["20261120", "20261119"]:
        p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
             "Pageindex": "0", "pagesize": "200", "sort": "fbt:asc", "date": d}
        try:
            dd = s(True).get(url, params=p, timeout=15).json()
            data = dd.get("data") or {}
            pool = data.get("pool") or []
            print(f"  {d} total_field={data.get('total')} pool_n={len(pool)} keys={list(pool[0].keys()) if pool else None}")
            if pool:
                print("     sample:", {k: pool[0].get(k) for k in ["c","n","lbc","zdp","hybk","zbc","amount"]})
        except Exception as e:
            print(f"  {d} ERR {type(e).__name__}")
    # 炸板池
    try:
        p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
             "Pageindex": "0", "pagesize": "200", "sort": "fbt:asc", "date": "20261120"}
        dd = s(True).get("https://push2ex.eastmoney.com/getTopicZBPool", params=p, timeout=15).json()
        data = dd.get("data") or {}
        print(f"  ZB pool_n={len(data.get('pool') or [])}")
    except Exception as e:
        print("  ZB ERR", type(e).__name__)


if __name__ == "__main__":
    csindex_fields()
    sse_margin()
    ggmmx_sum()
    board_probe()
    zt_probe()
