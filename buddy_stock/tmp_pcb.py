# -*- coding: utf-8 -*-
import requests, urllib.request, json
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
CODES=[("688519","南亚新材","CCL"),("600183","生益科技","CCL"),("603186","华正新材","CCL"),
       ("002636","金安国纪","CCL"),("300476","胜宏科技","PCB"),("002463","沪电股份","PCB"),
       ("002916","深南电路","PCB"),("688183","生益电子","PCB"),("603228","景旺电子","PCB")]

def quote(codes):
    pre=[("sh" if c.startswith("6") else "sz")+c for c,_,_ in codes]
    u="https://qt.gtimg.cn/q="+",".join(pre)
    req=urllib.request.Request(u); req.add_header("User-Agent","Mozilla/5.0")
    data=urllib.request.urlopen(req,timeout=15).read().decode("gbk")
    out={}
    for line in data.strip().split(";"):
        if '"' not in line: continue
        v=line.split('"')[1].split("~")
        if len(v)<53: continue
        def f(i):
            try: return float(v[i])
            except: return None
        out[v[2]]={"name":v[1],"price":f(3),"chg":f(32),"pe":f(39),"pb":f(46),"mcap":f(45),"turn":f(38)}
    return out

def sina_full(code, source, num=10):
    prefix="sh" if code.startswith("6") else "sz"
    url="https://quotes.sina.cn/cn/api/openapi.php/CompanyFinanceService.getFinanceReport2022"
    p={"paperCode":f"{prefix}{code}","source":source,"type":"0","page":"1","num":str(num)}
    d=requests.get(url,params=p,headers={"User-Agent":UA},timeout=20).json()
    blk=d.get("result",{}).get("data",{}); rl=blk.get("report_list",{})
    rows={}
    for k,rep in rl.items():
        if not isinstance(rep,dict): continue
        row={}
        for it in rep.get("data",[]):
            val=it.get("item_value")
            try: row[it.get("item_field")]=float(val) if val not in (None,"","None") else None
            except: row[it.get("item_field")]=val
        rows[k]=row
    return rows

def kline(code, n=260):
    u=f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={'sh' if code.startswith('6') else 'sz'}{code},day,,,{n},qfq"
    try:
        d=requests.get(u,headers={"User-Agent":UA},timeout=20).json()
        node=d["data"][("sh" if code.startswith("6") else "sz")+code]
        arr=node.get("qfqday") or node.get("day")
        cl=[float(x[2]) for x in arr]
        return {"last":cl[-1],"ma20":round(sum(cl[-20:])/20,2),"ma60":round(sum(cl[-60:])/60,2),
                "hi252":max(float(x[3]) for x in arr[-252:]),"lo252":min(float(x[4]) for x in arr[-252:])}
    except Exception as e:
        return {"err":str(e)}

