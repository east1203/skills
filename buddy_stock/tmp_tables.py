# -*- coding: utf-8 -*-
import json
d=json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_nanya.json",encoding="utf-8"))
Y=1e8
inc={r['date']:r for r in d['income']}
bal={r['date']:r for r in d['balance']}
csh={r['date']:r for r in d['cash']}
def g(r,k):
    v=r.get(k)
    return None if v is None else round(v/Y,3)
print("=== ANNUAL ===")
for dt in ["20211231","20221231","20231231","20241231","20251231","20260930"]:
    r=inc.get(dt)
    if not r: continue
    rev=r.get('BIZINCO'); cost=r.get('BIZCOST')
    gm=round((1-cost/rev)*100,2) if rev and cost else None
    b=bal.get(dt,{})
    print(dt, "rev",g(r,'BIZINCO'),"GM",gm,"NP",g(r,'NETPROFIT'),"parent",g(r,'PARENETP'),
          "op",g(r,'PERPROFIT'),"rd",g(r,'DEVEEXPE'),"fin",g(r,'FINEXPE'),
          "EPS",r.get('BASICEPS'),"TA",g(b,'TOTASSET'),"TL",g(b,'TOTLIAB'),"EQ",g(b,'PARESHARRIGH'))

print("\n=== QUARTERLY SINGLE ===")
# build quarter from cumulative
def qsingle(rev_cum, cost_cum):
    pass
cum_dates=["20230331","20230630","20230930","20231231","20240331","20240630","20240930","20241231",
           "20250331","20250630","20250930","20251231","20260331","20260630","20260930"]
prevcum=None
for dt in cum_dates:
    r=inc.get(dt)
    if not r: continue
    rev=r.get('BIZINCO'); cost=r.get('BIZCOST'); np_=r.get('PARENETP')
    yr=dt[:4]
    if dt.endswith("0331"):
        qrev,qcost,qnp=rev,cost,np_
    else:
        pdt=cum_dates[cum_dates.index(dt)-1]
        pr=inc.get(pdt,{})
        qrev=rev-(pr.get('BIZINCO') or 0); qcost=cost-(pr.get('BIZCOST') or 0); qnp=np_-(pr.get('PARENETP') or 0)
    gm=round((1-qcost/qrev)*100,2) if qrev else None
    print(dt, "Qrev",round(qrev/Y,2) if qrev else None,"QGM",gm,"Qnp",round(qnp/Y,2) if qnp is not None else None)

print("\n=== BALANCE SNAP ===")
B=["CURFDS","TRADFINASSET","NOTESACCORECE","ACCORECE","RECFINANC","PREP","INVE","TOTCURRASSET",
   "FIXEDASSENET","CONSPROG","INTAASSET","GOODWILL","TOTASSET","SHORTTERMBORR","NOTESPAYA","ACCOPAYA",
   "CONTRACTLIAB","TOTCURRLIAB","LONGBORR","TOTLIAB","PARESHARRIGH","MINYSHARRIGH","TOTLIABSHAREQUI"]
for dt in ["20231231","20241231","20251231","20260630","20260930"]:
    b=bal.get(dt)
    if not b: continue
    print(dt, {x:g(b,x) for x in B})

print("\n=== CASH FLOW ===")
for dt in ["20221231","20231231","20241231","20251231","20260630","20260930"]:
    c=csh.get(dt)
    if not c: continue
    ocf=(c.get('BIZCASHINFL') or 0)-(c.get('BIZCASHOUTF') or 0)
    print(dt,"in",g(c,'BIZCASHINFL'),"out",g(c,'BIZCASHOUTF'),"OCF",round(ocf/Y,3),
          "INV",g(c,'INVNETCASHFLOW'),"FIN",g(c,'FINNETCFLOW'),
          "FIXEDC",g(c,'FIXEDASSETNETC'),"ACQ",g(c,'ACQUASSETCASH'),"INVPAYC",g(c,'INVPAYC'),
          "CASHEND",g(c,'FINALCASHBALA'))

print("\n=== CASH KEYS OF INTEREST ===")
c=csh.get("20260930",{})
for k in ['ACQUASSETCASH','FIXEDASSETNETC','INVPAYC','CONSPROG','OTHPAYC','BIZCASHINFL','BIZCASHOUTF','CASHFINALBALA','FINALCASHBALA']:
    print(k, c.get(k))
