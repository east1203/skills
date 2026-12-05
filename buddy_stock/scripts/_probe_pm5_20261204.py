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
print("fields:", sorted(set(re.findall(r'field="([^"]+)"', t))))
print("boards:", sorted(set(re.findall(r'board="(\d+)"', t))))

base = "https://data.10jqka.com.cn/rank/cxg/board/{b}/field/{f}/order/desc/page/1/"
for b in ("1", "3", "4"):
    for f in ("stockcode", "zdf", "199112"):
        u = base.format(b=b, f=f)
        try:
            rr = S.get(u, headers={"Referer": "https://data.10jqka.com.cn/rank/cxg/"}, timeout=15)
            rr.encoding = "gbk"
            rows = re.findall(r"<tr>(.*?)</tr>", rr.text, re.S)
            sample = []
            for row in rows[1:3]:
                cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
                sample.append(cells[:10])
            print(b, f, rr.status_code, len(rows), sample)
        except Exception as e:
            print(b, f, "FAIL", e)
