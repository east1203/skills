# -*- coding: utf-8 -*-
"""贸易战/出口管制候选池 - 日K+六法技术指标"""
import requests, json, time, io, sys, math
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

UNIVERSE = {
 "sh600111":("北方稀土","稀土"), "sz000831":("中国稀土","稀土"), "sh600392":("盛和资源","稀土"),
 "sz300748":("金力永磁","磁材"), "sh600549":("厦门钨业","钨"), "sz000657":("中钨高新","钨"),
 "sz002155":("湖南黄金","锑/金"), "sz002428":("云南锗业","锗"), "sh600301":("华锡有色","锡锑"),
 "sz002371":("北方华创","半导体设备"), "sh688012":("中微公司","半导体设备"),
 "sh688072":("拓荆科技","半导体设备"), "sh688361":("中科飞测","半导体设备"),
 "sh688019":("安集科技","半导体材料"), "sz300666":("江丰电子","半导体材料"),
 "sh600760":("中航沈飞","军工"), "sh600893":("航发动力","军工"),
 "sh600598":("北大荒","农业"), "sh601952":("苏垦农发","农业"),
 "sh601919":("中远海控","航运"), "sh600547":("山东黄金","黄金"),
 "sh516780":("稀土ETF华泰柏瑞","ETF"), "sh516150":("稀土ETF嘉实","ETF"),
 "sh512400":("有色金属ETF","ETF"), "sz159516":("半导体设备ETF国泰","ETF"),
 "sh512660":("军工ETF国泰","ETF"), "sh518880":("黄金ETF华安","ETF"),
 "sz159825":("农业ETF富国","ETF"), "sz159995":("芯片ETF华夏","ETF"),
 "sh588170":("科创半导体ETF华夏","ETF"),
 "sh000001":("上证指数","指数"), "sh000300":("沪深300","指数"), "sz399006":("创业板指","指数"),
}

UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Referer":"https://gu.qq.com/"}

def fetch_tx(code, count=300):
    url=f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={code},day,,,{count},qfq"
    r=requests.get(url,headers=UA,timeout=15); d=r.json()
    node=d.get("data",{}).get(code,{})
    for k in ("qfqday","day"):
        if k in node and node[k]: return [[x[0],float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[5])] for x in node[k]], k
    return None,None

def fetch_sina(code, count=300):
    url=f"https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={code}&scale=240&ma=no&datalen={count}"
    r=requests.get(url,headers=UA,timeout=15); arr=r.json()
    return [[x["day"],float(x["open"]),float(x["close"]),float(x["high"]),float(x["low"]),float(x["volume"])] for x in arr],"sina"

def ma(a,p):
    out=[None]*len(a)
    s=0
    for i,x in enumerate(a):
        s+=x
        if i>=p: s-=a[i-p]
        if i>=p-1: out[i]=s/p
    return out

def ema(a,p):
    out=[]; k=2/(p+1); e=None
    for x in a:
        e=x if e is None else x*k+e*(1-k); out.append(e)
    return out

def rsi(closes,p=14):
    n=len(closes); out=[None]*n
    if n<=p: return out
    gains=[];losses=[]
    for i in range(1,n):
        d=closes[i]-closes[i-1]; gains.append(max(d,0)); losses.append(max(-d,0))
    ag=sum(gains[:p])/p; al=sum(losses[:p])/p
    out[p]=100 if al==0 else 100-100/(1+ag/al)
    for i in range(p+1,n):
        ag=(ag*(p-1)+gains[i-1])/p; al=(al*(p-1)+losses[i-1])/p
        out[i]=100 if al==0 else 100-100/(1+ag/al)
    return out

def kdj(highs,lows,closes,p=9):
    n=len(closes); K=[None]*n;D=[None]*n;J=[None]*n; k=50;d=50
    for i in range(n):
        if i<p-1: continue
        hh=max(highs[i-p+1:i+1]); ll=min(lows[i-p+1:i+1])
        rsv=50 if hh==ll else (closes[i]-ll)/(hh-ll)*100
        k=2/3*k+1/3*rsv; d=2/3*d+1/3*k; K[i]=k;D[i]=d;J[i]=3*k-2*d
    return K,D,J

