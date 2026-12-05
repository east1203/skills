# -*- coding: utf-8 -*-
import sys, json, re, time, urllib.request
from datetime import datetime, timedelta, date as date_type
sys.stdout.reconfigure(encoding='utf-8')

import requests
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/117.0.0.0"
CODE = "300596"
OUT = {}

# ---------- 1. realtime quote (Tencent) ----------
def quote(code):
    prefix = "sh" if code.startswith(("6","9")) else ("bj" if code.startswith("8") else "sz")
    url = f"https://qt.gtimg.cn/q={prefix}{code}"
    req = urllib.request.Request(url); req.add_header("User-Agent", UA)
    data = urllib.request.urlopen(req, timeout=10).read().decode("gbk")
    for line in data.strip().split(";"):
        if '"' not in line: continue
        v = line.split('"')[1].split("~")
        if len(v) < 53: continue
        return {
            "name": v[1], "price": float(v[3]) if v[3] else 0, "last_close": float(v[4]) if v[4] else 0,
            "open": float(v[5]) if v[5] else 0, "time": v[30],
            "change_amt": float(v[31]) if v[31] else 0, "change_pct": float(v[32]) if v[32] else 0,
            "high": float(v[33]) if v[33] else 0, "low": float(v[34]) if v[34] else 0,
            "amount_wan": float(v[37]) if v[37] else 0, "turnover_pct": float(v[38]) if v[38] else 0,
            "pe_ttm": float(v[39]) if v[39] else None, "amplitude_pct": float(v[43]) if v[43] else 0,
            "mcap_yi": float(v[45]) if v[45] else 0, "float_mcap_yi": float(v[44]) if v[44] else 0,
            "pb": float(v[46]) if v[46] else None, "vol_ratio": float(v[49]) if v[49] else 0,
            "pe_static": float(v[52]) if v[52] else None,
        }
try:
    OUT["quote"] = quote(CODE)
except Exception as e:
    OUT["quote"] = {"error": str(e)}

# ---------- 2. daily kline 200 (Tencent fqkline) ----------
def kline(code, n=200):
    prefix = "sh" if code.startswith("6") else "sz"
    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={prefix}{code},day,,,{n},qfq"
    r = requests.get(url, headers={"User-Agent": UA}, timeout=15)
    d = r.json()
    node = d.get("data", {}).get(f"{prefix}{code}", {})
    arr = node.get("qfqday") or node.get("day") or []
    rows = []
    for it in arr:
        rows.append({"date": it[0], "open": float(it[1]), "close": float(it[2]),
                     "high": float(it[3]), "low": float(it[4]), "vol": float(it[5])})
    return rows
try:
    ks = kline(CODE, 220)
    OUT["kline_count"] = len(ks)
    OUT["kline_last6"] = ks[-6:]
    OUT["kline_first_date"] = ks[0]["date"] if ks else None
    closes = [x["close"] for x in ks]
    def ma(n): return round(sum(closes[-n:])/n, 2) if len(closes) >= n else None
    OUT["ma"] = {"ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60), "ma120": ma(120)}
    OUT["high_250"] = max(closes[-250:]) if closes else None
    OUT["low_250"] = min(closes[-250:]) if closes else None
    # max/min with dates over full available
    mx = max(ks, key=lambda x: x["close"]); mn = min(ks, key=lambda x: x["close"])
    OUT["kline_high_all"] = {"date": mx["date"], "close": mx["close"]}
    OUT["kline_low_all"] = {"date": mn["date"], "close": mn["close"]}
    # monthly-ish: sample every ~20 trading days
    OUT["kline_sampled"] = [{"date": ks[i]["date"], "close": ks[i]["close"]} for i in range(0, len(ks), 20)]
except Exception as e:
    OUT["kline_error"] = str(e)

# ---------- 3. Sina financial reports ----------
def parse_sina(code, source):
    prefix = "sh" if code.startswith("6") else "sz"
    url = "https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    params = {"paperCode": f"{prefix}{code}", "source": source, "type": "0", "page": "1", "num": "20"}
    r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=20)
    d = r.json()
    block = d.get("result", {}).get("data", {})
    rl = block.get("report_list", {})
    out = []
    if not isinstance(rl, dict): return out
    for k in sorted(rl.keys(), reverse=True):
        rep = rl[k]
        if not isinstance(rep, dict): continue
        row = {"report_date": k, "publish_date": rep.get("publish_date","")}
        for item in rep.get("data", []):
            f = item.get("item_field",""); val = item.get("item_value"); yoy = item.get("item_tongbi")
            row[f] = val
            if yoy not in ("", None): row[f+"_yoy"] = yoy
        out.append(row)
    return out
