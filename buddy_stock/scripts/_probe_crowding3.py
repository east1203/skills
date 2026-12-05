# -*- coding: utf-8 -*-
"""Probe round 3: bypass proxy, tencent/sina amount, csindex raw, margin names, ulist reliability."""
import json
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def sess(trust=True):
    s = requests.Session()
    s.trust_env = trust
    s.headers.update({"User-Agent": UA})
    return s


def kline_attempt(label, url, params, trust=True):
    try:
        r = sess(trust).get(url, params=params, timeout=20)
        d = r.json()
        ks = ((d.get("data") or {}).get("klines")) or []
        print(f"  [{label}] trust_env={trust} n={len(ks)} last={ks[-1] if ks else str(d)[:60]}")
    except Exception as e:
        print(f"  [{label}] trust_env={trust} ERR {type(e).__name__} {str(e)[:60]}")


def test_kline_bypass():
    print("=== KLINE BYPASS ===")
    p = {"secid": "1.000985", "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
         "klt": "101", "fqt": "1", "end": "20500101", "lmt": "5",
         "ut": "fa5fd1943c7b386f172d6893dbfba10b"}
    kline_attempt("push2his direct", "https://push2his.eastmoney.com/api/qt/stock/kline/get", p, trust=False)
    kline_attempt("push2his proxy", "https://push2his.eastmoney.com/api/qt/stock/kline/get", p, trust=True)
    kline_attempt("push2delay", "https://push2delay.eastmoney.com/api/qt/stock/kline/get", p, trust=False)


def test_tencent():
    print("=== TENCENT ===")
    for url in [
        "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
        "https://web.ifzq.gtimg.cn/appstock/app/kline/kline",
    ]:
        try:
            r = sess(True).get(url, params={"param": "sh000001,day,,,5,qfq"}, timeout=20)
            d = r.json()
            node = d.get("data", {}).get("sh000001", {})
            arr = node.get("qfqday") or node.get("day") or []
            print(f"  {url.split('/')[-2]}/{url.split('/')[-1]} n={len(arr)} last={arr[-1] if arr else None}")
        except Exception as e:
            print(f"  {url} ERR {type(e).__name__} {str(e)[:60]}")


def test_sina():
    print("=== SINA ===")
    url = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
    try:
        r = sess(True).get(url, params={"symbol": "sh000001", "scale": "240", "ma": "no", "datalen": "5"}, timeout=20)
        print("  body:", r.text[:300])
    except Exception as e:
        print("  ERR", type(e).__name__, str(e)[:60])


def test_csindex():
    print("=== CSINDEX RAW ===")
    s = sess(True)
    s.headers.update({"Referer": "https://www.csindex.com.cn/"})
    for params in [
        {"indexCode": "000985", "startDate": "2026-10-01", "endDate": "2026-11-23"},
        {"indexCode": "000985", "startDate": "20250101", "endDate": "20261123"},
    ]:
        try:
            r = s.get("https://www.csindex.com.cn/csindex-home/perf/index-perf", params=params, timeout=25)
            print(f"  params={params} status={r.status_code} body={r.text[:220]}")
        except Exception as e:
            print("  ERR", type(e).__name__, str(e)[:60])


def test_margin_more():
    print("=== MARGIN MORE ===")
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    names = ["RPTA_WEB_RZRQ_MARKET", "RPTA_WEB_RZRQ_HJ", "RPTA_WEB_RZRQ_TOTAL",
             "RPT_MARGIN_MKT", "RPT_MARGIN_STAT", "RPT_RZRQ_TOTAL",
             "RPTA_WEB_RZRQ_DAILY", "RPT_MARGIN_MARKETSUM_NEW"]
    for rn in names:
        p = {"reportName": rn, "columns": "ALL", "pageNumber": "1", "pageSize": "3",
             "source": "WEB", "client": "WEB"}
        try:
            d = sess(True).get(url, params=p, timeout=15).json()
            data = (d.get("result") or {}).get("data")
            if data:
                print(f"  {rn} OK keys={list(data[0].keys())[:14]}")
                print("     ", data[0])
            else:
                pass
        except Exception as e:
            print(f"  {rn} ERR {type(e).__name__}")
    # 汇总页可能用 RPTA_WEB_RZRQ_GGMX 按日期聚合；试按日期排序取一天看总量
    p = {"reportName": "RPTA_WEB_RZRQ_GGMX", "columns": "DATE,MARKET,RZRQYE,RZYE,RQYE",
         "filter": "(DATE='2026-11-20')", "pageNumber": "1", "pageSize": "5",
         "sortColumns": "RZRQYE", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
    try:
        d = sess(True).get(url, params=p, timeout=15).json()
        data = (d.get("result") or {}).get("data")
        cnt = (d.get("result") or {}).get("pages")
        print(f"  GGMMX date-filter rows={len(data) if data else 0} pages={cnt} sample={data[0] if data else None}")
    except Exception as e:
        print("  GGMMX filter ERR", type(e).__name__, str(e)[:60])


def test_ulist_reliability():
    print("=== ULIST x3 ===")
    url = "https://push2.eastmoney.com/api/qt/ulist.np/get"
    p = {"fltt": "2", "invt": "2", "secids": "1.000985,1.000001,0.399001",
         "fields": "f2,f3,f6,f8,f12,f14,f20"}
    for i in range(3):
        try:
            d = sess(True).get(url, params=p, timeout=15).json()
            rows = ((d.get("data") or {}).get("diff")) or []
            print(f"  try{i} n={len(rows)}", rows[0] if rows else None)
        except Exception as e:
            print(f"  try{i} ERR {type(e).__name__}")
        time.sleep(0.5)


if __name__ == "__main__":
    test_kline_bypass()
    test_tencent()
    test_sina()
    test_csindex()
    test_margin_more()
    test_ulist_reliability()
