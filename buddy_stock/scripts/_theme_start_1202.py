#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""题材启动初期扫描 2026-12-02：概念板块日线统计 + 近6日涨停池题材归因 + 候选个股/ETF技术面。
输出：_theme_start_1202.json
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session()
S.trust_env = False
S.proxies = {}
H_THS = {"User-Agent": UA, "Referer": "https://q.10jqka.com.cn/"}
H_SINA = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"}
OUT = Path(__file__).with_name("_theme_start_1202.json")

THS_GN = "https://q.10jqka.com.cn/gn/index/field/199112/order/desc/page/{}/"
THS_KLINE = "https://d.10jqka.com.cn/v6/line/bk_{}/01/last.js"
SINA_K = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
ZT = "https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool"


def num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return None


def get(url, params=None, headers=None, tries=3, timeout=18):
    last = None
    for i in range(tries):
        try:
            r = S.get(url, params=params, headers=headers or H_THS, timeout=timeout)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r
        except Exception as e:
            last = e
            time.sleep(0.5 * (i + 1))
    raise last


# ---------- 1) 同花顺概念板块：全部概念 5/10/20/60 日统计 ----------
def fetch_concepts():
    rows = {}
    for page in range(1, 7):
        try:
            r = get(THS_GN.format(page), headers=H_THS)
            r.encoding = "gbk"
            m = re.search(r'id="gnSection" value=\'(.*?)\'>', r.text, re.S)
            if not m:
                break
            sec = json.loads(m.group(1))
        except Exception as e:
            print("[gn]", page, e, flush=True)
            break
        new = 0
        for v in (sec or {}).values():
            code, name = v.get("platecode"), v.get("platename")
            if not code or not name or code in rows:
                continue
            rows[code] = {"code": code, "name": name, "pct": num(v.get("199112")) or 0.0}
            new += 1
        print(f"[gn] page{page} new={new} total={len(rows)}", flush=True)
        if new == 0:
            break
    print(f"[gn] concepts={len(rows)}", flush=True)

    def stats(row):
        try:
            r = get(THS_KLINE.format(row["code"]), headers=H_THS)
            txt = r.text
            j = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
        except Exception:
            return None
        closes, vols = [], []
        for seg in (j.get("data") or "").split(";"):
            a = seg.split(",")
            if len(a) >= 6 and len(a[0]) == 8 and a[0].isdigit():
                try:
                    closes.append(float(a[4]))
                    vols.append(float(a[5]))
                except Exception:
                    pass
        if len(closes) < 21:
            return None
        # 最后一日可能是盘中/收盘前快照，用 pct 补齐
        r5 = (closes[-1] / closes[-6] - 1) * 100
        r10 = (closes[-1] / closes[-11] - 1) * 100 if len(closes) >= 11 else None
        r20 = (closes[-1] / closes[-21] - 1) * 100
        r60 = (closes[-1] / closes[-61] - 1) * 100 if len(closes) >= 61 else None
        hi60 = max(closes[-60:]) if len(closes) >= 61 else max(closes)
        lo60 = min(closes[-60:]) if len(closes) >= 61 else min(closes)
        vr = None
        if len(vols) >= 20:
            v5 = sum(vols[-5:]) / 5
            v20 = sum(vols[-20:]) / 20
            vr = round(v5 / v20, 2) if v20 else None
        return {**row,
                "r5": round(r5, 2), "r10": round(r10, 2) if r10 is not None else None,
                "r20": round(r20, 2), "r60": round(r60, 2) if r60 is not None else None,
                "hi60": round(hi60, 2), "lo60": round(lo60, 2),
                "dist_hi60": round((closes[-1] / hi60 - 1) * 100, 2),
                "pos60": round((closes[-1] - lo60) / (hi60 - lo60) * 100, 1) if hi60 > lo60 else None,
                "vr": vr, "close": closes[-1]}

    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for x in ex.map(stats, rows.values()):
            if x:
                out.append(x)
    out.sort(key=lambda x: x["r5"], reverse=True)
    print(f"[gn] stats={len(out)}", flush=True)
    return out


