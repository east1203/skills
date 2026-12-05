# -*- coding: utf-8 -*-
import sys, json, requests, time
sys.stdout.reconfigure(encoding='utf-8')
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0"
CODE="300596"
J=json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_lianlong_1203.json",encoding="utf-8"))

print("=== cashflow raw keys sample ===")
if J.get("cashflow"):
    r=J["cashflow"][0]
    ks=[k for k in r.keys() if not k.endswith("_yoy")]
    print("date",r["report_date"])
    for k in ks:
        v=r.get(k)
        if v not in (None,"","0.000000"): print(f"  {k}={v}")
else:
    print("no cashflow", J.get("cashflow_error"))

# fetch annual num=40 income for 2022,2023
def parse_sina(code, source, num=40):
    prefix="sz"
    url="https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    params={"paperCode":f"{prefix}{code}","source":source,"type":"0","page":"1","num":str(num)}
    d=requests.get(url,params=params,headers={"User-Agent":UA},timeout=25).json()
    rl=d.get("result",{}).get("data",{}).get("report_list",{})
    out=[]
    if isinstance(rl,dict):
        for k in sorted(rl,reverse=True):
            rep=rl[k]; row={"report_date":k,"publish_date":rep.get("publish_date","")}
            for it in rep.get("data",[]):
                row[it.get("item_field","")]=it.get("item_value")
            out.append(row)
    return out

print("\n=== ANNUAL income 2019-2025 ===")
inc=parse_sina(CODE,"lrb",60)
for r in inc:
    if r["report_date"].endswith("1231"):
        rev=float(r.get("BIZINCO") or 0); cost=float(r.get("BIZCOST") or 0); par=float(r.get("PARENETP") or 0)
        gm=(rev-cost)/rev*100 if rev else 0
        print(f"{r['report_date']}: rev={rev/1e8:.3f}亿 gm={gm:.2f}% 归母={par/1e8:.4f}亿 EPS={r.get('BASICEPS')} 研发={float(r.get('DEVEEXPE') or 0)/1e8:.3f}")

print("\n=== CASHFLOW (llb) 2024-2026 key ===")
cf=parse_sina(CODE,"llb",50)
KEY={"NETCASHFLOWOP":"经营现金流净额","NETCASHFLOWINV":"投资现金流净额","NETCASHFLOWFINA":"筹资现金流净额",
     "SALEGOODSSERVICERECECASH":"销售商品收到现金","CASHEQUENDBAL":"期末现金"}
for r in cf[:10]:
    print(r["report_date"], {lbl: round(float(r.get(k) or 0)/1e8,3) for k,lbl in KEY.items()})

# announcements retry
print("\n=== ANNOUNCEMENTS retry ===")
def anns(code):
    url="https://www.cninfo.com.cn/new/hisAnnouncement/query"
    payload={"stock":f"{code},gssz0{code}","tabName":"fulltext","pageSize":"50","pageNum":"1",
             "column":"szse","category":"","plate":"sz","seDate":"2026-01-01~2026-12-03",
             "searchkey":"","secid":"","sortName":"","sortType":"","isHLtitle":"true"}
    r=requests.post(url,data=payload,headers={"User-Agent":UA,"Content-Type":"application/x-www-form-urlencoded",
        "Referer":"https://www.cninfo.com.cn/new/disclosure","Origin":"https://www.cninfo.com.cn"},timeout=20)
    d=r.json()
    from datetime import datetime
    rows=[]
    for it in d.get("announcements") or []:
        ts=it.get("announcementTime")
        ds=datetime.fromtimestamp(ts/1000).strftime("%Y-%m-%d") if isinstance(ts,(int,float)) else str(ts)[:10]
        rows.append((ds,it.get("announcementTitle","")))
    return rows
try:
    for ds,t in anns(CODE):
        print(ds,t)
except Exception as e:
    print("ERR",e)
