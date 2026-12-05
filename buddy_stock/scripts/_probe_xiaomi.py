# -*- coding: utf-8 -*-
"""Probe Xiaomi (1810.HK): quote fields, kline stats, HK F10 financials, peers."""
import json
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA, "Referer": "https://gu.qq.com/"})


def tx_multi(codes):
    try:
        r = S.get("https://qt.gtimg.cn/q=" + ",".join(codes), timeout=15)
        t = r.content.decode("gbk", "ignore")
        out = {}
        for line in t.split(";"):
            line = line.strip()
            if "=" not in line:
                continue
            k = line.split("=", 1)[0].replace("v_", "")
            p = line.split("=", 1)[1].strip().strip('"').split("~")
            out[k] = p
        return out
    except Exception as e:
        print("tx_multi ERR", e)
        return {}


def kline(sym, n=800):
    try:
        r = S.get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                  params={"param": f"{sym},day,,,{n},qfq"}, timeout=20)
        node = (r.json().get("data") or {}).get(sym) or {}
        arr = node.get("day") or node.get("qfqday") or []
        return arr
    except Exception as e:
        print("kline ERR", e)
        return []


def em_hk(report, filt='(SECUCODE="01810.HK")', size="8"):
    url = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": report, "columns": "ALL", "filter": filt, "pageNumber": "1",
         "pageSize": size, "sortColumns": "REPORT_DATE", "sortTypes": "-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = S.get(url, params=p, timeout=15).json()
        res = d.get("result") or {}
        data = res.get("data") or []
        return data, d.get("message")
    except Exception as e:
        return [], str(e)[:60]


def main():
    print("=== TEN QUOTE hk01810 ===")
    q = tx_multi(["hk01810"])
    p = q.get("hk01810") or []
    if p:
        for i in range(min(len(p), 60)):
            if p[i] not in ("", "0", "0.00"):
                print(f"  [{i}] {p[i]}")
    print("\n=== KLINE hk01810 ===")
    arr = kline("hk01810")
    print("  n", len(arr), "first", arr[0][:6] if arr else None, "last", arr[-1][:6] if arr else None)
    if arr:
        closes = [float(x[2]) for x in arr if len(x) > 2]
        vols = [float(x[5]) for x in arr if len(x) > 5]
        last = closes[-1]
        def ret(days):
            return round((last / closes[-1 - days] - 1) * 100, 2) if len(closes) > days else None
        ma = lambda n: round(sum(closes[-n:]) / n, 2) if len(closes) >= n else None
        print(f"  last={last} MA20={ma(20)} MA60={ma(60)} MA120={ma(120)}")
        print(f"  ret 5d={ret(5)} 20d={ret(20)} 60d={ret(60)} 120d={ret(120)} 250d={ret(250)}")
        hi = max(closes); lo = min(closes)
        print(f"  52w高={max(closes[-250:])} 52w低={min(closes[-250:])} 距高={round((last/max(closes[-250:])-1)*100,1)}%")
        print(f"  vol last={vols[-1]:.0f} avg20={sum(vols[-20:])/20:.0f} ratio={vols[-1]/(sum(vols[-20:])/20):.2f}")
    print("\n=== EM HK F10 ===")
    for rn in ["RPT_HKF10_FN_MAININDICATOR", "RPT_HKF10_FN_INCOME", "RPT_HKF10_FN_BALANCE",
               "RPT_HKF10_FN_CASHFLOW", "RPT_HKF10_INFO_ORGPROFILE", "RPT_HKF10_MAIN_SHAREHOLDER",
               "RPT_HKF10_FN_MAININDEX"]:
        data, msg = em_hk(rn)
        if data:
            print(f"  {rn} OK n={len(data)} keys={list(data[0].keys())[:16]}")
            print("     sample:", json.dumps(data[0], ensure_ascii=False)[:400])
        else:
            print(f"  {rn} empty msg={msg}")
    print("\n=== PEERS ===")
    peers = {"hk01211": "比亚迪股份-H", "hk02015": "理想汽车-W", "hk00175": "吉利汽车",
             "hk09868": "小鹏汽车-W", "sz000333": "美的集团", "sz000651": "格力电器",
             "usAAPL": "苹果"}
    qq = tx_multi(list(peers))
    for k, nm in peers.items():
        pp = qq.get(k) or []
        if len(pp) > 4:
            print(f"  {nm:<10s} price={pp[3]} prev={pp[4]} ncol={len(pp)}")


if __name__ == "__main__":
    main()
