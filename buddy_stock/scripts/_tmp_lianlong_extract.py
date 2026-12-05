# -*- coding: utf-8 -*-
import sys, json
sys.stdout.reconfigure(encoding='utf-8')
J = json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_lianlong_1203.json", encoding="utf-8"))

def f(x):
    try: return float(x)
    except: return None

print("=== QUOTE ===")
print(json.dumps(J["quote"], ensure_ascii=False))
print("MA", J.get("ma"), "high250", J.get("high_250"), "low250", J.get("low_250"))
print("high_all", J.get("kline_high_all"), "low_all", J.get("kline_low_all"))

print("\n=== INCOME periods ===")
inc = {r["report_date"]: r for r in J["income"]}
for d in sorted(inc, reverse=True):
    r = inc[d]
    rev=f(r["BIZINCO"]); cost=f(r["BIZCOST"]); par=f(r["PARENETP"]); npf=f(r["NETPROFIT"])
    op=f(r.get("PERPROFIT")); eps=f(r.get("BASICEPS")); dev=f(r.get("DEVEEXPE")); fin=f(r.get("FINEXPE"))
    gm = (rev-cost)/rev*100 if rev and cost else None
    print(f"{d} pub{r['publish_date']} rev={rev/1e8:.3f}亿 yoy={f(r.get('BIZINCO_yoy'))*100:.2f}% cost={cost/1e8:.3f} gm={gm:.2f}% op={op/1e8 if op else 0:.3f} 归母={par/1e8:.4f}亿 yoy={f(r.get('PARENETP_yoy'))*100:.2f}% 净利={npf/1e8:.3f} EPS={eps} 研发={dev/1e8 if dev else 0:.3f} 财务={fin/1e8 if fin else 0:.3f}")

print("\n=== quarterly single (rev/归母) ===")
def q(y, qn):
    # cumulative row keys
    key = f"{y}{['0331','0630','0930','1231'][qn-1]}"
    return inc.get(key)
for y in [2024,2025,2026]:
    print(f"--- {y} ---")
    prev_rev=prev_par=0
    for qn in [1,2,3,4]:
        cum = q(y,qn)
        if not cum: continue
        rev=f(cum["BIZINCO"]); par=f(cum["PARENETP"])
        sr = rev-prev_rev; sp = par-prev_par
        print(f" Q{qn}: rev={sr/1e8:.3f}亿 归母={sp/1e8:.4f}亿")
        prev_rev, prev_par = rev, par

print("\n=== BALANCE 20260930 key ===")
b = {r["report_date"]: r for r in J["balance"]}["20260930"]
for k,label in [("CURFDS","货币资金"),("TRADFINASSET","交易性金融资产"),("NOTESACCORECE","应收票据及账款"),
                ("ACCORECE","应收账款"),("INVE","存货"),("CONSPROGTOT","在建工程"),("FIXEDASSECLEATOT","固定资产"),
                ("GOODWILL","商誉"),("TOTASSET","总资产"),("SHORTTERMBORR","短期借款"),("LONGBORR","长期借款"),
                ("BDSPAYA","应付债券"),("TOTLIAB","总负债"),("PARESHARRIGH","归母权益"),("CONTRACTLIAB","合同负债")]:
    v=f(b.get(k)); print(f"{label}: {v/1e8:.3f}亿" if v else f"{label}: -")
print("资产负债率:", f(b["TOTLIAB"])/f(b["TOTASSET"])*100)

print("\n=== CASHFLOW periods ===")
for r in J.get("cashflow",[])[:8]:
    d=r["report_date"]
    ocf=f(r.get("NETCASHFLOWOP")); icf=f(r.get("NETCASHFLOWINV")); fcf=f(r.get("NETCASHFLOWFINA"))
    sale=f(r.get("SALEGOODSSERVICERECECASH"))
    print(f"{d}: OCF={ocf/1e8 if ocf else 0:.3f}亿 投资={icf/1e8 if icf else 0:.3f} 筹资={fcf/1e8 if fcf else 0:.3f} 销售收现={sale/1e8 if sale else 0:.2f}")

print("\n=== REPORTS (Sep-Dec) ===")
for r in J.get("reports",[]):
    print(f"{r['date']} {r['org']} [{r['rating']}] eps26={r['eps26']} eps27={r['eps27']} eps28={r['eps28']} p{r['pages']} | {r['title'][:60]}")

print("\n=== HOLDER ===")
print(json.dumps(J.get("holder"), ensure_ascii=False))
print("=== MARGIN ===")
print(json.dumps(J.get("margin"), ensure_ascii=False))
print("=== DIVIDEND ===")
print(json.dumps(J.get("dividend"), ensure_ascii=False))
print("=== LOCKUP ===")
print(json.dumps(J.get("lockup"), ensure_ascii=False))
print("=== BLOCK ===")
print(json.dumps(J.get("block"), ensure_ascii=False))
print("=== STOCK INFO ===")
print(json.dumps(J.get("stock_info"), ensure_ascii=False))