for src, key in [("lrb","income"),("fzb","balance"),("llb","cashflow")]:
    try:
        rows = parse_sina(CODE, src)
        keep = rows[:8]
        OUT[key] = keep
    except Exception as e:
        OUT[key+"_error"] = str(e)

# ---------- 4. reports by stock (eastmoney reportapi) ----------
def reports(code, begin, end, max_pages=4):
    url = "https://reportapi.eastmoney.com/report/list"
    s = requests.Session(); s.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
    recs = []
    for page in range(1, max_pages+1):
        params = {"industryCode":"*","pageSize":"100","industry":"*","rating":"*","ratingChange":"*",
                  "beginTime":begin,"endTime":end,"pageNo":str(page),"qType":"0","code":code,
                  "p":str(page),"pageNum":str(page),"pageNumber":str(page)}
        r = s.get(url, params=params, timeout=30)
        d = r.json(); data = d.get("data") or []
        if not data: break
        for rec in data:
            recs.append({"title":rec.get("title",""),"date":(rec.get("publishDate") or "")[:10],
                         "org":rec.get("orgSName",""),"rating":rec.get("emRatingName",""),
                         "eps26":rec.get("predictThisYearEps"),"eps27":rec.get("predictNextYearEps"),
                         "eps28":rec.get("predictNextTwoYearEps"),"pages":rec.get("attachPages",0)})
        time.sleep(0.3)
    return recs
try:
    OUT["reports"] = reports(CODE, "2026-09-01", "2026-12-04")
except Exception as e:
    OUT["reports_error"] = str(e)

# ---------- 5. announcements (cninfo) ----------
def anns(code, page_size=30):
    org_id = f"gssz0{code}"
    url = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
    payload = {"stock": f"{code},{org_id}", "tabName":"fulltext","pageSize":str(page_size),"pageNum":"1",
               "column":"","category":"","plate":"","seDate":"","searchkey":"","secid":"",
               "sortName":"","sortType":"","isHLtitle":"true"}
    r = requests.post(url, data=payload, headers={"User-Agent":UA,"Content-Type":"application/x-www-form-urlencoded",
        "Referer":"https://www.cninfo.com.cn/new/disclosure","Origin":"https://www.cninfo.com.cn"}, timeout=20)
    d = r.json(); rows=[]
    for it in d.get("announcements") or []:
        ts = it.get("announcementTime")
        ds = datetime.fromtimestamp(ts/1000).strftime("%Y-%m-%d") if isinstance(ts,(int,float)) else str(ts)[:10]
        rows.append({"date":ds,"title":it.get("announcementTitle",""),"type":it.get("announcementTypeName","")})
    return rows
try:
    OUT["announcements"] = anns(CODE, 40)
except Exception as e:
    OUT["announcements_error"] = str(e)

# ---------- 6. datacenter: holder change / margin / dividend / lockup / block ----------
DC = "https://datacenter-web.eastmoney.com/api/data/v1/get"
def dc(report, filt, size=15, sortcol="", sorttype="-1"):
    params={"reportName":report,"columns":"ALL","filter":filt,"pageNumber":"1","pageSize":str(size),
            "sortColumns":sortcol,"sortTypes":sorttype,"source":"WEB","client":"WEB"}
    r=requests.get(DC,params=params,headers={"User-Agent":UA},timeout=20)
    d=r.json()
    return (d.get("result") or {}).get("data") or []
