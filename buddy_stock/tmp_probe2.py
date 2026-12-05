# -*- coding: utf-8 -*-
import requests, json
CODE="688519"; UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
def em(report, filt="", ps=12, sc="", st="-1"):
    p={"reportName":report,"columns":"ALL","filter":filt,"pageNumber":"1","pageSize":str(ps),
       "sortColumns":sc,"sortTypes":st,"source":"WEB","client":"WEB"}
    try:
        r=requests.get("https://datacenter-web.eastmoney.com/api/data/v1/get",params=p,
                       headers={"User-Agent":UA},timeout=12).json()
        return (r.get("result") or {}).get("data") or []
    except Exception as e:
        return [{"err":str(e)}]

print("=== TOP HOLDERS ===")
for r in em("RPT_F10_EH_HOLDERS", f'(SECUCODE="{CODE}.SH")', 12, "END_DATE,HOLDER_RANK", "-1"):
    print(r.get("END_DATE","")[:10], r.get("HOLDER_RANK"), r.get("HOLDER_NAME"), r.get("HOLD_NUM_RATIO"), r.get("HOLD_NUM_CHANGE"), r.get("HOLDER_TYPE"))
print("\n=== FREE FLOAT HOLDERS ===")
for r in em("RPT_F10_EH_FREEHOLDERS", f'(SECUCODE="{CODE}.SH")', 12, "END_DATE,HOLDER_RANK", "-1"):
    print(r.get("END_DATE","")[:10], r.get("HOLDER_RANK"), r.get("HOLDER_NAME"), r.get("FREE_HOLDNUM_RATIO"), r.get("HOLD_NUM_CHANGE"))
print("\n=== HOLDER NUM probes ===")
for rn in ["RPT_F10_EH_HOLDERNUM","RPT_HOLDERNUM","RPT_HOLDERNUMLATEST"]:
    r=em(rn, f'(SECUCODE="{CODE}.SH")' if "F10" in rn else f'(SECURITY_CODE="{CODE}")', 10, "END_DATE")
    print(rn, len(r))
    for x in r[:8]: print("  ", {k:x.get(k) for k in ["END_DATE","HOLDER_NUM","HOLDER_NUM_RATIO","PRE_HOLDER_NUM"]})
print("\n=== DIVIDEND ===")
for r in em("RPT_SHAREBONUS_DET", f'(SECURITY_CODE="{CODE}")', 12, "REPORT_DATE"):
    print(r.get("REPORT_DATE","")[:10], r.get("IMPL_PLAN_PROFILE"), r.get("EX_DIVIDEND_DATE","")[:10], r.get("ASSIGN_PROGRESS"))
print("\n=== LIFT ===")
for r in em("RPT_LIFT_STAGE", f'(SECURITY_CODE="{CODE}")', 10, "FREE_DATE", "1"):
    print(r.get("FREE_DATE","")[:10], r.get("FREE_SHARES_TYPE"), r.get("ABLE_FREE_SHARES"), r.get("TOTAL_RATIO"), r.get("LIFT_MARKET_CAP"))
print("\n=== MARGIN 20 ===")
ml=em("RPTA_WEB_RZRQ_GGMX", f'(SCODE="{CODE}")', 25, "DATE")
for r in ml:
    print(r.get("DATE","")[:10], "RZYE", round((r.get("RZYE") or 0)/1e8,2), "RZRQYE", round((r.get("RZRQYE") or 0)/1e8,2), "RZJME", round((r.get("RZJME") or 0)/1e4,1))
