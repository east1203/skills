# -*- coding: utf-8 -*-
"""数据安全/软件/IT —— 概念指数、ETF、个股技术位与研报（临时研究脚本2）"""
import requests, json, time, re

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Referer": "https://q.10jqka.com.cn/"})

OUT = r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告/分析报告/专题研究/_probe_secsoft_20261202.json"
data = json.load(open(OUT, encoding="utf-8"))

def ths_kline(code):
    try:
        r = S.get(f"https://d.10jqka.com.cn/v6/line/bk_{code}/01/last.js", timeout=15)
        if r.status_code != 200:
            return None
        t = r.text
        j = json.loads(t[t.find("{"):t.rfind("}") + 1])
        rows = []
        for row in (j.get("data") or "").split(";"):
            a = row.split(",")
            if len(a) >= 6 and len(a[0]) == 8 and a[0].isdigit():
                rows.append({"d": a[0], "c": float(a[4]), "v": float(a[5]) if len(a) > 5 and a[5] else 0})
        return rows
    except Exception as e:
        print("kline err", code, e)
        return None

def stats(rows, keep=60):
    if not rows or len(rows) < 62:
        return None
    c = [r["c"] for r in rows]; v = [r.get("v") or 0 for r in rows]
    ret = lambda n: round((c[-1] / c[-1 - n] - 1) * 100, 2)
    hi20, lo20 = max(c[-20:]), min(c[-20:])
    hi60, lo60 = max(c[-60:]), min(c[-60:])
    hi120 = max(c[-120:]) if len(c) >= 120 else max(c)
    ma = lambda n: round(sum(c[-n:]) / n, 2)
    v5 = sum(v[-5:]) / 5 if any(v[-5:]) else 0
    v20 = sum(v[-20:]) / 20 if any(v[-20:]) else 0
    return {"close": c[-1], "r5": ret(5), "r10": ret(10), "r20": ret(20), "r60": ret(60),
            "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60),
            "hi20": hi20, "lo20": lo20, "hi60": hi60, "lo60": lo60, "hi120": hi120,
            "pos20": round((c[-1] - lo20) / (hi20 - lo20) * 100, 1) if hi20 > lo20 else None,
            "off_hi60": round((c[-1] / hi60 - 1) * 100, 1),
            "off_hi120": round((c[-1] / hi120 - 1) * 100, 1),
            "vol5_20": round(v5 / v20, 2) if v20 else None,
            "series": [{"d": r["d"], "c": r["c"]} for r in rows[-keep:]]}

# ---------- A. 概念板块 ----------
CONCEPTS = {"885459": "网络安全", "885942": "数据安全", "885980": "华为鲲鹏",
            "885982": "华为欧拉", "885843": "华为海思", "886086": "AI应用?"}
print("== A. 概念指数 ==")
for code, name in CONCEPTS.items():
    rows = ths_kline(code)
    st = stats(rows)
    if st:
        data["concepts"][name] = {"code": code, **st}
        print(f"{name}({code}): close={st['close']} r5={st['r5']}% r10={st['r10']}% r20={st['r20']}% r60={st['r60']}% pos20={st['pos20']} offhi60={st['off_hi60']}% vol5/20={st['vol5_20']}")
    else:
        print(f"{name}({code}): 无数据")
    time.sleep(0.1)

# ---------- B. ETF 技术位 ----------
ETF = {"sz159852": "软件ETF嘉实", "sh515230": "软件ETF国泰", "sh516510": "云计算ETF易方达",
       "sh515400": "大数据ETF富国", "sh516000": "大数据ETF华夏", "sz159998": "计算机ETF天弘",
       "sz159613": "信息安全ETF嘉实", "sh560850": "信创ETF汇添富", "sh562030": "信创ETF华宝",
       "sh510880": "红利ETF", "sh510300": "沪深300ETF"}
