# -*- coding: utf-8 -*-
"""Probe round 6: amount-history via Sina/Tencent, csindex recovery, em datacenter index."""
import json
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def s():
    x = requests.Session(); x.trust_env = True; x.headers.update({"User-Agent": UA})
    return x


def show(label, r):
    print(f"--- {label} status={r.status_code} len={len(r.text)}")
    print("   ", r.text[:400].replace("\n", " "))


def sina_openapi():
    try:
        r = s().get("https://quotes.sina.cn/cn/api/openapi.php/CN_MarketDataService.getKLineData",
                    params={"symbol": "sh000001", "scale": "240", "ma": "no", "datalen": "5"}, timeout=20)
        show("sina openapi", r)
    except Exception as e:
        print("sina openapi ERR", type(e).__name__, str(e)[:80])


def sina_klc():
    try:
        r = s().get("https://finance.sina.com.cn/realstock/company/sh000001/hisdata/klc_kl.js",
                    headers={"Referer": "https://finance.sina.com.cn/"}, timeout=20)
        print("--- sina klc_kl status", r.status_code, "len", len(r.text))
        print("   ", r.text[:300].replace("\n", " "))
    except Exception as e:
        print("sina klc ERR", type(e).__name__, str(e)[:80])


def sina_daily_jsonp():
    # 新浪日线历史（含成交额）常见接口
    for url in [
        "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData",
        "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData",
    ]:
        try:
            r = s().get(url, params={"symbol": "sh000001", "scale": "240", "ma": "no", "datalen": "3"}, timeout=20)
            print(f"--- {url.split('/')[-1]} status={r.status_code}")
            print("   ", r.text[:300])
        except Exception as e:
            print("ERR", url.split('/')[-1], type(e).__name__, str(e)[:60])


def tencent_day():
    for label, url, params in [
        ("tx day/query", "https://web.ifzq.gtimg.cn/appstock/app/day/query", {"code": "sh000001"}),
        ("tx newfqkline", "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
         {"param": "sh000001,day,,,5,qfq"}),
        ("tx kline kline", "https://web.ifzq.gtimg.cn/appstock/app/kline/kline",
         {"param": "sh000001,day,,,5"}),
    ]:
        try:
            r = s().get(url, params=params, timeout=20)
            d = r.json()
            print(f"--- {label} status={r.status_code} keys={list(d.keys())}")
            print("   ", json.dumps(d, ensure_ascii=False)[:420])
        except Exception as e:
            print(f"--- {label} ERR {type(e).__name__} {str(e)[:70]}")


def csindex_retry():
    s2 = s(); s2.headers.update({"Referer": "https://www.csindex.com.cn/",
                                 "Accept": "application/json, text/plain, */*"})
    for code in ["000985", "000300"]:
        try:
            r = s2.get("https://www.csindex.com.cn/csindex-home/perf/index-perf",
                       params={"indexCode": code, "startDate": "20260101", "endDate": "20261123"},
                       timeout=25)
            ok = '"data":[' in r.text and 'tradeDate' in r.text
            print(f"--- csindex {code} status={r.status_code} ok={ok} head={r.text[:70]}")
        except Exception as e:
            print("csindex ERR", type(e).__name__, str(e)[:70])
        time.sleep(3)


def em_index_reports():
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    for rn in ["RPT_INDEX_TS", "RPT_INDEX_DAILY", "RPTA_WEB_INDEX", "RPT_INDEX_QUOTE",
               "RPT_INDEX_HIST", "RPT_MARKET_INDEX", "RPT_INDEX_KLINE"]:
        try:
            d = s().get(url, params={"reportName": rn, "columns": "ALL", "pageNumber": "1",
                                     "pageSize": "2", "source": "WEB", "client": "WEB"}, timeout=12).json()
            data = (d.get("result") or {}).get("data")
            if data:
                print(f"--- {rn} OK keys={list(data[0].keys())[:12]}")
                print("   ", data[0])
            else:
                print(f"--- {rn} empty: {str(d.get('message'))[:40]}")
        except Exception as e:
            print(f"--- {rn} ERR {type(e).__name__}")


def ulist_check():
    try:
        r = s().get("https://push2.eastmoney.com/api/qt/ulist.np/get",
                    params={"fltt": "2", "invt": "2", "secids": "1.000985,1.000300,1.932000",
                            "fields": "f2,f3,f6,f8,f12,f14,f20"}, timeout=15)
        print("--- ulist status", r.status_code, r.text[:260])
    except Exception as e:
        print("ulist ERR", type(e).__name__, str(e)[:70])


if __name__ == "__main__":
    sina_openapi()
    sina_klc()
    sina_daily_jsonp()
    tencent_day()
    csindex_retry()
    em_index_reports()
    ulist_check()
