# -*- coding: utf-8 -*-
"""Probe pre-market summary data sources: THS cxg, EM notices, LHB seats, sina intl, hot lists, ZT fields."""
import json, re, sys, time
import requests
sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = False
S.headers.update({"User-Agent": UA})

def show(tag, obj, n=600):
    s = json.dumps(obj, ensure_ascii=False) if not isinstance(obj, str) else obj
    print(f"\n===== {tag} =====\n{s[:n]}")

# 1) THS 创新高
try:
    r = S.get("https://data.10jqka.com.cn/dataapi/rank/cxg/",
              params={"page": 1, "limit": 20, "filter": "HS,GEM2STAR", "order_field": "199112", "order_type": 0, "date": "20261204"},
              headers={"Referer": "https://data.10jqka.com.cn/"}, timeout=15)
    show("THS cxg", r.text, 800)
except Exception as e:
    print("THS cxg FAIL", e)

# 2) EM 全市场公告
try:
    r = S.get("https://np-anotice-stock.eastmoney.com/api/security/ann",
              params={"sr": -1, "page_size": 50, "page_index": 1, "ann_type": "A", "client_source": "web"},
              headers={"Referer": "https://data.eastmoney.com/"}, timeout=15)
    j = r.json()
    lst = ((j.get("data") or {}).get("list")) or []
    show("EM notices", [{"t": x.get("title"), "d": x.get("notice_date"), "c": x.get("codes", [{}])[0].get("stock_code") if x.get("codes") else None, "n": (x.get("codes") or [{}])[0].get("short_name")} for x in lst[:8]])
except Exception as e:
    print("EM notices FAIL", e)

# 3) LHB 席位明细（营业部）
for rn in ("RPT_BILLBOARD_DAILYDETAILSBUY", "RPT_BILLBOARD_TRADEDETAIL", "RPT_BILLBOARD_DAILYDETAILSSELL"):
    try:
        r = S.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
                  params={"reportName": rn, "columns": "ALL", "filter": "(TRADE_DATE='2026-12-03')",
                          "pageNumber": 1, "pageSize": 10, "source": "WEB", "client": "WEB"},
                  timeout=15)
        j = r.json()
        rows = ((j.get("result") or {}).get("data")) or []
        show(f"LHB {rn} rows={len(rows)}", rows[:2], 900)
    except Exception as e:
        print(f"LHB {rn} FAIL", e)

# 4) sina 国际指数 / A50 / 美元指数
try:
    r = S.get("https://hq.sinajs.cn/list=int_nikkei,int_dax,int_ftse,int_dji,int_nasdaq,int_sp500,hf_CHA50CFD,DINIW",
              headers={"Referer": "https://finance.sina.com.cn/"}, timeout=10)
    r.encoding = "gbk"
    show("sina intl", r.text, 900)
except Exception as e:
    print("sina intl FAIL", e)

# 5) 人气榜 emappdata
try:
    r = S.post("https://emappdata.eastmoney.com/stockrank/getAllCurrentList",
               json={"appId": "appId01", "globalId": "786e4c21-70dc-435a-93bb-38", "marketType": "", "pageNo": 1, "pageSize": 10},
               headers={"Referer": "https://emappdata.eastmoney.com/stockrankhtml"}, timeout=12)
    show("EM hot rank", r.json(), 700)
except Exception as e:
    print("EM hot rank FAIL", e)

# 6) THS hot list
try:
    r = S.get("https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock",
              params={"stock_type": "a", "type": "hour", "list_type": "normal"},
              headers={"Referer": "https://eq.10jqka.com.cn/"}, timeout=12)
    j = r.json(); lst = ((j.get("data") or {}).get("stock_list")) or []
    show("THS hot", [(x.get("name"), x.get("rise_and_fall"), x.get("hot_rank_chg")) for x in lst[:8]])
except Exception as e:
    print("THS hot FAIL", e)

# 7) ZT pool sample fields
try:
    r = S.get("https://push2ex.eastmoney.com/getTopicZTPool",
              params={"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt", "Pageindex": 0,
                      "pagesize": 10, "sort": "lbc:desc", "date": "20261203"}, timeout=15)
    d = (r.json().get("data") or {})
    pool = d.get("pool") or []
    show("ZT pool fields", {"keys": list(pool[0].keys()) if pool else [], "sample": pool[:2], "tc": d.get("tc")}, 900)
except Exception as e:
    print("ZT pool FAIL", e)

# 8) 增减持 sample
try:
    r = S.get("https://datacenter-web.eastmoney.com/api/data/v1/get",
              params={"reportName": "RPT_SHARE_HOLDER_INCREASE", "columns": "ALL",
                      "filter": "(NOTICE_DATE>='2026-12-01')", "pageNumber": 1, "pageSize": 10,
                      "sortColumns": "NOTICE_DATE", "sortTypes": "-1", "source": "WEB", "client": "WEB"}, timeout=15)
    rows = ((r.json().get("result") or {}).get("data")) or []
    show("增减持", {"keys": list(rows[0].keys()) if rows else [], "sample": rows[:2]}, 1200)
except Exception as e:
    print("增减持 FAIL", e)
