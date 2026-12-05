#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TOP5% 成交拥挤度数据构建

定义: TOP5%拥挤度 = A股成交额前 5% 个股的成交额之和 / 当日 A 股总成交额。
数据:
  - 今日精确: 新浪全A分页(Market_Center.getHQNodeData, hs_a, 按 amount 排序)
  - 历史近似: 取今日成交额前 SAMPLE 只，逐只腾讯日K(含成交额)回算近 DAYS 个交易日
      (近似原因: 免费源无全市场逐日成交额；样本=当前活跃大票，近月轮动有限，误差可控，已标注)
输出: 报告/A股拥挤度/data/top5_cache.json
用法: py top5_crowding.py [--today-only] [--days 45] [--sample 400]
"""
import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股拥挤度")
DATA = BASE / "data"
TOP5_PATH = DATA / "top5_cache.json"
CROWD_CACHE = DATA / "crowding_cache.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
S = requests.Session(); S.trust_env = True
S.headers.update({"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"})

SINA_URL = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
TX_KLINE = "https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get"


def sina_all():
    rows, page = [], 1
    while page <= 80:
        p = {"page": page, "num": 100, "sort": "amount", "asc": "0",
             "node": "hs_a", "symbol": "", "_s_r_a": "page"}
        try:
            r = S.get(SINA_URL, params=p, timeout=15)
            txt = r.text.strip()
            data = json.loads(txt.replace("'", '"')) if txt.startswith("[") else []
        except Exception as e:  # noqa: BLE001
            print(f"[sina] page {page} err {e}", file=sys.stderr)
            break
        if not data:
            break
        rows += data
        if len(data) < 100:
            break
        page += 1
        time.sleep(0.08)
    return rows


def exact_from_rows(rows):
    vals = []
    for x in rows:
        try:
            a = float(x.get("amount") or 0)
        except Exception:  # noqa: BLE001
            a = 0
        if a > 0:
            vals.append((str(x.get("symbol", "")), a))
    if not vals:
        return None
    vals.sort(key=lambda z: -z[1])
    n = len(vals)
    total = sum(a for _, a in vals)
    top_n = max(1, round(n * 0.05))
    share = sum(a for _, a in vals[:top_n]) / total * 100
    return {"share": round(share, 2), "n": n, "top_n": top_n,
            "total_yi": round(total / 1e8, 1), "src": "sina-exact",
            "syms": [s for s, _ in vals[:max(top_n, 400)]]}


def tx_amounts(sym):
    try:
        r = S.get(TX_KLINE, params={"param": f"{sym},day,,,800,qfq"},
                  headers={"Referer": "https://gu.qq.com/"}, timeout=15)
        node = (r.json().get("data") or {}).get(sym) or {}
        arr = node.get("day") or node.get("qfqday") or []
        out = {}
        for row in arr:
            try:
                ymd = str(row[0]).replace("-", "")
                amt = float(row[8]) / 1e4 if row[8] not in (None, "") else None  # 万元->亿元
                if amt:
                    out[ymd] = amt
            except Exception:  # noqa: BLE001
                continue
        return out
    except Exception:  # noqa: BLE001
        return {}


def tx_index_tv():
    """中证全指(000985) 日成交额(亿元) + 交易日，直接取腾讯日K，避免依赖缓存日期。"""
    try:
        r = S.get(TX_KLINE, params={"param": "sh000985,day,,,800,qfq"},
                  headers={"Referer": "https://gu.qq.com/"}, timeout=20)
        node = (r.json().get("data") or {}).get("sh000985") or {}
        arr = node.get("day") or node.get("qfqday") or []
        out = {}
        for row in arr:
            try:
                ymd = str(row[0]).replace("-", "")
                amt = float(row[8]) / 1e4 if row[8] not in (None, "") else None
                if amt:
                    out[ymd] = amt
            except Exception:  # noqa: BLE001
                continue
        return out
    except Exception:  # noqa: BLE001
        return {}


def load_total_tv():
    try:
        c = json.loads(CROWD_CACHE.read_text(encoding="utf-8"))
        return {y: v.get("tv") for y, v in (c.get("cs", {}).get("000985", {}) or {}).items()}
    except Exception:  # noqa: BLE001
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today-only", action="store_true")
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--sample", type=int, default=400)
    a = ap.parse_args()

    DATA.mkdir(parents=True, exist_ok=True)
    cache = {}
    if TOP5_PATH.exists():
        try:
            cache = json.loads(TOP5_PATH.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = {}
    series = cache.get("series", {})

    print("[top5] 拉取新浪全A成交额...", file=sys.stderr)
    rows = sina_all()
    ex = exact_from_rows(rows)
    if not ex:
        raise SystemExit("新浪全A为空，无法计算")
    today = None
    try:
        today = rows[0].get("day") or None
    except Exception:  # noqa: BLE001
        pass
    # 交易日以 crowding 缓存/行情为准：用最新交易日
    tv = tx_index_tv() or load_total_tv()
    dates = sorted(tv.keys())
    if not dates:
        raise SystemExit("缺少中证全指(000985)成交额数据")
    latest = dates[-1]
    iso_latest = f"{latest[:4]}-{latest[4:6]}-{latest[6:]}"
    ex["top_n"] = ex.get("top_n")
    series[iso_latest] = {"share": ex["share"], "n": ex["n"], "top_n": ex["top_n"],
                          "total_yi": ex["total_yi"], "src": "sina-exact"}
    print(f"[top5] 今日精确 {iso_latest}: 前5%({ex['top_n']}/{ex['n']})占比 {ex['share']}%", file=sys.stderr)

    if not a.today_only:
        sample_syms = ex.get("syms", [])[:a.sample]
        print(f"[top5] 回溯近 {a.days} 日，样本 {len(sample_syms)} 只，逐只取腾讯日K成交额...", file=sys.stderr)
        amt = {}
        for i, sym in enumerate(sample_syms):
            d = tx_amounts(sym)
            if d:
                amt[sym] = d
            if i % 50 == 0:
                print(f"[top5]   {i}/{len(sample_syms)}", file=sys.stderr)
            time.sleep(0.05)
        got = [s for s in sample_syms if s in amt]
        print(f"[top5] 成功 {len(got)}/{len(sample_syms)} 只，开始回算", file=sys.stderr)
        top_n = ex["top_n"]
        for ymd in dates[-a.days:]:
            iso = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
            if iso in series and series[iso].get("src") == "sina-exact":
                continue
            tot = tv.get(ymd)
            if not tot:
                continue
            vals = sorted((amt[s].get(ymd) for s in got if amt[s].get(ymd)), reverse=True)
            if len(vals) < 50:
                continue
            share = sum(vals[:top_n]) / tot * 100
            series[iso] = {"share": round(share, 2), "n": ex["n"], "top_n": top_n,
                           "total_yi": round(tot, 1), "src": "sample-approx",
                           "sample": len(got)}

    out = {"updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
           "market_n": ex["n"], "definition": "前5%个股成交额之和/全A成交额",
           "note": "今日精确(新浪全A)；历史为当前成交额前N样本近似(腾讯日K), 标注 src",
           "series": dict(sorted(series.items()))}
    TOP5_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"updated": out["updated"], "today": iso_latest, "today_share": ex["share"],
                      "points": len(series), "file": str(TOP5_PATH)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