res={}
for code,(name,sector) in UNIVERSE.items():
    data=None; src=None
    for attempt in range(2):
        try:
            data,src=fetch_tx(code);
            if data and len(data)>120: break
        except Exception as e:
            pass
        time.sleep(0.6)
    if not data or len(data)<80:
        try:
            data,src=fetch_sina(code)
        except Exception as e:
            res[code]={"name":name,"sector":sector,"err":str(e)}; continue
    time.sleep(0.45)
    dates=[x[0] for x in data]; O=[x[1] for x in data]; C=[x[2] for x in data]
    H=[x[3] for x in data]; L=[x[4] for x in data]; V=[x[5] for x in data]
    n=len(C)
    if n<80:
        res[code]={"name":name,"sector":sector,"err":f"only {n} bars"}; continue
    ma5,ma10,ma20,ma60,ma120=ma(C,5),ma(C,10),ma(C,20),ma(C,60),ma(C,120)
    vm20=ma(V,20)
    e12,e26=ema(C,12),ema(C,26)
    dif=[e12[i]-e26[i] for i in range(n)]; dea=ema(dif,9)
    hist=[(dif[i]-dea[i])*2 for i in range(n)]
    r14=rsi(C); K,D,J=kdj(H,L,C)
    t=n-1
    mid=ma20[t]; up=mid+2*math.sqrt(sum((C[i]-mid)**2 for i in range(t-19,t+1))/20) if mid else None
    low_b=mid-2*math.sqrt(sum((C[i]-mid)**2 for i in range(t-19,t+1))/20) if mid else None
    # signals
    new_high_vol = C[t] > max(H[t-20:t]) and vm20[t] and V[t] > 1.3*vm20[t]
    macd_cross = dif[t-1]<=dea[t-1] and dif[t]>dea[t] and dif[t]>0 and C[t]>ma60[t] and dif[t-4]<dea[t-4]
    th = 0.195 if code[2:5] in ("300","301","688") else 0.095
    lu_days=[k for k in range(1,min(61,n-1)) if C[t-k]/C[t-k-1]-1>=th]
    recent_lu=[k for k in lu_days if k<=8]
    sig_lu_pull = any(3<=k<=8 for k in recent_lu) and not any(k<=2 for k in lu_days) and ma5[t] and abs(C[t]/ma5[t]-1)<=0.03 and C[t]>O[t] and C[t]>C[t-1]
    touch10 = min(L[t-4:t+1]) <= (ma10[t]*1.02 if ma10[t] else 0)
    hi10=max(H[t-9:t+1]); dd10=C[t]/hi10-1
    shrink = sum(V[t-4:t+1])/5 < 0.85*vm20[t] if vm20[t] else False
    trend_up = ma5[t] and ma10[t] and ma20[t] and ma5[t]>ma10[t]>ma20[t] and ma20[t]>=ma20[t-5] and C[t]>ma60[t]
    sig_shallow = bool(trend_up and touch10 and -0.12<=dd10<=-0.02 and shrink and C[t]>O[t] and C[t]>=ma5[t])
    # second wave
    hi_idx=max(range(max(n-90,0),n),key=lambda i:H[i]); peak=H[hi_idx]
    lo_idx=min(range(max(hi_idx-90,0),hi_idx+1),key=lambda i:L[i])
    rise=(peak-L[lo_idx])/L[lo_idx]*100; pb_days=n-1-hi_idx; dd=(C[t]-peak)/peak*100
    upv=sum(V[lo_idx:hi_idx+1])/max(hi_idx-lo_idx+1,1)
    pbv=sum(V[hi_idx+1:])/max(n-1-hi_idx,1) if hi_idx+1<n else None
    vratio=(pbv/upv) if pbv and upv else None
    above20=ma20[t] and C[t]>ma20[t]
    cross5_20=any(ma5[i-1] and ma20[i-1] and ma5[i] and ma20[i] and ma5[i-1]<=ma20[i-1] and ma5[i]>ma20[i] for i in range(max(n-3,1),n))
    ma20_up=ma20[t] and ma20[t-5] and ma20[t]>=ma20[t-5]
    repair=bool(above20 and (cross5_20 or ma20_up))
    trend_ok=bool(ma60[t] and C[t]>ma60[t] and ma60[t-5] and ma60[t]>=ma60[t-5])
    second_wave = bool(rise>=30 and pb_days>=20 and -35<=dd<=-15 and vratio and vratio<0.85 and trend_ok and repair)
    bias20=(C[t]-ma20[t])/ma20[t]*100 if ma20[t] else 0
    ret10=(C[t]/C[t-11]-1)*100 if n>=11 else 0
    dd60=(C[t]-max(H[-60:]))/max(H[-60:])*100
    lower_shadow=(min(O[t],C[t])-L[t])/(H[t]-L[t]) if H[t]>L[t] else 0
    yang_bao=(C[t]>O[t] and C[t]>O[t-1] and O[t]<=C[t-1] and V[t]>V[t-1]*1.3)
    golden_pit = bool(dd60<=-25 and ret10<=-10 and bias20<=-15 and (lower_shadow>0.5 or yang_bao))
    # sell
    stall = (C[t]/C[t-1]-1)*100 < 0.5 and vm20[t] and V[t]>1.8*vm20[t]
    res[code]={
      "name":name,"sector":sector,"bars":n,"last_date":dates[t],"close":C[t],
      "ma5":ma5[t],"ma10":ma10[t],"ma20":ma20[t],"ma60":ma60[t],"ma120":ma120[t],
      "d_ma20":round((C[t]/ma20[t]-1)*100,2) if ma20[t] else None,
      "d_ma60":round((C[t]/ma60[t]-1)*100,2) if ma60[t] else None,
      "align": bool(ma5[t] and ma10[t] and ma20[t] and ma5[t]>ma10[t]>ma20[t]),
      "hi20":round(max(H[-20:]),2),"hi60":round(max(H[-60:]),2),"hi120":round(max(H[-120:]),2),
      "dd120":round((C[t]/max(H[-120:])-1)*100,2),
      "ret5":round((C[t]/C[t-6]-1)*100,2) if n>6 else None,
      "ret20":round((C[t]/C[t-21]-1)*100,2) if n>21 else None,
      "ret60":round((C[t]/C[t-61]-1)*100,2) if n>61 else None,
      "vr_today":round(V[t]/vm20[t],2) if vm20[t] else None,
      "vr5_20":round((sum(V[t-4:t+1])/5)/vm20[t],2) if vm20[t] else None,
      "dif":round(dif[t],3),"dea":round(dea[t],3),"hist":round(hist[t],3),
      "dif_up": bool(dif[t]>dif[t-1]), "dif_pos": dif[t]>0,
      "macd_cross4": any(dif[i-1]<=dea[i-1] and dif[i]>dea[i] for i in range(t-3,t+1)),
      "rsi":round(r14[t],1) if r14[t] else None,
      "k":round(K[t],1) if K[t] else None,"d":round(D[t],1) if D[t] else None,"j":round(J[t],1) if J[t] else None,
      "boll_mid":round(mid,2) if mid else None,"boll_up":round(up,2) if up else None,
      "boll_low":round(low_b,2) if low_b else None,
      "boll_bw":round((up-low_b)/mid*100,1) if mid and up and low_b else None,
      "boll_pos":round((C[t]-low_b)/(up-low_b)*100,1) if up and low_b and up>low_b else None,
      "lu60":len(lu_days),
      "sig_new_high":new_high_vol,"sig_macd":macd_cross,"sig_lu_pull":sig_lu_pull,
      "sig_shallow":sig_shallow,"sig_second":second_wave,"sig_golden":golden_pit,
      "sell_stall":stall,"sell_ma20":bool(ma20[t] and C[t]<ma20[t]),"sell_ma60":bool(ma60[t] and C[t]<ma60[t]),
      "src":src,
    }

