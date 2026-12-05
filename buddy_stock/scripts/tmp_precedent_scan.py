# -*- coding: utf-8 -*-
"""新央企成立事件的历史行情复盘：事件窗口收益"""
import json, time
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"

EVENTS = [
    # (事件名, 事件日(T0), [(code,name), ...])
    ("中国电气装备集团成立", "2021-09-27", [("000400", "许继电气"), ("600312", "平高电气"), ("601179", "中国西电")]),
    ("中国稀土集团成立", "2021-12-23", [("600111", "北方稀土"), ("000831", "中国稀土")]),
    ("中国物流集团成立", "2021-12-06", [("600787", "中储股份"), ("603128", "华贸物流")]),
    ("中国资源循环集团成立", "2024-10-18", [("002340", "格林美"), ("600217", "中再资环")]),
    ("中国长安汽车集团成立", "2025-06-05", [("000625", "长安汽车"), ("600178", "东安动力"), ("600698", "湖南天雁")]),
]

def sym(code):
    if code.startswith(("5", "6", "9")):
        return "sh" + code
    if code.startswith("8"):
        return "bj" + code
    return "sz" + code

def fetch_kline_range(code, start, end):
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
           f"param={sym(code)},day,{start},{end},320,qfq")
    for attempt in range(3):
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=15)
            d = r.json()
            data = d.get("data", {}).get(sym(code), {})
            k = data.get("qfqday") or data.get("day") or []
            return [{"date": x[0], "close": float(x[2])} for x in k]
        except Exception:
            time.sleep(1.0 * (attempt + 1))
    return []

def window_return(k, t0):
    # 找到事件日及之后最近交易日
    idx = None
    for i, row in enumerate(k):
        if row["date"] >= t0:
            idx = i
            break
    if idx is None or idx == 0:
        return None
    base = k[idx - 1]["close"]  # T-1 收盘
    out = {"T0_date": k[idx]["date"], "base": base}
    for n in (1, 3, 5, 10, 20):
        j = idx + n - 1
        if j < len(k):
            out[f"T+{n}"] = round((k[j]["close"] / base - 1) * 100, 2)
        else:
            out[f"T+{n}"] = None
    # 事件后20日最大涨幅/最大回撤（相对T-1）
    seg = k[idx:idx + 20]
    if seg:
        out["max20"] = round((max(x["close"] for x in seg) / base - 1) * 100, 2)
        out["min20"] = round((min(x["close"] for x in seg) / base - 1) * 100, 2)
    return out

results = []
for name, t0, stocks in EVENTS:
    # 取事件前后窗口
    y, m, d = map(int, t0.split("-"))
    start = f"{y-1}-{m:02d}-01" if m > 1 else f"{y-1}-12-01"
    end = f"{y}-{m:02d}-{min(d+45, 28):02d}" if d <= 25 else f"{y+1}-01-31"
    # 简化：给足 100 天窗口
    from datetime import date, timedelta
    dt0 = date(y, m, d)
    start = (dt0 - timedelta(days=120)).isoformat()
    end = (dt0 + timedelta(days=60)).isoformat()
    for code, sname in stocks:
        k = fetch_kline_range(code, start, end)
        ret = window_return(k, t0) if k else None
        results.append({"event": name, "t0": t0, "code": code, "stock": sname, "ret": ret})
        time.sleep(0.4)

out = r"C:\Users\dongyongkang\.claude\skills\buddy_stock\scripts\tmp_precedent_scan.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("saved", out)