q=quote(CODES)
res=[]
for code,name,seg in CODES:
    inc=sina_full(code,"lrb"); bal=sina_full(code,"fzb",6); csh=sina_full(code,"llb",6)
    def g(dt,k):
        return (inc.get(dt) or {}).get(k)
    def sub(dt,k1,k2=None):
        a=g(dt,k1) or 0; b=(g(dt,k2) if k2 else 0) or 0; return a-b
    r={"code":code,"name":name,"seg":seg}
    r.update(q.get(code,{}))
    # 9M26 vs 9M25
    r["rev9"]=g("20260930","BIZINCO"); r["rev9_25"]=g("20250930","BIZINCO")
    r["np9"]=g("20260930","PARENETP"); r["np9_25"]=g("20250930","PARENETP")
    r["cost9"]=g("20260930","BIZCOST")
    # Q3 single 26 and 25
    r["q3_rev"]=sub("20260930","BIZINCO")-0  # placeholder
    r["q3_rev"]=(g("20260930","BIZINCO") or 0)-(g("20260630","BIZINCO") or 0)
    r["q3_cost"]=(g("20260930","BIZCOST") or 0)-(g("20260630","BIZCOST") or 0)
    r["q3_np"]=(g("20260930","PARENETP") or 0)-(g("20260630","PARENETP") or 0)
    r["q2_rev"]=(g("20260630","BIZINCO") or 0)-(g("20260331","BIZINCO") or 0)
    r["q2_cost"]=(g("20260630","BIZCOST") or 0)-(g("20260331","BIZCOST") or 0)
    r["q3_rev25"]=(g("20250930","BIZINCO") or 0)-(g("20250630","BIZINCO") or 0)
    r["q3_np25"]=(g("20250930","PARENETP") or 0)-(g("20250630","PARENETP") or 0)
    # annual 2025
    r["rev25"]=g("20251231","BIZINCO"); r["np25"]=g("20251231","PARENETP"); r["cost25"]=g("20251231","BIZCOST")
    # balance
    b=bal.get("20260930") or {}
    r["TA"]=b.get("TOTASSET"); r["TL"]=b.get("TOTLIAB"); r["INV"]=b.get("INVE")
    r["AR"]=b.get("ACCORECE"); r["NAR"]=b.get("NOTESACCORECE"); r["CASH"]=b.get("CURFDS")
    # cash flow
    c=csh.get("20260930") or {}
    r["OCF"]=(c.get("BIZCASHINFL") or 0)-(c.get("BIZCASHOUTF") or 0)
    r["RD"]=g("20260930","DEVEEXPE")
    r["k"]=kline(code)
    res.append(r)

json.dump(res,open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_pcb.json","w",encoding="utf-8"),ensure_ascii=False)
Y=1e8
print(f"{'name':8}{'seg':4}{'price':>8}{'PE':>7}{'PB':>6}{'mcap':>8}{'9Mrev':>8}{'revYOY':>8}{'9Mnp':>8}{'npYOY':>8}{'Q3rev':>8}{'Q3yoy':>8}{'Q3np':>7}{'Q3npYOY':>8}{'GM9':>6}{'GMQ3':>6}{'OCF9':>7}{'debt':>6}")
for r in res:
    def pct(a,b): return round((a/b-1)*100,1) if a and b else None
    gm9=round((1-(r['cost9'] or 0)/(r['rev9'] or 1))*100,1) if r['rev9'] else None
    gmq3=round((1-r['q3_cost']/r['q3_rev'])*100,1) if r['q3_rev'] else None
    debt=round((r['TL'] or 0)/(r['TA'] or 1)*100,1) if r['TA'] else None
    print(f"{r['name']:8}{r['seg']:4}{r['price']:>8}{r['pe']:>7}{r['pb']:>6}{r['mcap']:>8}"
          f"{(r['rev9'] or 0)/Y:>8.1f}{str(pct(r['rev9'],r['rev9_25'])):>8}{(r['np9'] or 0)/Y:>8.2f}{str(pct(r['np9'],r['np9_25'])):>8}"
          f"{r['q3_rev']/Y:>8.1f}{str(pct(r['q3_rev'],r['q3_rev25'])):>8}{r['q3_np']/Y:>7.2f}{str(pct(r['q3_np'],r['q3_np25'])):>8}"
          f"{str(gm9):>6}{str(gmq3):>6}{(r['OCF'] or 0)/Y:>7.2f}{str(debt):>6}")
print("\nDETAIL")
for r in res:
    print(r['name'],"2025 rev",round((r['rev25'] or 0)/Y,1),"GM",round((1-(r['cost25'] or 0)/(r['rev25'] or 1))*100,1),
          "np",round((r['np25'] or 0)/Y,2),"| AR",round((r['NAR'] or 0)/Y,1),"INV",round((r['INV'] or 0)/Y,1),
          "CASH",round((r['CASH'] or 0)/Y,1),"RD%",round((r['RD'] or 0)/(r['rev9'] or 1)*100,1),"| k",r['k'])
