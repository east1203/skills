#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
持仓上下文快照（供任何报告引用）

功能:
  读取权威持仓清单 报告/持仓追踪/holdings.json -> 拉取腾讯实时行情 ->
  计算 今日涨跌/浮盈/市值/权重/主题聚合 -> 写出快照 JSON+MD，并打印紧凑上下文。

用法:
  py holdings_context.py            # 拉行情，生成快照
  py holdings_context.py --no-quote # 不拉行情（离线，仅列持仓）

输出:
  stock_platform/报告/持仓追踪/持仓快照_latest.json
  stock_platform/报告/持仓追踪/持仓快照_latest.md

口径:
  - 港股(5位代码)按 HKD_CNY 近似汇率折算为人民币用于权重；标注“≈”。
  - 市值=股数×现价；权重=个股市值/组合总市值(CNY)；浮盈=(现价-成本)/成本。
  - 所有报告应读取 持仓快照_latest.json 并在报告中加入“持仓影响”小节。
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
HOLDINGS = PLATFORM / "报告" / "持仓追踪" / "holdings.json"
OUT_DIR = PLATFORM / "报告" / "持仓追踪"
OUT_JSON = OUT_DIR / "持仓快照_latest.json"
OUT_MD = OUT_DIR / "持仓快照_latest.md"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
HKD_CNY = 0.92  # 近似汇率（仅用于合并权重，标注≈）

# 行业 -> 主题桶（用于报告中按主题聚合）
THEME = {
    "半导体": "半导体",
    "光模块/CPO": "光模块/光通信",
    "算力服务器": "算力/服务器",
    "智能硬件": "智能硬件",
    "汽车零部件": "汽车零部件",
    "工业软件": "工业软件",
}


def sym_of(code):
    c = str(code)
    if len(c) == 5:
        return "hk" + c
    if c.startswith(("5", "6", "9")):  # 5xxxxx 为沪市ETF/基金
        return "sh" + c
    if c.startswith("8"):
        return "bj" + c
    return "sz" + c


def fetch_quotes(syms, tries=4):
    """腾讯批量行情：返回 {code6: {name, price, prev, chg, turn, pe, pb}}"""
    out = {}
    if not syms:
        return out
    url = "https://qt.gtimg.cn/q=" + ",".join(syms)
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"}, timeout=15)
            txt = r.content.decode("gbk", "ignore")
            for line in txt.split(";"):
                line = line.strip()
                if "=" not in line:
                    continue
                key = line.split("=", 1)[0].replace("v_", "")
                val = line.split("=", 1)[1].strip().strip('"')
                p = val.split("~")
                if len(p) < 6:
                    continue
                try:
                    price = float(p[3])
                    prev = float(p[4])
                except Exception:  # noqa: BLE001
                    continue
                if price <= 0 or prev <= 0:
                    continue
                code = key[2:] if key[:2] in ("sh", "sz", "bj", "hk") else key
                rec = {"name": p[1], "price": price, "prev": prev,
                       "chg": round((price / prev - 1) * 100, 2)}
                # A股(88列)可带换手/PE/PB
                if len(p) > 46:
                    try:
                        rec["turn"] = float(p[38]) if p[38] not in ("", "-") else None
                        rec["pe"] = float(p[39]) if p[39] not in ("", "-") else None
                        rec["pb"] = float(p[46]) if p[46] not in ("", "-") else None
                    except Exception:  # noqa: BLE001
                        pass
                out[code] = rec
            if out:
                return out
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(0.6 * (i + 1))
    if last:
        print(f"[warn] 行情获取失败：{last}", file=sys.stderr)
    return out


