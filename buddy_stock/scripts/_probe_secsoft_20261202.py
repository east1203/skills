# -*- coding: utf-8 -*-
"""数据安全/软件/IT 板块走势探测（临时研究脚本）"""
import requests, re, json, time, html as html_mod, os

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Referer": "https://q.10jqka.com.cn/"})

OUT = r"C:/Users/dongyongkang/OneDrive/2. 学习/ai_agent/stock_platform/报告/分析报告/专题研究/_probe_secsoft_20261202.json"
data = {"generated_at": "2026-12-02 12:40", "boards": {}, "concepts": {}, "etfs": {}, "stocks": {}}

def num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return None

# ---------- A. 同花顺行业板块日线 ----------
BOARDS = {
    "881271": "IT服务", "881272": "软件开发", "881130": "计算机设备",
    "881162": "通信服务", "881121": "半导体", "881275": "游戏", "881164": "文化传媒",
}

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
                rows.append({"d": a[0], "o": float(a[1]), "h": float(a[2]),
                             "l": float(a[3]), "c": float(a[4]),
                             "v": float(a[5]) if len(a) > 5 and a[5] else 0})
        return rows
    except Exception as e:
        print(f"[kline err] {code} {e}")
        return None

def stats(rows):
    if not rows or len(rows) < 62:
        return None
    c = [r["c"] for r in rows]
    v = [r["v"] for r in rows]
    def ret(n):
        return round((c[-1] / c[-1 - n] - 1) * 100, 2)
    hi20, lo20 = max(c[-20:]), min(c[-20:])
    hi60, lo60 = max(c[-60:]), min(c[-60:])
    ma = lambda n: round(sum(c[-n:]) / n, 2)
    v5 = sum(v[-5:]) / 5 if any(v[-5:]) else 0
    v20 = sum(v[-20:]) / 20 if any(v[-20:]) else 0
    return {
        "close": c[-1], "r5": ret(5), "r10": ret(10), "r20": ret(20), "r60": ret(60),
        "ma5": ma(5), "ma10": ma(10), "ma20": ma(20), "ma60": ma(60),
        "hi20": hi20, "lo20": lo20, "hi60": hi60, "lo60": lo60,
        "pos20": round((c[-1] - lo20) / (hi20 - lo20) * 100, 1) if hi20 > lo20 else None,
        "off_hi60": round((c[-1] / hi60 - 1) * 100, 1),
        "vol5_20": round(v5 / v20, 2) if v20 else None,
        "series60": [{"d": r["d"], "c": r["c"]} for r in rows[-60:]],
    }

print("== A. 行业板块日线 ==")
for code, name in BOARDS.items():
    rows = ths_kline(code)
    st = stats(rows)
    if st:
        data["boards"][name] = st
        print(f"{name}({code}): close={st['close']} r5={st['r5']}% r10={st['r10']}% r20={st['r20']}% r60={st['r60']}% "
              f"MA20={st['ma20']} MA60={st['ma60']} pos20={st['pos20']} offhi60={st['off_hi60']}% vol5/20={st['vol5_20']}")
    time.sleep(0.1)

# ---------- B. 同花顺概念清单 + 概念日线 ----------
KW = ["数据安全", "信创", "网络安全", "数据要素", "国产软件", "国资云", "东数西算",
      "华为昇腾", "华为鸿蒙", "华为欧拉", "华为鲲鹏", "数字经济", "云计算", "智慧政务",
      "数据确权", "AI应用", "AI智能体", "多模态AI", "AI语料", "AIGC"]

