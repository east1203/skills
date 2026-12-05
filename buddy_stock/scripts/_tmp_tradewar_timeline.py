# -*- coding: utf-8 -*-
"""2026年行情时间线：YTD/高低点/区间分位/涨停次数"""
import requests, json, time, io, sys
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding='utf-8')
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Referer":"https://gu.qq.com/"}
CODES={"sh600111":"北方稀土","sz000831":"中国稀土","sh600392":"盛和资源","sz300748":"金力永磁",
"sh600549":"厦门钨业","sz000657":"中钨高新","sh600301":"华锡有色","sz002428":"云南锗业",
"sz002371":"北方华创","sh688012":"中微公司","sh688072":"拓荆科技","sh688361":"中科飞测",
"sh688019":"安集科技","sz300666":"江丰电子","sh600760":"中航沈飞","sh601919":"中远海控",
"sh516150":"稀土ETF嘉实","sz159516":"半导体设备ETF","sh512660":"军工ETF","sh512400":"有色金属ETF",
"sh000001":"上证指数"}

def fetch(code):
    # 新浪不复权日K（腾讯fqkline高频已被WAF）
    u=f"https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={code}&scale=240&ma=no&datalen=400"
    arr=requests.get(u,headers=UA,timeout=20).json()
    return [[x["day"],float(x["close"]),float(x["high"]),float(x["low"]),float(x["volume"])] for x in arr]

out=[]
for code,name in CODES.items():
    try:
        k=fetch(code); time.sleep(0.45)
    except Exception as e:
        print(name,"ERR",e); continue
    # YTD base: last close of 2025
    base=None
    for row in k:
        if row[0]<="2025-12-31": base=row[1]
        else: break
    ytd=(k[-1][1]/base-1)*100 if base else None
    y26=[r for r in k if r[0]>="2026-01-01"]
    hi=max(y26,key=lambda r:r[2]); lo=min(y26,key=lambda r:r[3])
    last=k[-1][1]
    rngpos=(last-lo[3])/(hi[2]-lo[3])*100 if hi[2]>lo[3] else None
    # 120-day high (not YTD)
    k120=k[-120:]; hi120=max(k120,key=lambda r:r[2])
    # limit-ups in 2026
    th=0.195 if code[2:5] in ("300","301","688") else 0.095
    lu=sum(1 for i in range(1,len(y26)) if y26[i][1]/y26[i-1][1]-1>=th)
    out.append({"code":code,"name":name,"last":last,"ytd":round(ytd,1) if ytd else None,
      "hi_date":hi[0],"hi":round(hi[2],2),"lo_date":lo[0],"lo":round(lo[3],2),
      "dd_from_hi":round((last/hi[2]-1)*100,1),"range_pos":round(rngpos,1) if rngpos else None,
      "hi120_date":hi120[0],"hi120":round(hi120[2],2),"lu2026":lu})

print(f"{'名称':<14}{'YTD%':>7}{'2026高点日':>13}{'高点':>8}{'回撤%':>7}{'区间分位%':>9}{'涨停数':>6}")
for x in out:
    print(f"{x['name']:<14}{x['ytd'] if x['ytd'] is not None else '-':>7}{x['hi_date']:>13}{x['hi']:>8}{x['dd_from_hi']:>7}{x['range_pos'] if x['range_pos'] is not None else '-':>9}{x['lu2026']:>6}")
json.dump(out,open(r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_tradewar_timeline.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
print("saved")
