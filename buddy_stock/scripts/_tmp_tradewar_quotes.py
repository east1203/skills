# -*- coding: utf-8 -*-
"""贸易战/出口管制受益标的 - 批量实时行情"""
import requests, json, io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

STOCKS = {
    # 战略金属/稀土
    "sh600111":"北方稀土","sz000831":"中国稀土","sh600392":"盛和资源",
    "sz300748":"金力永磁","sz300224":"正海磁材",
    "sh600549":"厦门钨业","sz000657":"中钨高新","sz002378":"章源钨业",
    "sz002155":"湖南黄金","sh600301":"华锡有色",
    "sz002428":"云南锗业","sh600497":"驰宏锌锗","sh600516":"方大炭素",
    # 半导体国产替代
    "sz002371":"北方华创","sh688012":"中微公司","sh688072":"拓荆科技",
    "sh688361":"中科飞测","sh688019":"安集科技","sz300054":"鼎龙股份",
    "sz300666":"江丰电子","sh688041":"海光信息","sh688256":"寒武纪",
    "sh688981":"中芯国际",
    # 军工
    "sh600760":"中航沈飞","sh600893":"航发动力","sz000768":"中航西飞",
    # 农业
    "sh600598":"北大荒","sh601952":"苏垦农发","sz002041":"登海种业",
    # 航运
    "sh601919":"中远海控","sh601872":"招商轮船",
    # 能源
    "sh600938":"中国海油","sh601808":"中海油服",
    # 信创
    "sh600536":"中国软件","sh688111":"金山办公","sh688692":"达梦数据",
    # 黄金
    "sh600547":"山东黄金","sh601899":"紫金矿业",
    # ETF
    "sh516780":"稀土ETF","sz159713":"稀土ETF基金","sh512400":"有色金属ETF",
    "sz159516":"半导体设备ETF","sh561980":"半导体设备ETF基金",
    "sh512660":"军工ETF","sh512710":"军工龙头ETF","sz159825":"农业ETF",
    "sh518880":"黄金ETF","sh588170":"科创半导体ETF","sz159995":"芯片ETF",
    "sh512800":"银行ETF",
    # 指数
    "sh000001":"上证指数","sz399006":"创业板指","sh000688":"科创50",
    "sh000300":"沪深300","sh000905":"中证500",
}

fields = "name,code,price,prevclose,open,vol,outer,inner,buy1,buy1vol,sell1,sell1vol,high,low,unknown1,unknown2,unknown3,time,change,pct,high2,low2,price2,volume2,amount,volratio,unknown4,unknown5,unknown6,unknown6b,unknown7,unknown8"

rows=[]
for code,name in STOCKS.items():
    try:
        r = requests.get(f"https://qt.gtimg.cn/q={code}", timeout=10,
                         headers={"User-Agent":"Mozilla/5.0"})
        r.encoding="gbk"
        txt = r.text
        if "=" not in txt:
            rows.append({"code":code,"name":name,"err":"no data"}); continue
        payload = txt.split("=",1)[1].strip().strip('";')
        f = payload.split("~")
        def g(i):
            try: return float(f[i])
            except: return None
        rows.append({
            "code":code,"name":f[1] if len(f)>1 else name,
            "price":g(3),"prev":g(4),"open":g(5),"high":g(33),"low":g(34),
            "pct":g(32),"change":g(31),"turnover":g(38),"pe":g(39),
            "amp":g(43),"float_cap":g(44),"total_cap":g(45),"pb":g(46),
            "vol_ratio":g(49),"amount_wan":g(37),
        })
    except Exception as e:
        rows.append({"code":code,"name":name,"err":str(e)})

out = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\_tmp_tradewar_quotes.json"
json.dump(rows, open(out,"w",encoding="utf-8"), ensure_ascii=False, indent=1)

print(f"{'代码':<10}{'名称':<12}{'现价':>8}{'涨跌%':>8}{'PE':>8}{'PB':>7}{'总市值亿':>10}{'换手%':>7}{'量比':>6}")
for x in rows:
    if "err" in x:
        print(f"{x['code']:<10}{x['name']:<12}  ERR {x['err']}"); continue
    def fm(v, n=2):
        return f"{v:.{n}f}" if isinstance(v,(int,float)) else "-"
    print(f"{x['code']:<10}{x['name']:<12}{fm(x['price']):>8}{fm(x['pct']):>8}{fm(x['pe'],1):>8}{fm(x['pb']):>7}{fm(x['total_cap'],0):>10}{fm(x['turnover']):>7}{fm(x['vol_ratio']):>6}")
print("\nsaved ->", out)
