# -*- coding: utf-8 -*-
import requests, urllib.request, json
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
CODES=["600183","603186","002636","300476","002463","002916","688519","688519"]
def quote(codes):
    pre=[]
    for c in codes:
        pre.append(("sh" if c.startswith("6") else "sz")+c)
    u="https://qt.gtimg.cn/q="+",".join(set(pre))
    req=urllib.request.Request(u); req.add_header("User-Agent","Mozilla/5.0")
    data=urllib.request.urlopen(req,timeout=10).read().decode("gbk")
    out={}
    for line in data.strip().split(";"):
        if '"' not in line: continue
        v=line.split('"')[1].split("~")
        if len(v)<53: continue
        def f(i):
            try: return float(v[i])
            except: return None
        out[v[2]]={"name":v[1],"price":f(3),"chg":f(32),"pe":f(39),"pb":f(46),"mcap":f(45),"float":f(44),"turn":f(38)}
    return out
print("=== PEERS QUOTE ===")
for k,x in quote(CODES).items():
    print(k, x)

def sina_full(code, source):
    prefix="sh" if code.startswith("6") else "sz"
    url="https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    p={"paperCode":f"{prefix}{code}","source":source,"type":"0","page":"1","num":"16"}
    d=requests.get(url,params=p,headers={"User-Agent":UA},timeout=20).json()
    blk=d.get("result",{}).get("data",{}); rl=blk.get("report_list",{})
    rows=[]
    for k in sorted(rl.keys(),reverse=True):
        rep=rl[k]
        if not isinstance(rep,dict): continue
        row={"date":k}
        for it in rep.get("data",[]):
            v=it.get("item_value")
            try: row[it.get("item_field")]=float(v) if v not in (None,"","None") else None
            except: row[it.get("item_field")]=v
        rows.append(row)
    return rows
print("\n=== PEERS 9M2026 ===")
for c in ["600183","603186","002636","688519"]:
    try:
        rs=sina_full(c,"lrb")
        r=[x for x in rs if x["date"]=="20260930"]
        if r:
            r=r[0]; rev=r.get("BIZINCO"); cost=r.get("BIZCOST")
            print(c,"rev",round(rev/1e8,2) if rev else None,"GM",round((1-cost/rev)*100,2) if rev and cost else None,
                  "NP",round((r.get("PARENETP") or 0)/1e8,2),"rd%",round((r.get("DEVEEXPE") or 0)/rev*100,2) if rev else None)
        # 2025 annual
        r=[x for x in rs if x["date"]=="20251231"]
        if r:
            r=r[0]; rev=r.get("BIZINCO"); cost=r.get("BIZCOST")
            print("   2025A rev",round(rev/1e8,2),"GM",round((1-cost/rev)*100,2),"NP",round((r.get("PARENETP") or 0)/1e8,2))
    except Exception as e:
        print(c,"ERR",e)
print("\n=== NANYA 2020-21 ===")
for r in sina_full("688519","lrb"):
    if r["date"] in ("20201231","20211231"):
        rev=r.get("BIZINCO");cost=r.get("BIZCOST")
        print(r["date"],"rev",round(rev/1e8,2),"GM",round((1-cost/rev)*100,2),"NP",round((r.get("PARENETP") or 0)/1e8,2),"EPS",r.get("BASICEPS"))