# ---------- 2) 涨停池近6日题材归因 ----------
def fetch_pools(days):
    allrows = []
    for d in days:
        page = 1
        total = 0
        while page <= 6:
            try:
                r = get(ZT, params={
                    "page": page, "limit": 100,
                    "field": "199112,10,9001,330323,330324,330325,9002,330329,133971,133970,1968584,3475914,9003,9004",
                    "filter": "HS,GEM2STAR", "order_field": "330324", "order_type": "0", "date": d,
                }, headers={"User-Agent": UA, "Referer": "https://data.10jqka.com.cn/"})
                r.encoding = "utf-8"
                j = r.json()
                info = ((j.get("data") or {}).get("info") or [])
            except Exception as e:
                print("[zt]", d, page, e, flush=True)
                break
            for x in info:
                allrows.append({
                    "date": d, "code": x.get("code"), "name": x.get("name"),
                    "reason": x.get("reason_type") or "", "days": x.get("high_days") or "",
                    "turn": x.get("turnover_rate"), "pct": x.get("change_rate"),
                    "mv": round((x.get("currency_value") or 0) / 1e8, 1),
                })
            total += len(info)
            if len(info) < 100:
                break
            page += 1
        print(f"[zt] {d} total={total}", flush=True)
    return allrows


# ---------- 3) 个股/ETF 行情 + 技术面 ----------
STOCKS = {
    # 军工电子/军工信息化
    "688636": ("智明达", "军工电子"), "000733": ("振华科技", "军工电子"), "002049": ("紫光国微", "军工电子"),
    "688375": ("国博电子", "军工电子"), "002025": ("航天电器", "军工电子"), "002179": ("中航光电", "军工电子"),
    "688270": ("臻镭科技", "军工电子"), "001270": ("铖昌科技", "军工电子"), "300474": ("景嘉微", "军工信息化"),
    "300696": ("爱乐达", "军工航空"),
    # 航发/大飞机
    "600893": ("航发动力", "航空发动机"), "000738": ("航发控制", "航空发动机"), "300855": ("图南股份", "航空发动机"),
    "605123": ("派克新材", "航空发动机"), "603308": ("应流股份", "航空发动机"), "000768": ("中航西飞", "大飞机"),
    "600760": ("中航沈飞", "大飞机"), "600765": ("中航重机", "大飞机"), "600316": ("洪都航空", "大飞机"),
    # 可控核聚变/电源
    "688122": ("西部超导", "可控核聚变"), "600363": ("联创光电", "可控核聚变"), "000969": ("安泰科技", "可控核聚变"),
    "688776": ("国光电气", "可控核聚变"), "603011": ("合锻智能", "可控核聚变"), "002366": ("融发核电", "可控核聚变"),
    "600105": ("永鼎股份", "可控核聚变"), "600577": ("精达股份", "可控核聚变"), "300820": ("英杰电气", "电源设备"),
    # 固态电池/电池新技术
    "300750": ("宁德时代", "固态电池"), "300073": ("当升科技", "固态电池"), "688005": ("容百科技", "固态电池"),
    "603663": ("三祥新材", "固态电池"), "002167": ("东方锆业", "固态电池"), "002709": ("天赐材料", "固态电池"),
    "603200": ("上海洗霸", "固态电池"), "002882": ("金龙羽", "固态电池"),
    # 小金属/稀土/贵金属
    "600111": ("北方稀土", "稀土"), "000831": ("中国稀土", "稀土"), "600549": ("厦门钨业", "钨/稀土"),
    "000657": ("中钨高新", "钨"), "002428": ("云南锗业", "锗"), "600497": ("驰宏锌锗", "锗/锌"),
    "000960": ("锡业股份", "锡"), "600547": ("山东黄金", "贵金属"), "600988": ("赤峰黄金", "贵金属"),
    "002155": ("湖南黄金", "贵金属"),
    # 培育钻石/AI散热
    "301071": ("力量钻石", "培育钻石"), "600172": ("黄河旋风", "培育钻石"), "000519": ("中兵红箭", "培育钻石"),
    # 创新药（对照）
    "600276": ("恒瑞医药", "创新药"), "688235": ("百济神州", "创新药"), "688192": ("迪哲医药", "创新药"),
    "002422": ("科伦药业", "创新药"),
}
ETFS = {
    "512660": ("军工ETF", "军工"), "512710": ("军工龙头ETF", "军工"),
    "159755": ("电池ETF", "电池"), "515030": ("新能源车ETF", "新能源车"),
    "516780": ("稀土ETF", "稀土"), "512400": ("有色金属ETF", "有色"),
    "518880": ("黄金ETF", "黄金"), "159611": ("电力ETF", "电力"),
    "515790": ("光伏ETF", "光伏"), "159992": ("创新药ETF", "创新药"),
    "512480": ("半导体ETF", "半导体"), "159995": ("芯片ETF", "半导体"),
    "159819": ("人工智能ETF", "AI"),
}


