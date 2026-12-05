# -*- coding: utf-8 -*-
"""Probe eastmoney datacenter reports for 增减持 / 回购 / 募资(再融资)."""
import json
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA})
URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"

NAMES = [
    # 增减持
    "RPT_SHAREHOLD_DETAIL", "RPT_SHARE_HOLD_DETAIL", "RPT_HOLDER_INCREASE",
    "RPT_HOLD_DETAIL", "RPT_SHAREHOLD_PLAN", "RPT_SHAREHOLD",
    # 回购
    "RPT_BUYBACK_PLAN", "RPT_BUYBACK", "RPT_REPURCHASE", "RPT_STOCK_REPURCHASE",
    "RPT_BUYBACK_DETAIL", "RPT_REPURCHASE_PLAN",
    # 募资/再融资
    "RPT_PRIVATE_PLACEMENT", "RPT_ADD_ISSUE", "RPT_REFINANCE", "RPT_SEO",
    "RPT_CONVERTIBLE_BOND", "RPT_RAISE_FUND", "RPT_SEO_DETAIL", "RPT_PRIVATEPLACEMENT",
]


def probe(rn):
    p = {"reportName": rn, "columns": "ALL", "pageNumber": "1", "pageSize": "2",
         "source": "WEB", "client": "WEB"}
    try:
        d = S.get(URL, params=p, timeout=15).json()
        res = d.get("result") or {}
        data = res.get("data") or []
        if data:
            print(f"  ✅ {rn} n={len(data)} count={res.get('count')} keys={list(data[0].keys())[:18]}")
            print("     sample:", json.dumps(data[0], ensure_ascii=False)[:360])
            return True
        print(f"  -- {rn} empty msg={d.get('message')}")
    except Exception as e:
        print(f"  ERR {rn} {type(e).__name__} {str(e)[:50]}")
    return False


if __name__ == "__main__":
    for rn in NAMES:
        probe(rn)