def build_snapshot(quote=True):
    hs = json.loads(HOLDINGS.read_text(encoding="utf-8"))
    syms = [sym_of(h["code"]) for h in hs]
    quotes = fetch_quotes(syms) if quote else {}

    rows = []
    for h in hs:
        code = str(h["code"])
        q = quotes.get(code) or {}
        price = q.get("price")
        shares = h.get("shares") or 0
        cost = h.get("cost")
        is_hk = len(code) == 5
        fx = HKD_CNY if is_hk else 1.0
        mv_native = price * shares if price is not None else None
        mv_cny = mv_native * fx if mv_native is not None else None
        pnl = ((price / cost - 1) * 100) if (price is not None and cost) else None
        rows.append({
            "code": code, "name": h.get("name") or q.get("name") or code,
            "industry": h.get("sector") or "", "theme": THEME.get(h.get("sector"), h.get("sector") or "其他"),
            "shares": shares, "cost": cost, "price": price, "chg": q.get("chg"),
            "pnl_pct": round(pnl, 2) if pnl is not None else None,
            "mv_native": round(mv_native, 2) if mv_native is not None else None,
            "mv_cny": round(mv_cny, 2) if mv_cny is not None else None,
            "is_hk": is_hk, "turn": q.get("turn"), "pe": q.get("pe"), "pb": q.get("pb"),
        })

    total_mv = sum(r["mv_cny"] for r in rows if r["mv_cny"] is not None)
    for r in rows:
        r["weight"] = round(r["mv_cny"] / total_mv * 100, 2) if (total_mv and r["mv_cny"] is not None) else None
    rows.sort(key=lambda r: -(r["mv_cny"] or 0))

    # 今日加权涨跌
    chg_tot = sum((r["mv_cny"] or 0) * (r["chg"] or 0) for r in rows if r["mv_cny"] is not None and r["chg"] is not None)
    wsum = sum((r["mv_cny"] or 0) for r in rows if r["mv_cny"] is not None and r["chg"] is not None)
    today_chg_w = round(chg_tot / wsum, 2) if wsum else None

    # 主题聚合
    themes = {}
    for r in rows:
        t = r["theme"]
        d = themes.setdefault(t, {"theme": t, "n": 0, "mv_cny": 0.0, "chgw": 0.0, "wsum": 0.0,
                                  "cost_mv": 0.0, "members": []})
        d["n"] += 1
        d["members"].append(r["name"])
        if r["mv_cny"] is not None:
            d["mv_cny"] += r["mv_cny"]
            if r["chg"] is not None:
                d["chgw"] += r["mv_cny"] * r["chg"]
                d["wsum"] += r["mv_cny"]
            if r["cost"] and r["shares"]:
                d["cost_mv"] += r["cost"] * r["shares"] * (HKD_CNY if r["is_hk"] else 1.0)
    theme_rows = []
    for t, d in themes.items():
        theme_rows.append({
            "theme": t, "n": d["n"], "members": d["members"],
            "mv_cny": round(d["mv_cny"], 2),
            "weight": round(d["mv_cny"] / total_mv * 100, 2) if total_mv else None,
            "chg_w": round(d["chgw"] / d["wsum"], 2) if d["wsum"] else None,
            "pnl_pct": round((d["mv_cny"] / d["cost_mv"] - 1) * 100, 2) if d["cost_mv"] else None,
        })
    theme_rows.sort(key=lambda x: -(x["mv_cny"] or 0))

    snap = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "source": str(HOLDINGS),
        "fx_hkd_cny": HKD_CNY,
        "quote_ok": bool(quotes),
        "total_mv_cny": round(total_mv, 2),
        "today_chg_w": today_chg_w,
        "count": len(rows),
        "holdings": rows,
        "themes": theme_rows,
    }
    return snap


def to_md(snap):
    tchg = f"{snap['today_chg_w']:+.2f}%" if snap["today_chg_w"] is not None else "行情未取到"
    lines = [f"# 持仓快照（{snap['generated_at']}）", "",
             f"- 持仓 **{snap['count']}** 只，总市值 **{snap['total_mv_cny'] / 1e4:.1f}万**"
             f"（CNY，港股按≈{snap['fx_hkd_cny']}折算）",
             f"- 今日市值加权涨跌 **{tchg}**",
             "", "## 主题分布", "",
             "| 主题 | 只数 | 权重 | 今日(加权) | 浮盈 | 成员 |", "|---|--:|--:|--:|--:|---|"]
    for t in snap["themes"]:
        chg = f"{t['chg_w']:.2f}%" if t["chg_w"] is not None else "—"
        pnl = f"{t['pnl_pct']:.1f}%" if t["pnl_pct"] is not None else "—"
        wt = f"{t['weight']:.1f}%" if t["weight"] is not None else "—"
        lines.append(f"| {t['theme']} | {t['n']} | {wt} | {chg} | {pnl} | {'、'.join(t['members'])} |")
    lines += ["", "## 持仓明细", "",
              "| 代码 | 名称 | 行业 | 股数 | 成本 | 现价 | 今日 | 浮盈 | 市值(万) | 权重 |",
              "|---|---|---|--:|--:|--:|--:|--:|--:|--:|"]
    for r in snap["holdings"]:
        cost = f"{r['cost']:.3f}" if r["cost"] is not None else "—"
        price = f"{r['price']:.2f}" if r["price"] is not None else "—"
        chg = f"{r['chg']:+.2f}%" if r["chg"] is not None else "—"
        pnl = f"{r['pnl_pct']:+.1f}%" if r["pnl_pct"] is not None else "—"
        mv = f"{r['mv_cny'] / 1e4:.1f}" if r["mv_cny"] is not None else "—"
        wt = f"{r['weight']:.1f}%" if r["weight"] is not None else "—"
        lines.append(f"| {r['code']} | {r['name']} | {r['industry']} | {r['shares']} | "
                     f"{cost} | {price} | {chg} | {pnl} | {mv} | {wt} |")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-quote", action="store_true")
    args = ap.parse_args()
    if not HOLDINGS.exists():
        raise SystemExit(f"缺少持仓清单：{HOLDINGS}")
    snap = build_snapshot(quote=not args.no_quote)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT_MD.write_text(to_md(snap), encoding="utf-8")
    print(json.dumps({"generated_at": snap["generated_at"], "count": snap["count"],
                      "total_mv_cny": snap["total_mv_cny"], "today_chg_w": snap["today_chg_w"],
                      "quote_ok": snap["quote_ok"],
                      "themes": [(t["theme"], t["weight"], t["chg_w"]) for t in snap["themes"]],
                      "json": str(OUT_JSON), "md": str(OUT_MD)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
