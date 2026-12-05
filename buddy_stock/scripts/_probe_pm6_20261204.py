# -*- coding: utf-8 -*-
import re, sys
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})

# A. 东财 data center 创新高页面?
for u in ("https://data.eastmoney.com/cxg/", "https://data.eastmoney.com/stock/cxg.html"):
    try:
        r = S.get(u, headers={"Referer": "https://data.eastmoney.com/"}, timeout=12)
        print("PAGE", u, r.status_code, len(r.text), r.url)
    except Exception as e:
        print("PAGE FAIL", u, e)

# B. 腾讯 rank API 探测
cands = [
    ("https://proxy.finance.qq.com/ifzqgtimg/appstock/app/mktHs/rank", {"board_type": "cxg", "sort_field": "zdf", "direct": "desc", "offset": 0, "count": 10}),
    ("https://proxy.finance.qq.com/ifzqgtimg/appstock/app/rank/rankList", {"board_type": "cxg", "sort_field": "zdf", "direct": "desc", "offset": 0, "count": 10}),
]
for u, p in cands:
    try:
        r = S.get(u, params=p, headers={"Referer": "https://gu.qq.com/"}, timeout=12)
        print("\nTENCENT", u, r.status_code, r.text[:400])
    except Exception as e:
        print("TENCENT FAIL", u, e)

# C. 同花顺带 cookie 的 ajax
s2 = requests.Session(); s2.trust_env = False
s2.headers.update({"User-Agent": UA})
try:
    s2.get("https://q.10jqka.com.cn/", timeout=10)
    s2.get("https://data.10jqka.com.cn/rank/cxg/", timeout=10)
    print("\nTHS cookies:", list(s2.cookies.keys()))
    r = s2.get("https://data.10jqka.com.cn/rank/cxg/board/1/field/zdf/order/desc/page/1/ajax/1/",
               headers={"Referer": "https://data.10jqka.com.cn/rank/cxg/", "X-Requested-With": "XMLHttpRequest"}, timeout=12)
    r.encoding = "gbk"
    print("THS ajax with cookies:", r.status_code, len(r.text))
    rows = re.findall(r"<tr>(.*?)</tr>", r.text, re.S)
    print("rows", len(rows))
    for row in rows[1:3]:
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        print(cells[:12])
except Exception as e:
    print("THS FAIL", e)
