# -*- coding: utf-8 -*-
"""Probe round 7: Tencent newfqkline coverage/fields/depth for indices."""
import json
import time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"


def s():
    x = requests.Session(); x.trust_env = True; x.headers.update({"User-Agent": UA})
    return x


def tx(sym, count=800):
    url = "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get"
    try:
        r = s().get(url, params={"param": f"{sym},day,,,{count}"}, timeout=20)
        d = r.json()
        node = (d.get("data") or {}).get(sym) or {}
        arr = node.get("day") or node.get("qfqday") or []
        if not arr:
            return None
        return {"n": len(arr), "first": arr[0][0], "last": arr[-1][0],
                "rowlen": len(arr[-1]), "lastrow": arr[-1]}
    except Exception as e:
        return {"err": f"{type(e).__name__}:{str(e)[:50]}"}


def main():
    codes = [
        ("sh000001", "上证"), ("sh000985", "中证全指"), ("sh000300", "沪深300"),
        ("sh000905", "中证500"), ("sh000852", "中证1000"), ("sh932000", "中证2000(932)"),
        ("sz932000", "中证2000(sz)"), ("sh000688", "科创50"), ("sh000016", "上证50"),
        ("sz399006", "创业板指"), ("sz399001", "深证成指"),
        ("sh000928", "800能源"), ("sh000937", "800公用"), ("sh000935", "800信息"),
        ("sh000922", "中证红利"), ("sh000926", "中证央企"),
        ("sh000984", "半导体984?"), ("sh30184", "半导体H30184?"), ("sh931865", "芯片?865"),
    ]
    for sym, name in codes:
        res = tx(sym)
        if res and "err" not in res:
            lr = res["lastrow"]
            print(f"{sym:<10s} {name:<10s} n={res['n']:4d} {res['first']}~{res['last']} rowlen={res['rowlen']}")
            print(f"        lastrow={lr}")
        else:
            print(f"{sym:<10s} {name:<10s} -> {res}")
        time.sleep(0.25)


if __name__ == "__main__":
    main()