print("\n== B. ETF 技术位 ==")
SINA = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={}&scale=240&ma=no&datalen=150"
for code, name in ETF.items():
    try:
        r = S.get(SINA.format(code), timeout=15)
        rows = json.loads(r.text)
        rr = [{"d": x["day"].replace("-", ""), "c": float(x["close"]), "v": float(x.get("volume") or 0)} for x in rows]
        st = stats(rr)
        if st:
            data["etfs"].setdefault(code, {})["tech"] = st
            print(f"{name}({code}): r5={st['r5']}% r20={st['r20']}% MA20={st['ma20']} MA60={st['ma60']} pos20={st['pos20']} offhi60={st['off_hi60']}% hi20={st['hi20']} lo20={st['lo20']}")
    except Exception as e:
        print(f"{name}({code}) err {e}")
    time.sleep(0.08)

# ---------- C. 个股技术位 ----------
PICKS = {
    "sz002439": "启明星辰", "sz300454": "深信服", "sh688561": "奇安信", "sz300369": "绿盟科技",
    "sz002212": "天融信", "sz002268": "电科网安", "sh688489": "三未信安", "sz300579": "数字认证",
    "sz000034": "神州数码", "sz002368": "太极股份", "sh600536": "中国软件", "sz000158": "常山北明",
    "sz002261": "拓维信息", "sz300339": "润和软件", "sz301236": "软通动力", "sh688692": "达梦数据",
    "sh688111": "金山办公", "sz000066": "中国长城", "sz300378": "鼎捷数智", "sh600588": "用友网络",
    "sz002410": "广联达", "sh600570": "恒生电子", "sz002230": "科大讯飞", "sh603019": "中科曙光",
    "sz000938": "紫光股份", "sz000977": "浪潮信息", "sh600410": "华胜天成",
}
print("\n== C. 个股技术位 ==")
for code, name in PICKS.items():
    try:
        r = S.get(SINA.format(code), timeout=15)
        rows = json.loads(r.text)
        rr = [{"d": x["day"].replace("-", ""), "c": float(x["close"]), "v": float(x.get("volume") or 0)} for x in rows]
        st = stats(rr)
        if st:
            data["stocks"].setdefault(code, {})["tech"] = st
            print(f"{name}({code}): r5={st['r5']}% r20={st['r20']}% MA20={st['ma20']} MA60={st['ma60']} hi20={st['hi20']} lo20={st['lo20']} pos20={st['pos20']} offhi60={st['off_hi60']}% offhi120={st['off_hi120']}%")
    except Exception as e:
        print(f"{name}({code}) err {e}")
    time.sleep(0.06)

# ---------- D. 东财研报（评级/目标价/盈利预测） ----------
print("\n== D. 研报 ==")
RPT = "https://reportapi.eastmoney.com/report/list"
for code, name in [("002439", "启明星辰"), ("300454", "深信服"), ("000034", "神州数码"),
                   ("688561", "奇安信"), ("300369", "绿盟科技"), ("000938", "紫光股份"),
                   ("300378", "鼎捷数智"), ("688692", "达梦数据"), ("600536", "中国软件"),
                   ("002261", "拓维信息")]:
    try:
        params = {"industryCode": "*", "pageSize": "4", "industry": "*", "rating": "*",
                  "ratingChange": "*", "beginTime": "2026-06-01", "endTime": "2026-12-02",
                  "pageNo": "1", "fields": "", "qType": "0", "orgCode": "", "code": code,
                  "rcode": "", "p": "1", "pageNum": "1", "pageNumber": "1"}
        r = S.get(RPT, params=params, timeout=15)
        j = r.json()
        rows = (j.get("data") or [])[:3]
        lst = []
        for x in rows:
            lst.append({"org": x.get("orgSName"), "date": (x.get("publishDate") or "")[:10],
                        "rating": x.get("emRatingName"), "title": (x.get("title") or "")[:40],
                        "eps26": x.get("predictThisYearEps"), "eps27": x.get("predictNextYearEps"),
                        "tp": x.get("indvAimPriceT")})
            print(f"{name}: {lst[-1]}")
        if lst:
            data["stocks"].setdefault(("sh" if code.startswith("6") else "sz") + code, {})["reports"] = lst
    except Exception as e:
        print(f"{name} 研报err {e}")
    time.sleep(0.15)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print("\nSAVED:", OUT)