out=r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_tradewar_tech.json"
json.dump(res,open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)

print(f"{'名称':<12}{'收盘':>9}{'距MA20':>8}{'距MA60':>8}{'20日':>7}{'60日':>7}{'RSI':>5}{'J':>6}{'量比':>6}{'涨停60':>6}{'120回撤':>7}  信号")
for code,r in res.items():
    if "err" in r: print(f"{r['name']:<12} ERR {r['err']}"); continue
    def f(v,p=1): return f"{v:.{p}f}" if isinstance(v,(int,float)) else "-"
    sig=[]
    if r["sig_new_high"]: sig.append("20日新高放量")
    if r["sig_macd"]: sig.append("MACD零上金叉")
    if r["sig_lu_pull"]: sig.append("涨停回踩MA5")
    if r["sig_shallow"]: sig.append("浅回调")
    if r["sig_second"]: sig.append("二波")
    if r["sig_golden"]: sig.append("黄金坑")
    if r["sell_stall"]: sig.append("放量滞涨")
    print(f"{r['name']:<12}{f(r['close'],2):>9}{f(r['d_ma20']):>8}{f(r['d_ma60']):>8}{f(r['ret20']):>7}{f(r['ret60']):>7}{f(r['rsi']):>5}{f(r['j']):>6}{f(r['vr_today'],2):>6}{r['lu60']:>6}{f(r['dd120']):>7}  {'/'.join(sig) or '-'}")
print("\nsaved ->",out)