try:
    OUT["holder"] = [{ "date":str(x.get("END_DATE",""))[:10],"num":x.get("HOLDER_NUM"),
        "chg":x.get("HOLDER_NUM_CHANGE"),"ratio":x.get("HOLDER_NUM_RATIO"),
        "avg":x.get("AVG_FREE_SHARES")} for x in dc("RPT_HOLDERNUMLATEST", f'(SECURITY_CODE="{CODE}")', 8, "END_DATE","-1")]
except Exception as e: OUT["holder_error"]=str(e)
try:
    OUT["margin"] = [{ "date":str(x.get("DATE",""))[:10],"rzye":x.get("RZYE"),"rzrqye":x.get("RZRQYE")}
        for x in dc("RPTA_WEB_RZRQ_GGMX", f'(SCODE="{CODE}")', 8, "DATE","-1")]
except Exception as e: OUT["margin_error"]=str(e)
try:
    OUT["dividend"] = [{ "date":str(x.get("EX_DIVIDEND_DATE",""))[:10],"bonus":x.get("PRETAX_BONUS_RMB"),
        "plan":x.get("ASSIGN_PROGRESS","")} for x in dc("RPT_SHAREBONUS_DET", f'(SECURITY_CODE="{CODE}")', 6, "EX_DIVIDEND_DATE","-1")]
except Exception as e: OUT["div_error"]=str(e)
try:
    today = "2026-12-03"; end=(datetime.strptime(today,"%Y-%m-%d")+timedelta(days=365)).strftime("%Y-%m-%d")
    OUT["lockup"] = [{ "date":str(x.get("FREE_DATE",""))[:10],"type":x.get("LIMITED_STOCK_TYPE",""),
        "shares":x.get("FREE_SHARES_NUM"),"ratio":x.get("FREE_RATIO")}
        for x in dc("RPT_LIFT_STAGE", f'(SECURITY_CODE="{CODE}")(FREE_DATE>=\'{today}\')(FREE_DATE<=\'{end}\')', 10, "FREE_DATE","1")]
except Exception as e: OUT["lockup_error"]=str(e)
try:
    OUT["block"] = [{ "date":str(x.get("TRADE_DATE",""))[:10],"price":x.get("DEAL_PRICE"),
        "close":x.get("CLOSE_PRICE"),"amount":x.get("DEAL_AMT")}
        for x in dc("RPT_DATA_BLOCKTRADE", f'(SECURITY_CODE="{CODE}")', 8, "TRADE_DATE","-1")]
except Exception as e: OUT["block_error"]=str(e)

# ---------- 7. stock info ----------
try:
    url="https://push2.eastmoney.com/api/qt/stock/get"
    params={"fltt":"2","invt":"2","fields":"f57,f58,f84,f85,f127,f116,f117,f189,f43,f162,f167","secid":f"0.{CODE}"}
    d=requests.get(url,params=params,headers={"User-Agent":UA},timeout=10).json().get("data",{})
    OUT["stock_info"]={"name":d.get("f58"),"industry":d.get("f127"),"total_shares":d.get("f84"),
        "float_shares":d.get("f85"),"mcap":d.get("f116"),"float_mcap":d.get("f117"),
        "list_date":str(d.get("f189")),"pe":d.get("f162"),"pb":d.get("f167")}
except Exception as e: OUT["info_error"]=str(e)

with open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_lianlong_1203.json","w",encoding="utf-8") as f:
    json.dump(OUT, f, ensure_ascii=False, indent=1, default=str)
print("OK saved")
print(json.dumps(OUT.get("quote",{}), ensure_ascii=False))
print("kline_last6:", json.dumps(OUT.get("kline_last6"), ensure_ascii=False))
print("ma:", json.dumps(OUT.get("ma"), ensure_ascii=False))
print("reports_count:", len(OUT.get("reports",[])))
print("ann_count:", len(OUT.get("announcements",[])))
