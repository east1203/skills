# -*- coding: utf-8 -*-
import json, time, sys
from datetime import datetime
import requests

sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
HP = r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\持仓追踪\holdings.json"

holdings = json.load(open(HP, encoding="utf-8"))
items = holdings.get("holdings") if isinstance(holdings, dict) else holdings


def fetch_ann(code, page_size=40):
    if code.startswith("6"):
        org_id = f"gssh0{code}"
    elif code.startswith(("8", "4")):
        org_id = f"gsbj0{code}"
    else:
        org_id = f"gssz0{code}"
    payload = {
        "stock": f"{code},{org_id}", "tabName": "fulltext", "pageSize": str(page_size),
        "pageNum": "1", "column": "", "category": "", "plate": "", "seDate": "",
        "searchkey": "", "secid": "", "sortName": "", "sortType": "", "isHLtitle": "true",
    }
    headers = {"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded",
               "Referer": "https://www.cninfo.com.cn/new/disclosure",
               "Origin": "https://www.cninfo.com.cn"}
    r = requests.post("https://www.cninfo.com.cn/new/hisAnnouncement/query", data=payload,
                      headers=headers, timeout=20)
    d = r.json()
    out = []
    for it in d.get("announcements", []) or []:
        ts = it.get("announcementTime")
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d")
        else:
            dt = str(ts)[:10] if ts else ""
        out.append((dt, it.get("announcementTitle", "")))
    return out


SINCE = "2026-11-16"
for h in items:
    code, name = str(h["code"]), h["name"]
    if code.startswith("01"):  # 港股不在巨潮
        print(f"\n== {name} {code} (港股, 跳过巨潮)")
        continue
    try:
        rows = fetch_ann(code)
    except Exception as e:
        print(f"\n== {name} {code} ERROR {e}")
        continue
    recent = [r for r in rows if r[0] >= SINCE]
    print(f"\n== {name} {code} 近3交易日公告 {len(recent)} 条")
    for dt, t in recent[:20]:
        print(f"  {dt} {t}")
    time.sleep(0.2)
