# -*- coding: utf-8 -*-
"""贸易战候选池 - 2026Q3业绩(单季拆分) + 东财研报一致预期"""
import requests, json, time, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Referer":"https://data.eastmoney.com/"}
DC="https://datacenter-web.eastmoney.com/api/data/v1/get"

CODES=["600111","000831","600392","300748","600549","000657","002155","002428","600301",
       "002371","688012","688072","688361","688019","300666","600760","600893",
       "600598","601952","601919","600547"]

def perf(report_date, codes):
    flt='(SECURITY_CODE in (' + ",".join(f'"{c}"' for c in codes) + f'))(REPORTDATE=\'{report_date}\')'
    params={"reportName":"RPT_LICO_FN_CPD","columns":"ALL","filter":flt,
            "pageNumber":"1","pageSize":"100","sortColumns":"SECURITY_CODE","sortTypes":"1",
            "source":"WEB","client":"WEB"}
    r=requests.get(DC,params=params,headers=UA,timeout=20); d=r.json()
    rows=(d.get("result") or {}).get("data") or []
    return {x["SECURITY_CODE"]:x for x in rows}

dates=["2026-09-30","2025-09-30","2026-06-30","2025-06-30"]
perfdata={}
for dt in dates:
    try:
        perfdata[dt]=perf(dt,CODES)
    except Exception as e:
        perfdata[dt]={}; print("PERF ERR",dt,e)
    time.sleep(0.4)

def val(d,k):
    x=d.get(k) if d else None
    try: return float(x)
    except: return None

fin={}
for c in CODES:
    r={}
    for dt in dates:
        d=perfdata.get(dt,{}).get(c)
        r[dt]={"rev":val(d,"TOTAL_OPERATE_INCOME"),"rev_yoy":val(d,"YSTZ"),
               "np":val(d,"PARENT_NETPROFIT"),"np_yoy":val(d,"SJLTZ"),
               "gm":val(d,"XSMLL"),"roe":val(d,"WEIGHTAVG_ROE"),"eps":val(d,"BASIC_EPS"),
               "name":d.get("SECURITY_NAME_ABBR") if d else None}
    # Q3 single quarter
    try:
        q3_rev=r["2026-09-30"]["rev"]-r["2026-06-30"]["rev"]
        q3_np=r["2026-09-30"]["np"]-r["2026-06-30"]["np"]
        q3_rev25=r["2025-09-30"]["rev"]-r["2025-06-30"]["rev"]
        q3_np25=r["2025-09-30"]["np"]-r["2025-06-30"]["np"]
        r["q3"]={"rev":q3_rev,"np":q3_np,
                 "rev_yoy":(q3_rev/q3_rev25-1)*100 if q3_rev25 else None,
                 "np_yoy":(q3_np/q3_np25-1)*100 if q3_np25 else None}
    except Exception:
        r["q3"]=None
    fin[c]=r

# 研报一致预期
REPORT_API="https://reportapi.eastmoney.com/report/list"
reports={}
for c in ["600111","000831","600392","300748","600549","000657","002155","002428",
          "002371","688012","688072","688361","688019","601919"]:
    try:
        params={"industryCode":"*","pageSize":"12","industry":"*","rating":"*","ratingChange":"*",
                "beginTime":"2026-06-01","endTime":"2026-12-31","pageNo":"1","fields":"",
                "qType":"0","orgCode":"","code":c,"rcode":"","p":"1","pageNum":"1","pageNumber":"1"}
        rr=requests.get(REPORT_API,params=params,headers=UA,timeout=20); d=rr.json()
        rows=d.get("data") or []
        reports[c]=[{"date":x.get("publishDate","")[:10],"org":x.get("orgSName"),
                     "title":x.get("title"),"rating":x.get("emRatingName"),
                     "eps26":x.get("predictThisYearEps"),"eps27":x.get("predictNextYearEps")} for x in rows[:8]]
    except Exception as e:
        reports[c]=[{"err":str(e)}]
    time.sleep(0.35)

out=r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_tradewar_fund.json"
json.dump({"fin":fin,"reports":reports},open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)

print(f"{'代码':<8}{'名称':<10}{'9M营收亿':>9}{'营收同比':>8}{'9M归母亿':>9}{'归母同比':>8}{'Q3营收亿':>9}{'Q3同比':>8}{'Q3归母亿':>9}{'Q3同比':>9}{'毛利率':>7}")
for c,r in fin.items():
    n=(r.get("2026-09-30") or {}).get("name") or c
    q=r.get("q3") or {}
    def f(v,p=1,scale=1):
        return f"{v/scale:.{p}f}" if isinstance(v,(int,float)) else "-"
    print(f"{c:<8}{n:<10}{f(r['2026-09-30']['rev'],1,1e8):>9}{f(r['2026-09-30']['rev_yoy']):>8}{f(r['2026-09-30']['np'],1,1e8):>9}{f(r['2026-09-30']['np_yoy']):>8}{f(q.get('rev'),1,1e8):>9}{f(q.get('rev_yoy')):>8}{f(q.get('np'),1,1e8):>9}{f(q.get('np_yoy')):>9}{f(r['2026-09-30']['gm']):>7}")

print("\n--- 近期研报（标题/评级/EPS预测） ---")
for c,rs in reports.items():
    print(f"\n[{c}]")
    for x in rs[:6]:
        if "err" in x: print("  ERR",x["err"]); continue
        print(f"  {x['date']} {x['org']} | {x['rating']} | EPS26={x['eps26']} EPS27={x['eps27']} | {str(x['title'])[:46]}")
print("\nsaved ->",out)
