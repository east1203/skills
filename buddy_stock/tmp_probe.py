# -*- coding: utf-8 -*-
import requests, json
CODE="688519"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
def em(report, filt="", ps=6, sc="", st="-1"):
    p={"reportName":report,"columns":"ALL","filter":filt,"pageNumber":"1","pageSize":str(ps),
       "sortColumns":sc,"sortTypes":st,"source":"WEB","client":"WEB"}
    try:
        r=requests.get("https://datacenter-web.eastmoney.com/api/data/v1/get",params=p,
                       headers={"User-Agent":UA},timeout=12).json()
        data=(r.get("result") or {}).get("data") or []
        return data
    except Exception as e:
        return [{"err":str(e)}]

d=json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_nanya.json",encoding="utf-8"))
print("BAL KEYS:", sorted([k for k in d['balance'][0].keys() if not k.startswith('_')]))
print("BAL SAMPLE:", {k:d['balance'][0].get(k) for k in list(d['balance'][0].keys())[:40]})
print()
print("CASH 2026Q3:", {k:d['cash'][0].get(k) for k in ['BIZCASHINFL','BIZCASHOUTF','CASHNETR','INVNETCASHFLOW','FINNETCFLOW','FIXEDASSETNETC','INVCASHINFL','INVCASHOUTF','FINCASHINFL','FINCASHOUTF']})
print("CASH 2025A:", {k:d['cash'][3].get(k) for k in ['BIZCASHINFL','BIZCASHOUTF','CASHNETR','INVNETCASHFLOW','FINNETCFLOW','FIXEDASSETNETC']})
print()
tries = [
 ("RPTA_WEB_RZRQ_GGMX", f'(SCODE="{CODE}")', "DATE"),
 ("RPT_MARGIN_DAILY", f'(SCODE="{CODE}")', "TRADE_DATE"),
 ("RPT_F10_EH_FREEHOLDERS", f'(SECUCODE="{CODE}.SH")', "END_DATE"),
 ("RPT_F10_EH_HOLDERS", f'(SECUCODE="{CODE}.SH")', "END_DATE"),
 ("RPT_HOLDERNUMLATEST", f'(SECURITY_CODE="{CODE}")', "END_DATE"),
 ("RPT_HOLDERNUM_DETAIL", f'(SECURITY_CODE="{CODE}")', "END_DATE"),
 ("RPT_LIFT_STAGE", f'(SECURITY_CODE="{CODE}")', "FREE_DATE"),
 ("RPT_SHAREBONUS_DET", f'(SECURITY_CODE="{CODE}")', "REPORT_DATE"),
 ("RPT_F10_DIVIDEND", f'(SECUCODE="{CODE}.SH")', "REPORT_DATE"),
]
for rn,f,sc in tries:
    r=em(rn,f,5,sc)
    print("\n##",rn,"->",len(r))
    if r: print(json.dumps(r[0],ensure_ascii=False)[:600])