gn_rows = []
for page in range(1, 15):
    try:
        r = S.get(f"https://q.10jqka.com.cn/gn/index/field/199112/order/desc/page/{page}/", timeout=20)
        r.encoding = "gbk"
        t = r.text
    except Exception as e:
        print(f"[gn] page {page} err {e}")
        break
    got = 0
    for m in re.finditer(r"<tr>\s*<td>(\d+)</td>\s*<td><a[^>]*gn/(\d{6})/[^>]*>([^<]+)</a></td>(.*?)</tr>", t, re.S):
        code, nm = m.group(2), html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip()
        tds = [html_mod.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", m.group(4), re.S)]
        gn_rows.append({"code": code, "name": nm, "pct": num(tds[0]) if tds else None})
        got += 1
    if not got:
        break
print(f"\n== B. 概念清单 {len(gn_rows)} 个 ==")
matched = []
for g in gn_rows:
    if any(k in g["name"] for k in KW):
        matched.append(g)
print("匹配概念:", [(m["code"], m["name"]) for m in matched])
for g in matched[:20]:
    rows = ths_kline(g["code"])
    st = stats(rows)
    if st:
        data["concepts"][g["name"]] = {"code": g["code"], **st, "pct": g.get("pct")}
        print(f"{g['name']}({g['code']}): r5={st['r5']}% r10={st['r10']}% r20={st['r20']}% r60={st['r60']}% "
              f"pos20={st['pos20']} offhi60={st['off_hi60']}% vol5/20={st['vol5_20']}")
    time.sleep(0.08)

# ---------- C. 腾讯批量行情：ETF 候选 + 关键个股 ----------
ETF_CODES = ["515230", "159852", "512720", "159998", "516000", "515400", "562030",
             "159613", "560850", "516510", "159537", "159851", "560360", "588100"]
STOCK_CODES = [
    # 数据安全
    "sz002439", "sz300454", "sh688561", "sz002212", "sz300369", "sz002268", "sh688489", "sh688201", "sh603232", "sz300579",
    # 信创/IT服务/国产化
    "sh600536", "sz002368", "sz000034", "sh603019", "sz000938", "sh600410", "sz000158", "sz002261",
    "sz301236", "sz300339", "sh688692", "sh600588", "sh688111", "sz000977", "sz000066", "sh688152", "sz300659",
    # 通用软件/AI应用
    "sz002230", "sh600570", "sz300033", "sz002410", "sz300525", "sz300378",
]
def tencent_quotes(codes):
    out = {}
    for i in range(0, len(codes), 60):
        chunk = codes[i:i+60]
        try:
            r = S.get("https://qt.gtimg.cn/q=" + ",".join(chunk), timeout=15)
            r.encoding = "gbk"
            for line in r.text.strip().split(";"):
                if "=" not in line:
                    continue
                body = line.split("=", 1)[1].strip().strip('"')
                f = body.split("~")
                if len(f) < 47:
                    continue
                code = f[2]
                out[code] = {
                    "name": f[1], "code": code, "price": num(f[3]), "prev": num(f[4]),
                    "pct": num(f[32]), "turn": num(f[38]), "pe_ttm": num(f[39]),
                    "amp": num(f[43]), "mcap_flow": num(f[44]), "mcap_total": num(f[45]), "pb": num(f[46]),
                    "vol": num(f[36]) if len(f) > 36 else None,
                    "amount_wan": num(f[37]) if len(f) > 37 else None,
                }
        except Exception as e:
            print("[tencent err]", e)
        time.sleep(0.1)
    return out

print("\n== C1. ETF 候选 ==")
etf_q = tencent_quotes(["sh" + c if c.startswith("5") else "sz" + c for c in ETF_CODES])
for c, q in etf_q.items():
    print(f"{q['name']}({c}): price={q['price']} pct={q['pct']}% amt={q['amount_wan']}万 市值={q['mcap_total']}亿")
    data["etfs"][c] = q

print("\n== C2. 候选个股 ==")
stk_q = tencent_quotes(STOCK_CODES)
for c, q in stk_q.items():
    print(f"{q['name']}({c}): price={q['price']} pct={q['pct']}% PE={q['pe_ttm']} PB={q['pb']} 市值={q['mcap_total']}亿 换手={q['turn']}%")
    data["stocks"][c] = q

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print("\nSAVED:", OUT)
