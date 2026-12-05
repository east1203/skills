# -*- coding: utf-8 -*-
import json
d = json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_nanya.json", encoding="utf-8"))

print("=== QUOTE ===")
print(json.dumps(d["quote"], ensure_ascii=False))

k = d.get("kline", {})
print("\n=== KLINE ===")
print({x: k.get(x) for x in ["n","first","ma5","ma10","ma20","ma60","ma120","hi_252","lo_252","hi_date","lo_date","hi_all","hi_all_date"]})
print("last:", k.get("last"))
print("recent20:")
for r in k.get("recent20", []):
    print(f"  {r['d']} O{r['o']:.2f} C{r['c']:.2f} H{r['h']:.2f} L{r['l']:.2f} V{r['v']:.0f}")

print("\n=== INCOME (cumulative) ===")
for r in (d.get("income") or [])[:16]:
    biz = r.get("BIZINCO"); cost = r.get("BIZCOST"); pn = r.get("PARENETP")
    gm = (1 - cost/biz)*100 if biz and cost else None
    print(f"{r['date']} pub{r.get('pub')} rev={biz/1e8 if biz else None} cost={cost/1e8 if cost else None} GM={gm and round(gm,2)} NP={pz/1e8 if (pz:=r.get('NETPROFIT')) else None} parent={pn/1e8 if pn else None} op={r.get('PERPROFIT') and r.get('PERPROFIT')/1e8} rd={r.get('DEVEEXPE') and r.get('DEVEEXPE')/1e8} fin={r.get('FINEXPE') and r.get('FINEXPE')/1e8} eps={r.get('BASICEPS')}")

print("\n=== BALANCE ===")
B = ["MONEFUND","TRADFINASSET","ACCOUNTRECE","INVENTORIES","TOTALCURLIASSETS","FIXEDASSET","CONSINPROG","INTANASSET","GOODWILL","TOTALASSET","SHORTTERMBORR","ACCOUNTPAYABLE","LONGTERMBORR","TOTALLIAB","PARESHARRIGH","TOTALSHARRIGH"]
for r in (d.get("balance") or [])[:10]:
    print(r['date'], r.get('pub'), {x: (round(r.get(x)/1e8,3) if isinstance(r.get(x),(int,float)) and r.get(x) is not None else None) for x in B})

print("\n=== CASH ===")
for r in (d.get("cash") or [])[:10]:
    print(r['date'], r.get('pub'), {x: (round(r.get(x)/1e8,3) if isinstance(r.get(x),(int,float)) and r.get(x) is not None else None) for x in ["SALEGOODSSERVICERECECASH","NETCASHFLOWOP","NETCASHFLOWINV","NETCASHFLOWFINA","CASHEQUINCNET"]})
print("CASH KEYS:", sorted([x for x in (d.get('cash') or [{}])[0].keys() if not x.startswith('_')])[:80])

print("\n=== MARGIN (latest 6) ===")
m = d.get("margin")
if isinstance(m, list):
    for r in m[:6]: print({kk: r.get(kk) for kk in list(r.keys())[:12]})
else: print(m)

print("\n=== HOLDERS ===")
h = d.get("holders")
if isinstance(h, list):
    for r in h[:12]: print({kk: r.get(kk) for kk in list(r.keys())[:10]})
else: print(h)

print("\n=== HOLDER NUM ===")
hn = d.get("holdernum")
if isinstance(hn, list):
    for r in hn[:8]: print({kk: r.get(kk) for kk in list(r.keys())[:10]})
else: print(hn)

print("\n=== REPORTS ===")
rp = d.get("reports")
if isinstance(rp, list):
    for r in rp[:15]: print(r)
else: print(rp)
