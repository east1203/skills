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
for kw in ("cxg", ".js", "ajax", "dataapi", "url:", "domain"):
    hits = [m.start() for m in re.finditer(kw, t)][:5]
    print("\n--", kw, len(hits))
    for h in hits:
        print(repr(t[max(0, h-80):h+140]))
