# -*- coding: utf-8 -*-
"""昨日涨停股今日表现（晋级率/赚钱效应）"""
import json, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

def zt_pool(date):
    url = ("https://push2ex.eastmoney.com/getTopicZTPool?"
           f"ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=500"
           f"&sort=fbt:asc&date={date}&_=1764000000000")
    r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}, timeout=15)
    d = r.json()
    return (d.get("data") or {}).get("pool") or []

def sym(code):
    if code.startswith("92"):
        return "bj" + code
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    return "sz" + code

def quotes(codes):
    out = {}
    for i in range(0, len(codes), 25):
        chunk = codes[i:i+25]
        url = "https://qt.gtimg.cn/q=" + ",".join(sym(c) for c in chunk)
        try:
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
                code = key[2:] if key[:2] in ("sh", "sz", "bj") else key
                try:
                    price, prev = float(p[3]), float(p[4])
                except Exception:
                    continue
                out[code] = {"name": p[1], "price": price, "prev": prev,
                             "chg": round((price/prev-1)*100, 2) if prev else None}
        except Exception as e:
            print("err", e)
        time.sleep(0.25)
    return out

pool = zt_pool("20261202")
codes = [x.get("c") for x in pool if x.get("c")]
q = quotes(codes)
chgs = [q[c]["chg"] for c in codes if c in q and q[c].get("chg") is not None]
limitup = [c for c in codes if c in q and q[c].get("chg") is not None and q[c]["chg"] >= 9.8]
up = [c for c in chgs if c > 0]
down = [c for c in chgs if c < 0]
# 化学相关（按东财行业字段 hybk 含化学/化工/农化/化纤/塑料/橡胶）
chem = [x for x in pool if any(k in str(x.get("hybk", "")) for k in ("化学", "化工", "农化", "化纤", "塑料", "橡胶"))]
chem_chgs = [q[x["c"]]["chg"] for x in chem if x["c"] in q and q[x["c"]].get("chg") is not None]

res = {
    "date": "2026-12-02 涨停股在 2026-12-03 的表现",
    "n": len(chgs),
    "avg_chg": round(sum(chgs)/len(chgs), 2) if chgs else None,
    "up_ratio": round(len(up)/len(chgs)*100, 1) if chgs else None,
    "down_ratio": round(len(down)/len(chgs)*100, 1) if chgs else None,
    "limitup_again": len(limitup),
    "promotion_rate": round(len(limitup)/len(chgs)*100, 1) if chgs else None,
    "chem_n": len(chem_chgs),
    "chem_avg": round(sum(chem_chgs)/len(chem_chgs), 2) if chem_chgs else None,
    "chem_limitup_again": len([x for x in chem if x["c"] in q and q[x["c"]].get("chg", -99) >= 9.8]),
}
path = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_promotion_1203.json"
with open(path, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