def prefix(code):
    if code.startswith(("6", "9")):
        return "sh"
    if code.startswith("8") or code.startswith("4"):
        return "bj"
    return "sz"


def tencent_quotes(codes):
    out = {}
    syms_all = [prefix(c) + c for c in codes]
    for i in range(0, len(syms_all), 50):
        q = ",".join(syms_all[i:i + 50])
        try:
            r = get(f"https://qt.gtimg.cn/q={q}", headers=H_THS)
            r.encoding = "gbk"
            for line in r.text.split(";"):
                if "=" not in line:
                    continue
                a = line.split('="')[-1].strip('"').split("~")
                if len(a) < 47:
                    continue
                code = a[2]
                out[code] = {
                    "price": num(a[3]), "pct": num(a[32]), "turn": num(a[38]),
                    "pe": num(a[39]), "pb": num(a[46]),
                    "mcap": num(a[45]) or num(a[44]),
                }
        except Exception as e:
            print("[qt]", e, flush=True)
    return out


def sina_kline(code, datalen=160):
    try:
        r = get(SINA_K, params={"symbol": prefix(code) + code, "scale": 240, "ma": "no", "datalen": datalen},
                headers=H_SINA)
        arr = json.loads(r.text)
    except Exception as e:
        return None
    if not isinstance(arr, list) or len(arr) < 21:
        return None
    closes = [float(x["close"]) for x in arr]
    vols = [float(x["volume"]) for x in arr]
    highs = [float(x["high"]) for x in arr]
    lows = [float(x["low"]) for x in arr]
    n = len(closes)
    ma = lambda k: round(sum(closes[-k:]) / k, 2) if n >= k else None
    r = lambda k: round((closes[-1] / closes[-1 - k] - 1) * 100, 2) if n > k else None
    hi60 = max(highs[-60:]) if n >= 60 else max(highs)
    vr = None
    if n >= 20:
        v5 = sum(vols[-5:]) / 5
        v20 = sum(vols[-20:]) / 20
        vr = round(v5 / v20, 2) if v20 else None
    return {
        "r5": r(5), "r10": r(10), "r20": r(20), "r60": r(60),
        "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60),
        "hi60": round(hi60, 2), "dist_hi60": round((closes[-1] / hi60 - 1) * 100, 2),
        "vr": vr,
        "pct_ma20": round((closes[-1] / ma(20) - 1) * 100, 2) if ma(20) else None,
        "pct_ma60": round((closes[-1] / ma(60) - 1) * 100, 2) if ma(60) else None,
    }


def main():
    days = ["20261126", "20261127", "20261130", "20261201", "20261202"]
    concepts = fetch_concepts()
    pools = fetch_pools(days)

    q = tencent_quotes(list(STOCKS) + list(ETFS))
    print(f"[qt] quotes={len(q)}", flush=True)

    def one(item):
        code, (name, theme) = item
        k = sina_kline(code)
        base = q.get(code) or {}
        return {"code": code, "name": name, "theme": theme, **base, "tech": k}

    stocks = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for x in ex.map(one, STOCKS.items()):
            stocks.append(x)
    etfs = [{"code": c, "name": n, "theme": t, **(q.get(c) or {})} for c, (n, t) in ETFS.items()]
    print(f"[kline] stocks={len(stocks)}", flush=True)

    data = {"generated_at": time.strftime("%Y-%m-%d %H:%M"), "concepts": concepts,
            "pools": pools, "stocks": stocks, "etfs": etfs}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
