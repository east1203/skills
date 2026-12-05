# -*- coding: utf-8 -*-
import json, requests
d=json.load(open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\tmp_nanya.json",encoding="utf-8"))
rows=d["kline"]["last60"]
# rebuild full series from recent20+last60 won't be enough for 120d MACD; use last60 only (enough for MACD 26)
c=[r["c"] for r in rows]; h=[r["h"] for r in rows]; l=[r["l"] for r in rows]; v=[r["v"] for r in rows]; dt=[r["d"] for r in rows]
def ema(x,n):
    k=2/(n+1); e=x[0]; out=[e]
    for i in range(1,len(x)):
        e=x[i]*k+e*(1-k); out.append(e)
    return out
# MACD
e12=ema(c,12); e26=ema(c,26)
dif=[a-b for a,b in zip(e12,e26)]
dea=ema(dif,9)
macd=[2*(a-b) for a,b in zip(dif,dea)]
print("MACD last5:", [(dt[-5+i],round(dif[-5+i],2),round(dea[-5+i],2),round(macd[-5+i],2)) for i in range(5)])
print("MACD prev peak:", max(macd), "date", dt[macd.index(max(macd))])
# RSI14
def rsi(x,n=14):
    gains=[]; losses=[]
    for i in range(1,len(x)):
        ch=x[i]-x[i-1]; gains.append(max(ch,0)); losses.append(max(-ch,0))
    ag=sum(gains[:n])/n; al=sum(losses[:n])/n
    out=[None]*(n+1)
    out[n]=100-100/(1+ag/al) if al else 100
    for i in range(n,len(gains)):
        ag=(ag*(n-1)+gains[i])/n; al=(al*(n-1)+losses[i])/n
        out.append(100-100/(1+ag/al) if al else 100)
    return out
rs=rsi(c)
print("RSI14 last5:", [(dt[-5+i],round(rs[-5+i],1)) for i in range(5)])
# KDJ 9
def kdj(hh,ll,cc,n=9):
    K=50;D=50;ks=[];ds=[];js=[]
    for i in range(len(cc)):
        lo=min(ll[max(0,i-n+1):i+1]); hi=max(hh[max(0,i-n+1):i+1])
        rsv=(cc[i]-lo)/(hi-lo)*100 if hi!=lo else 50
        K=2/3*K+1/3*rsv; D=2/3*D+1/3*K; J=3*K-2*D
        ks.append(K);ds.append(D);js.append(J)
    return ks,ds,js
ks,ds,js=kdj(h,l,c)
print("KDJ last5:", [(dt[-5+i],round(ks[-5+i],1),round(ds[-5+i],1),round(js[-5+i],1)) for i in range(5)])
# BOLL 20
import statistics
mb=sum(c[-20:])/20; sd=statistics.pstdev(c[-20:])
print("BOLL mid/up/dn:", round(mb,2), round(mb+2*sd,2), round(mb-2*sd,2), "price", c[-1])
# volume
v5=sum(v[-5:])/5; v20=sum(v[-20:])/20
print("vol last/5avg/20avg:", v[-1], round(v5), round(v20), "ratio", round(v[-1]/v20,2))
# 60d swings
print("60d high", max(h), "date", dt[h.index(max(h))],"low", min(l),"date", dt[l.index(min(l))])
print("last10:", [(dt[-10+i],c[-10+i],v[-10+i]) for i in range(10)])

# holders retry
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
def em(report, filt, ps=15, sc="", st="-1"):
    p={"reportName":report,"columns":"ALL","filter":filt,"pageNumber":"1","pageSize":str(ps),
       "sortColumns":sc,"sortTypes":st,"source":"WEB","client":"WEB"}
    r=requests.get("https://datacenter-web.eastmoney.com/api/data/v1/get",params=p,headers={"User-Agent":UA},timeout=12).json()
    return (r.get("result") or {}).get("data") or []
print("\n=== TOP10 ===")
for r in em("RPT_F10_EH_HOLDERS",'(SECUCODE="688519.SH")',12,"END_DATE"):
    print(r.get("END_DATE","")[:10], r.get("HOLDER_RANK"), r.get("HOLDER_NAME"), r.get("HOLD_NUM_RATIO"), r.get("HOLD_NUM_CHANGE"), r.get("HOLDER_TYPE"))
print("\n=== FREE TOP10 ===")
for r in em("RPT_F10_EH_FREEHOLDERS",'(SECUCODE="688519.SH")',12,"END_DATE"):
    print(r.get("END_DATE","")[:10], r.get("HOLDER_RANK"), r.get("HOLDER_NAME"), r.get("FREE_HOLDNUM_RATIO"), r.get("HOLD_NUM_CHANGE"))
hn=em("RPT_F10_EH_HOLDERNUM",'(SECUCODE="688519.SH")',10,"END_DATE")
print("\n=== HOLDERNUM RAW ===")
print(json.dumps(hn[:6],ensure_ascii=False))
