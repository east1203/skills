# -*- coding: utf-8 -*-
"""2026-12-03 指数/ETF/涨停池/板块排名"""
import json, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
SYMS = ["sh000001", "sz399001", "sz399006", "sh000688",
        "sz159870", "sh516020", "sh512660", "sz159995", "sh588170", "sh512810"]

def fetch_quotes(syms):
    out = {}
    url = "https://qt.gtimg.cn/q=" + ",".join(syms)
    r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=15)
    txt = r.content.decode("gbk", "ignore")
    for line in txt.split(";"):
        line = line.strip()
        if "=" not in line:
            continue
        key = line.split("=", 1)[0].replace("v_", "")
        val = line.split("=", 1)[1].strip().strip('"')
        p = val.split("~")
        if len(p) < 6:
            continue
        try:
            price, prev = float(p[3]), float(p[4])
        except Exception:
            continue
        rec = {"name": p[1], "price": price, "prev": prev,
               "chg": round((price/prev-1)*100, 2) if prev else None}
        if len(p) > 37:
            for idx, k in [(37, "amount"), (38, "turn"), (39, "pe"), (44, "float_cap"), (45, "total_cap")]:
                try:
                    rec[k] = float(p[idx]) if p[idx] not in ("", "-") else None
                except Exception:
                    pass
        out[key] = rec
    return out

def try_zt_pool():
    url = ("https://push2ex.eastmoney.com/getTopicZTPool?"
           "ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=300"
           "&sort=fbt:asc&date=20261203&_=1764000000000")
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json()
        data = d.get("data") or {}
        pool = data.get("pool") or []
        return {"count": len(pool), "pool": [
            {"code": x.get("c"), "name": x.get("n"), "chg": x.get("zdp"),
             "first_time": x.get("fbt"), "reason": x.get("hybk"), "streak": x.get("lbc")}
            for x in pool[:80]
        ]}
    except Exception as e:
        return {"error": str(e)}

def try_industry_rank():
    url = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=100&po=1&np=1&fltt=2&invt=2"
           "&fid=f3&fs=m:90+t:2+f:!50&fields=f12,f14,f3,f62,f184")
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
        d = r.json()
        diff = (d.get("data") or {}).get("diff") or []
        return [{"code": x.get("f12"), "name": x.get("f14"), "chg": x.get("f3"),
                 "main_net": x.get("f62")} for x in diff[:30]]
    except Exception as e:
        return {"error": str(e)}

res = {"quotes": fetch_quotes(SYMS), "zt": try_zt_pool(), "industry": try_industry_rank()}
path = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_market_1203.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved", path)
