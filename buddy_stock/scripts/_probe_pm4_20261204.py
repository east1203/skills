# -*- coding: utf-8 -*-
import re, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})
r = S.get("https://data.10jqka.com.cn/rank/cxg/", headers={"Referer": "https://data.10jqka.com.cn/"}, timeout=15)
r.encoding = "gbk"
t = r.text
for m in re.finditer(r"board/\d[^\"' ]*", t):
    print("PATTERN", m.group(0))

cands = [
    "https://data.10jqka.com.cn/rank/cxg/board/1/field/199112/order/desc/page/1/ajax/1/",
    "https://data.10jqka.com.cn/rank/cxg/board/1/desc/page/1/ajax/1/",
    "https://data.10jqka.com.cn/rank/cxg/board/1/field/199112/order/desc/page/1/",
]
for u in cands:
    try:
        rr = S.get(u, headers={"Referer": "https://data.10jqka.com.cn/rank/cxg/"}, timeout=15)
        rr.encoding = "gbk"
        print("\nURL", u, rr.status_code, len(rr.text))
        # parse rows
        rows = re.findall(r"<tr>(.*?)</tr>", rr.text, re.S)
        print("tr rows:", len(rows))
        for row in rows[1:4]:
            cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            print(cells[:12])
    except Exception as e:
        print("FAIL", u, e)
