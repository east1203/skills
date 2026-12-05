#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
短线捕捉策略回测（默认最近 30 个交易日，起始 100,000 元）

- 复用 shortterm_pick.py 的 base_filter / cheap_score / score_stock / compute_sentiment / build_plan
- 历史全市场快照不可回溯，改为用「全市场日K」重建每日涨停/炸板/跌停、连板数、成交额/换手/流通市值
- 交易：盘后信号 → 次日开盘在 entry_low~entry_high 内买入；高开超上沿/低开破下沿放弃；
        T+1；止损/目标按当日高低点判定（同日均触及按止损优先）；到期收盘卖出
- 费用：佣金万 2.5（最低 5 元）、卖出印花税万 5；不含滑点
"""
import sys, json, math, time, re, html
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shortterm_pick as sp

PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
BASE = PLATFORM / "报告" / "短线捕捉"
DATA = BASE / "data"
DATA.mkdir(parents=True, exist_ok=True)
OUT_DIR = PLATFORM / "报告" / "分析报告" / "专题研究"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DAYS = 30
INIT = 100000.0
MAX_POS = 3
PER_MAX = 0.35
COMM = 0.00025
MIN_FEE = 5.0
STAMP = 0.0005
BARS_CACHE = DATA / "backtest_bars_full.json"


def log(msg):
    print(f"[bt] {msg}", flush=True)


def load_json(fp, default):
    try:
        return json.loads(Path(fp).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(fp, obj):
    Path(fp).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def bar_idx(bars, date):
    lo, hi, ans = 0, len(bars) - 1, None
    while lo <= hi:
        mid = (lo + hi) // 2
        if bars[mid]["day"] <= date:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ans


def ensure_bars(codes):
    cache = load_json(BARS_CACHE, {})
    todo = [c for c in codes if len(cache.get(c) or []) < 45]
    if not todo:
        log(f"日K缓存命中 {len(cache)} 只")
        return cache
    log(f"拉取日K：{len(todo)} 只（缓存已有 {len(cache)}）…")

    def one(c):
        return c, sp.fetch_kline(sp.sina_symbol(c), 90)

    done = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(one, c): c for c in todo}
        for f in as_completed(futs):
            c = futs[f]
            try:
                code, bars = f.result()
                if bars:
                    cache[code] = bars
            except Exception:
                pass
            done += 1
            if done % 200 == 0:
                save_json(BARS_CACHE, cache)
                log(f"  日K {done}/{len(todo)}（已缓存 {len(cache)}）")
    save_json(BARS_CACHE, cache)
    log(f"日K完成，合计 {len(cache)} 只")
    return cache


class BT:
    def __init__(self, cal, bars, uni_map, sh_bars, gem_bars):
        self.cal = cal
        self.bars = bars
        self.uni = uni_map
        self.sh_bars = sh_bars
        self.gem_bars = gem_bars
        self.shares = {c: v["shares"] for c, v in uni_map.items() if v.get("shares")}
        self.names = {c: v["name"] for c, v in uni_map.items()}
        self._day_cache = {}

    def bar_on(self, code, date):
        bars = self.bars.get(code) or []
        i = bar_idx(bars, date)
        if i is None or bars[i]["day"] != date or i < 1:
            return None
        return bars[i], bars[i - 1]["close"], i

    def limit_streak(self, code, bars, i, lp):
        n, j = 0, i
        while j >= 1:
            c, p = bars[j]["close"], bars[j - 1]["close"]
            if not p or p <= 0:
                break
            lim = round(p * (1 + lp / 100), 2)
            if c >= lim - 0.001:
                n += 1
                j -= 1
            else:
                break
        return n

    def day(self, date):
        if date in self._day_cache:
            return self._day_cache[date]
        rows, zt, zb, dt = {}, [], [], []
        for code, bars in self.bars.items():
            r = self.bar_on(code, date)
            if not r:
                continue
            b, prev, i = r
            price = b["close"]
            if not price or price <= 0 or prev <= 0:
                continue
            fs = self.shares.get(code)
            if not fs:
                continue
            name = self.names.get(code) or code
            pct = (price / prev - 1) * 100
            amount = b["volume"] * (b["high"] + b["low"] + price) / 3
            turnover = b["volume"] / fs * 100
            fmcap = fs * price / 1e8
            row = {
                "code": code, "symbol": sp.sina_symbol(code), "name": name,
                "price": price, "prev": prev, "open": b["open"], "high": b["high"], "low": b["low"],
                "pct": pct, "volume": b["volume"], "amount": amount, "turnover": turnover,
                "float_mcap_yi": fmcap, "total_mcap_yi": fmcap, "pe": None, "pb": None, "idx": i,
            }
            rows[code] = row
            lp = sp.limit_pct(code, name)
            up = round(prev * (1 + lp / 100), 2)
            dn = round(prev * (1 - lp / 100), 2)
            if price >= up - 0.001:
                lbc = self.limit_streak(code, bars, i, lp)
                fund = amount * (0.30 if price >= b["high"] - 0.005 else 0.10)  # 封单额代理
                zt.append({"c": code, "n": name, "p": price, "zdp": pct, "amount": amount,
                           "ltsz": fs * price, "hs": turnover, "lbc": lbc, "fbt": "",
                           "fund": fund, "zbc": 0, "hybk": ""})
            elif price <= dn + 0.001:
                dt.append({"c": code, "n": name, "p": price, "zdp": pct, "amount": amount,
                           "ltsz": fs * price, "hs": turnover})
            elif b["high"] >= up - 0.001:
                zb.append({"c": code, "n": name, "p": price, "zdp": pct, "amount": amount,
                           "ltsz": fs * price, "hs": turnover, "zbc": 1, "hybk": ""})
        zt_map = {x["c"]: x for x in zt}
        out = {
            "rows": rows, "zt_map": zt_map, "zt": zt, "zb": zb, "dt": dt,
            "zt_codes": set(zt_map), "zb_codes": {x["c"] for x in zb},
            "dt_codes": {x["c"] for x in dt},
        }
        self._day_cache[date] = out
        return out

    def prev_zt(self, date):
        i = self.cal.index(date)
        if i <= 0:
            return []
        return self.day(self.cal[i - 1])["zt"]

    def sentiment(self, date, rows):
        d = self.day(date)
        snap = {c: {"pct": r["pct"]} for c, r in rows.items()}
        sh_d = {"code": "sh000001", "bars": [b for b in self.sh_bars if b["day"] <= date]}
        gem_d = {"code": "sz399006", "bars": [b for b in self.gem_bars if b["day"] <= date]}
        amount_ratio = None
        sb = sh_d["bars"]
        if len(sb) >= 21:
            base = sum(b["volume"] for b in sb[-21:-1]) / 20
            amount_ratio = sb[-1]["volume"] / base if base else None
        return sp.compute_sentiment(d["zt"], d["zb"], d["dt"], snap, self.prev_zt(date),
                                    sh_d, gem_d, amount_ratio, session="close")

    def score_day(self, date, rows):
        d = self.day(date)
        passed = []
        for c, r in rows.items():
            ok, _ = sp.base_filter(r, allow_bse=False, allow_gem=True, allow_star=True,
                                   session="close", min_amount_yi=sp.MIN_AMOUNT_YI)
            if not ok:
                continue
            r["_cheap"] = sp.cheap_score(r, d["zt_codes"], "close")
            passed.append(r)
        passed.sort(key=lambda x: x["_cheap"], reverse=True)
        candidates = passed[:sp.PRESCREEN_N]
        have = {r["code"] for r in candidates}
        for c in d["zt_codes"]:
            r = rows.get(c)
            if r and c not in have:
                ok, _ = sp.base_filter(r, allow_bse=False, allow_gem=True, allow_star=True,
                                       session="close", min_amount_yi=sp.MIN_AMOUNT_YI)
                if ok:
                    candidates.append(r)
                    have.add(c)
        scored = []
        params = {"run_date": date, "session": "close"}
        for r in candidates:
            bars = (self.bars.get(r["code"]) or [])[: r["idx"] + 1]
            if len(bars) < 45:
                continue
            res = sp.score_stock(r, bars, d["zt_map"], d["dt_codes"], d["zb_codes"],
                                 {x["c"] for x in self.prev_zt(date)}, {}, params)
            if not res:
                continue
            score, subs, method, flags, reasons = res
            closes = [b["close"] for b in bars]
            highs = [b["high"] for b in bars]
            lows = [b["low"] for b in bars]
            scored.append({
                "row": r, "score": score, "sub_scores": subs, "method": method,
                "risk_flags": flags, "reasons": reasons,
                "ma10": sp.ma(closes, 10), "low5": min(lows[-5:]),
                "avg_price": (r["amount"] / r["volume"]) if r.get("volume") else None,
                "high60": max(highs[-61:-1]) if len(highs) >= 61 else max(highs[:-1]),
                "new_high60": closes[-1] > (max(highs[-61:-1]) if len(highs) >= 61 else max(highs[:-1])),
            })
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored

    def select(self, scored, senti, capital, cash):
        threshold = 75.0 if senti["gate"] == "caution" else sp.SCORE_PASS
        limit_n = min(MAX_POS, senti["max_picks"], 3)
        picks, budget_left = [], cash
        for it in scored:
            if len(picks) >= limit_n:
                break
            if it["score"] < threshold:
                continue
            row = it["row"]
            plan = sp.build_plan({
                "price": row["price"], "method": it["method"], "ma10": it["ma10"],
                "low5": it["low5"], "high60": it["high60"], "new_high60": it["new_high60"],
            }, capital, PER_MAX, senti["target_position_scale"], budget_cap=budget_left,
                session="close", avg_price=it.get("avg_price"))
            if not plan["suggested_shares"] or plan["suggested_cost"] > budget_left:
                continue
            budget_left -= plan["suggested_cost"]
            picks.append({
                "code": row["code"], "name": row["name"], "method": it["method"],
                "score": round(it["score"], 1), "close": row["price"],
                "entry_low": plan["entry_low"], "entry_high": plan["entry_high"],
                "stop": plan["stop"], "target1": plan["target1"], "target2": plan["target2"],
                "hold_days": plan["hold_days"], "suggested_shares": plan["suggested_shares"],
                "suggested_cost": plan["suggested_cost"],
            })
        return picks


def hold_max(txt):
    m = re.findall(r"\d+", str(txt or ""))
    return max(1, max(int(x) for x in m)) if m else 2


def universe_filtered():
    uni, fails = sp.fetch_universe()
    out = []
    for r in uni:
        code, name = r["code"], r["name"]
        if not name or "ST" in name.upper() or "退" in name:
            continue
        if code.startswith(("8", "4", "92")):
            continue
        if not r.get("price") or r["price"] < 1.5:
            continue
        fm = r.get("float_mcap_yi") or 0
        if fm < 20 or fm > 1000:
            continue
        out.append(r)
    return out, fails


def run_backtest():
    log("读取指数…")
    sh = sp.fetch_index({}, "sh000001", 160)
    gem = sp.fetch_index({}, "sz399006", 160)
    if not sh:
        raise SystemExit("指数K线获取失败")
    sh_bars = sh["bars"]
    cal = [b["day"] for b in sh_bars][-(DAYS + 1):]
    log(f"回测区间：{cal[0]} ~ {cal[-1]}，共 {len(cal)} 个交易日")

    log("获取全市场快照（名称/流通股本）…")
    uni, fails = universe_filtered()
    log(f"候选股票池 {len(uni)} 只（快照失败页 {fails}）")
    uni_map = {}
    for r in uni:
        uni_map[r["code"]] = {
            "name": r["name"],
            "shares": (r["float_mcap_yi"] * 1e8 / r["price"]) if r["price"] else 0,
        }
    bars = ensure_bars(sorted(uni_map))
    bt = BT(cal, bars, uni_map, sh_bars, gem["bars"] if gem else [])

    cash, positions, trades, curve = INIT, [], [], []
    picks_by_day = {}

    for i in range(1, len(cal)):
        d = cal[i]
        # 1) 开盘执行昨日信号
        for p in picks_by_day.get(cal[i - 1], []):
            if len(positions) >= MAX_POS:
                break
            r = bt.bar_on(p["code"], d)
            if not r:
                continue
            b = r[0]
            op = b["open"]
            if not op or op <= 0 or op > p["entry_high"] or op < p["entry_low"]:
                continue
            shares = min(int(p["suggested_shares"]), int(cash // (op * 100)) * 100)
            if shares < 100:
                continue
            cost = op * shares
            fee = max(MIN_FEE, cost * COMM)
            if cost + fee > cash:
                continue
            cash -= cost + fee
            positions.append({
                "code": p["code"], "name": p["name"], "method": p["method"], "score": p["score"],
                "shares": shares, "buy_price": op, "buy_date": d, "buy_fee": fee,
                "stop": p["stop"], "target1": p["target1"], "hold_max": hold_max(p["hold_days"]),
            })
        # 2) T+1 卖出
        for pos in list(positions):
            if pos["buy_date"] >= d:
                continue
            r = bt.bar_on(pos["code"], d)
            if not r:
                continue
            b = r[0]
            exit_px, reason = None, ""
            if b["open"] <= pos["stop"]:
                exit_px, reason = b["open"], "跳空止损"
            elif b["low"] <= pos["stop"]:
                exit_px, reason = pos["stop"], "触发止损"
            elif b["high"] >= pos["target1"]:
                exit_px, reason = pos["target1"], "达到目标"
            else:
                held = sum(1 for x in cal if pos["buy_date"] < x <= d)
                if held >= pos["hold_max"]:
                    exit_px, reason = b["close"], "持有到期"
            if exit_px:
                gross = exit_px * pos["shares"]
                fee = max(MIN_FEE, gross * COMM) + gross * STAMP
                cash += gross - fee
                pnl = (exit_px - pos["buy_price"]) * pos["shares"] - pos["buy_fee"] - fee
                trades.append({
                    "buy_date": pos["buy_date"], "sell_date": d, "code": pos["code"], "name": pos["name"],
                    "method": pos["method"], "score": pos["score"], "shares": pos["shares"],
                    "buy_price": round(pos["buy_price"], 3), "sell_price": round(exit_px, 3),
                    "pnl": round(pnl, 2), "ret_pct": round((exit_px / pos["buy_price"] - 1) * 100, 2),
                    "reason": reason, "hold": sum(1 for x in cal if pos["buy_date"] < x <= d),
                })
                positions.remove(pos)
        # 3) 收盘净值
        mv = 0.0
        for pos in positions:
            r = bt.bar_on(pos["code"], d)
            px = r[0]["close"] if r else pos["buy_price"]
            mv += px * pos["shares"]
        equity = cash + mv
        curve.append({"d": d, "equity": round(equity, 2), "cash": round(cash, 2), "mv": round(mv, 2),
                      "positions": len(positions), "bench": None, "picks": 0, "senti": None})
        # 4) 生成次日信号
        if i < len(cal) - 1:
            day = bt.day(d)
            senti = bt.sentiment(d, day["rows"])
            scored = bt.score_day(d, day["rows"])
            picks = [] if senti["gate"] == "block" else bt.select(scored, senti, equity, cash)
            picks_by_day[d] = picks
            curve[-1]["picks"] = len(picks)
            curve[-1]["senti"] = {"score": senti["score"], "level": senti["level"], "gate": senti["gate"]}
            log(f"  {d}: 情绪 {senti['score']} {senti['level']} / 候选 {len(scored)} / 选 {len(picks)}")

    bench0 = None
    for row, d in zip(curve, cal[1:]):
        i = bar_idx(sh_bars, d)
        px = sh_bars[i]["close"]
        if bench0 is None:
            bench0 = px
        row["bench"] = round(px / bench0 * INIT, 2)

    return {
        "meta": {"start": cal[1], "end": cal[-1], "days": len(curve), "init": INIT,
                 "universe": len(uni_map),
                 "params": {"max_pos": MAX_POS, "per_max": PER_MAX, "comm": COMM, "stamp": STAMP}},
        "curve": curve, "trades": trades,
        "open_positions": [{
            "code": p["code"], "name": p["name"], "shares": p["shares"],
            "buy_price": round(p["buy_price"], 3), "buy_date": p["buy_date"],
            "stop": p["stop"], "target1": p["target1"],
        } for p in positions],
        "final_equity": round(curve[-1]["equity"], 2) if curve else INIT,
        "picks_by_day": picks_by_day,
    }


def metrics(res):
    curve, trades = res["curve"], res["trades"]
    eq = [x["equity"] for x in curve]
    bench = [x["bench"] for x in curve if x["bench"]]
    peak, mdd = 0.0, 0.0
    for v in eq:
        peak = max(peak, v)
        if peak:
            mdd = max(mdd, (peak - v) / peak * 100)
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] < 0]
    gp = sum(t["pnl"] for t in wins)
    gl = abs(sum(t["pnl"] for t in losses))
    rets = [t["ret_pct"] for t in trades]
    return {
        "final": eq[-1] if eq else INIT,
        "ret": (eq[-1] / INIT - 1) * 100 if eq else 0,
        "bench_ret": (bench[-1] / INIT - 1) * 100 if bench else 0,
        "excess": ((eq[-1] / INIT) - (bench[-1] / INIT)) * 100 if eq and bench else 0,
        "mdd": mdd, "trades": len(trades), "wins": len(wins), "losses": len(losses),
        "win_rate": len(wins) / len(trades) * 100 if trades else 0,
        "avg_ret": sum(rets) / len(rets) if rets else 0,
        "avg_win": sum(t["ret_pct"] for t in wins) / len(wins) if wins else 0,
        "avg_loss": sum(t["ret_pct"] for t in losses) / len(losses) if losses else 0,
        "profit_factor": gp / gl if gl else (999 if gp else 0),
        "best": max(rets) if rets else 0, "worst": min(rets) if rets else 0,
        "avg_hold": sum(t["hold"] for t in trades) / len(trades) if trades else 0,
        "no_pick_days": sum(1 for x in curve if not x.get("picks")),
        "block_days": sum(1 for x in curve if (x.get("senti") or {}).get("gate") == "block"),
        "exposure": sum(1 for x in curve if x["positions"] > 0) / len(curve) * 100 if curve else 0,
        "peak": max(eq) if eq else INIT,
    }


def build_html(res, m):
    curve = res["curve"]
    W, H, pad = 1000, 320, 46
    vals = [x["equity"] for x in curve] + [x["bench"] for x in curve if x["bench"]]
    lo, hi = min(vals), max(vals)
    span = max(1e-9, hi - lo)
    lo -= span * 0.08
    hi += span * 0.08

    def X(i):
        return pad + (W - pad - 20) * i / max(1, len(curve) - 1)

    def Y(v):
        return pad + (H - pad - 30) * (1 - (v - lo) / (hi - lo))

    eq_pts = " ".join(f"{X(i):.1f},{Y(x['equity']):.1f}" for i, x in enumerate(curve))
    bm_pts = " ".join(f"{X(i):.1f},{Y(x['bench']):.1f}" for i, x in enumerate(curve) if x.get("bench"))
    xlabels = "".join(
        f'<text x="{X(i):.1f}" y="{H-8}" text-anchor="middle" fill="#8a8f98" font-size="11">{curve[i]["d"][5:]}</text>'
        for i in range(0, len(curve), max(1, len(curve) // 7)))
    yticks = "".join(
        f'<line x1="{pad}" x2="{W-20}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="rgba(128,128,128,.18)"/>'
        f'<text x="{pad-8}" y="{Y(v)+4:.1f}" text-anchor="end" fill="#8a8f98" font-size="11">{v/1e4:.1f}万</text>'
        for v in [lo + (hi - lo) * k / 4 for k in range(5)])

    def pct(x, d=2):
        return f"{x:+.{d}f}%"

    def money(v):
        return f"{v:,.0f}"

    rows = "".join(
        f"<tr><td>{t['buy_date']}</td><td>{t['sell_date']}</td><td><b>{html.escape(t['name'])}</b> "
        f"<span class='muted'>{t['code']}</span></td><td>{html.escape(t['method'])}</td>"
        f"<td class='r'>{t['buy_price']}</td><td class='r'>{t['sell_price']}</td>"
        f"<td class='r'>{t['shares']}</td><td class='r {'up' if t['pnl']>0 else 'down'}'>{t['pnl']:+,.2f}</td>"
        f"<td class='r {'up' if t['ret_pct']>0 else 'down'}'>{pct(t['ret_pct'])}</td>"
        f"<td>{html.escape(t['reason'])}</td><td class='r'>{t['hold']}</td></tr>"
        for t in res["trades"])

    daily_rows = "".join(
        f"<tr><td>{x['d']}</td><td class='r'>{x['equity']:,.0f}</td>"
        f"<td class='r {'up' if x['equity']>=INIT else 'down'}'>{pct((x['equity']/INIT-1)*100)}</td>"
        f"<td class='r'>{x.get('positions',0)}</td><td class='r'>{x.get('picks',0)}</td>"
        f"<td>{html.escape(((x.get('senti') or {}).get('level') or '—'))}</td></tr>"
        for x in curve)

    method_stat = {}
    for t in res["trades"]:
        d = method_stat.setdefault(t["method"], {"n": 0, "w": 0, "pnl": 0.0})
        d["n"] += 1
        d["w"] += 1 if t["pnl"] > 0 else 0
        d["pnl"] += t["pnl"]
    method_rows = "".join(
        f"<tr><td>{html.escape(k)}</td><td class='r'>{v['n']}</td>"
        f"<td class='r'>{v['w']/v['n']*100:.0f}%</td>"
        f"<td class='r {'up' if v['pnl']>0 else 'down'}'>{v['pnl']:+,.0f}</td></tr>"
        for k, v in sorted(method_stat.items(), key=lambda x: -x[1]["n"]))

    open_rows = "".join(
        f"<tr><td><b>{html.escape(p['name'])}</b> <span class='muted'>{p['code']}</span></td>"
        f"<td class='r'>{p['shares']}</td><td class='r'>{p['buy_price']}</td>"
        f"<td class='r'>{p['stop']}</td><td class='r'>{p['target1']}</td><td>{p['buy_date']}</td></tr>"
        for p in res["open_positions"])

    date_tag = res["meta"]["end"]
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>短线捕捉策略 30 日回测 · {date_tag}</title>
<style>
:root{{--bg:#f4f6fa;--surface:#fff;--surface2:#f0f3f9;--ink:#141821;--ink2:#3a4353;--muted:#6b7688;
--line:#e2e8f2;--brand:#1457e6;--up:#d43d3d;--down:#0d8a5f;--gold:#b07a12;--panel3:#e9eef7;--radius:16px}}
[data-theme="dark"]{{--bg:#0d1117;--surface:#151b24;--surface2:#1b222e;--ink:#e9eef7;--ink2:#c3ccda;--muted:#93a0b3;
--line:#28323f;--brand:#6ea2ff;--up:#ff6b6b;--down:#42d392;--gold:#e5b45a;--panel3:#222b39}}
*{{box-sizing:border-box;margin:0;padding:0}} body{{background:var(--bg);color:var(--ink);
font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC",system-ui,sans-serif;font-size:15px;line-height:1.7}}
.wrap{{max-width:1200px;margin:0 auto;padding:24px}}
.hero{{background:linear-gradient(135deg,var(--surface),var(--surface2));border:1px solid var(--line);
border-radius:22px;padding:26px 28px;margin-bottom:18px}}
h1{{font-size:26px;letter-spacing:-.5px}} .sub{{color:var(--muted);font-size:13px;margin-top:4px}}
.tags{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}}
.tag{{font-size:12px;font-weight:700;padding:3px 9px;border-radius:99px;background:var(--surface2);
border:1px solid var(--line);color:var(--muted)}}
.tag.up{{background:rgba(212,61,61,.08);color:var(--up);border-color:transparent}}
.tag.down{{background:rgba(13,138,95,.08);color:var(--down);border-color:transparent}}
.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:18px 0}}
.kpi{{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:12px 14px}}
.kpi .k{{font-size:11px;color:var(--muted)}}
.kpi .v{{font-size:20px;font-weight:800;margin-top:2px}}
.card{{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:20px 22px;margin:14px 0}}
h2{{font-size:19px;margin-bottom:10px}} h3{{font-size:15px;margin:14px 0 8px}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th{{text-align:left;background:var(--surface2);color:var(--ink2);padding:8px 10px;border-bottom:1px solid var(--line)}}
td{{padding:7px 10px;border-bottom:1px solid var(--line);color:var(--ink2)}}
.r{{text-align:right}} .up{{color:var(--up)}} .down{{color:var(--down)}} .muted{{color:var(--muted);font-size:12px}}
.note{{background:var(--surface2);border-left:4px solid var(--gold);border-radius:0 10px 10px 0;padding:10px 14px;
font-size:12.5px;color:var(--ink2);margin:10px 0}}
.theme{{position:fixed;right:18px;top:16px;border:1px solid var(--line);background:var(--surface);color:var(--ink);
border-radius:10px;padding:6px 10px;cursor:pointer}}
footer{{color:var(--muted);font-size:12px;text-align:center;margin:28px 0}}
@media(max-width:900px){{.grid{{grid-template-columns:repeat(3,1fr)}}}}
@media(max-width:600px){{.grid{{grid-template-columns:repeat(2,1fr)}}}}
</style></head><body>
<button class="theme" onclick="t()">🌙 夜间</button>
<div class="wrap">
<div class="hero">
  <h1>短线捕捉策略 · 30 个交易日回测</h1>
  <div class="sub">起始资金 100,000 元 · {res['meta']['start']} → {res['meta']['end']} · 全市场日K重建信号 · 次日开盘买入 · T+1</div>
  <div class="tags">
    <span class="tag {'up' if m['ret']>=0 else 'down'}">策略收益 {pct(m['ret'])}</span>
    <span class="tag {'down' if m['bench_ret']<0 else 'up'}">同期上证 {pct(m['bench_ret'])}</span>
    <span class="tag {'up' if m['excess']>=0 else 'down'}">超额 {pct(m['excess'])}</span>
    <span class="tag">期末 {money(m['final'])}</span>
  </div>
</div>
<div class="grid">
  <div class="kpi"><div class="k">期末权益</div><div class="v">{money(m['final'])}</div></div>
  <div class="kpi"><div class="k">总收益</div><div class="v {'up' if m['ret']>=0 else 'down'}">{pct(m['ret'])}</div></div>
  <div class="kpi"><div class="k">最大回撤</div><div class="v down">-{m['mdd']:.1f}%</div></div>
  <div class="kpi"><div class="k">交易笔数</div><div class="v">{m['trades']}</div></div>
  <div class="kpi"><div class="k">胜率</div><div class="v">{m['win_rate']:.0f}%</div></div>
  <div class="kpi"><div class="k">盈亏比</div><div class="v">{m['profit_factor']:.2f}</div></div>
</div>
<div class="card">
  <h2>净值曲线（策略 vs 上证）</h2>
  <svg viewBox="0 0 {W} {H}" style="width:100%;height:auto">
    {yticks}
    <polyline points="{bm_pts}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-dasharray="5 4"/>
    <polyline points="{eq_pts}" fill="none" stroke="var(--brand)" stroke-width="2.4"/>
    {xlabels}
  </svg>
  <div class="muted">蓝线：策略权益；灰虚线：上证同期（同起点 10 万）。</div>
</div>
<div class="card">
  <h2>交易统计</h2>
  <table><tr><th>指标</th><th class="r">数值</th><th>指标</th><th class="r">数值</th></tr>
  <tr><td>平均单笔收益</td><td class="r">{pct(m['avg_ret'])}</td><td>平均盈利</td><td class="r">{pct(m['avg_win'])}</td></tr>
  <tr><td>平均亏损</td><td class="r">{pct(m['avg_loss'])}</td><td>最佳单笔</td><td class="r up">{pct(m['best'])}</td></tr>
  <tr><td>最差单笔</td><td class="r down">{pct(m['worst'])}</td><td>平均持有</td><td class="r">{m['avg_hold']:.1f} 天</td></tr>
  <tr><td>空仓天数</td><td class="r">{m['no_pick_days']}</td><td>情绪闸门关闭天数</td><td class="r">{m['block_days']}</td></tr>
  <tr><td>持仓暴露天数占比</td><td class="r">{m['exposure']:.0f}%</td><td>区间最高权益</td><td class="r">{money(m['peak'])}</td></tr>
  </table>
</div>
<div class="card">
  <h2>按方法统计</h2>
  <table><tr><th>方法</th><th class="r">笔数</th><th class="r">胜率</th><th class="r">累计盈亏</th></tr>{method_rows or '<tr><td colspan=4>无交易</td></tr>'}</table>
</div>
<div class="card">
  <h2>逐笔交易（{len(res['trades'])} 笔）</h2>
  <table><tr><th>买入</th><th>卖出</th><th>标的</th><th>方法</th><th class="r">买价</th><th class="r">卖价</th>
  <th class="r">股数</th><th class="r">盈亏</th><th class="r">收益</th><th>卖出原因</th><th class="r">持有</th></tr>
  {rows or '<tr><td colspan=11>区间内无成交</td></tr>'}</table>
</div>
{('<div class="card"><h2>期末仍持有</h2><table><tr><th>标的</th><th class="r">股数</th><th class="r">买价</th><th class="r">止损</th><th class="r">目标</th><th>买入日</th></tr>' + open_rows + '</table></div>') if open_rows else ''}
<div class="card">
  <h2>每日净值</h2>
  <table><tr><th>日期</th><th class="r">权益</th><th class="r">累计收益</th><th class="r">持仓数</th><th class="r">当日选股</th><th>情绪</th></tr>{daily_rows}</table>
</div>
<div class="card">
  <h2>回测口径与局限</h2>
  <div class="note"><b>规则：</b>盘后按当日收盘数据生成信号，次日开盘在「买入区间」内成交；高开超过上沿或低开跌破下沿放弃；T+1；止损/目标按当日最高最低价判定，同日均触及按止损优先；到期收盘卖出；佣金万 2.5（最低 5 元）、卖出印花税万 5，未计滑点与冲击成本。</div>
  <div class="note"><b>数据重建：</b>历史全市场快照不可回溯，本回测用 {res['meta']['universe']} 只 A 股的日K重建每日涨停/炸板/跌停、连板数、成交额/换手/流通市值与涨跌家数；封单强度与封板时间无法还原，以「收盘接近最高价」代理封单强度，行业板块强度未纳入（板块加分缺失，评分可能偏低）。</div>
  <div class="note"><b>样本：</b>30 个交易日、约 {res['meta']['days']} 个有效交易日；情绪闸门关闭日不交易。回测结果对市场环境高度敏感，仅代表该区间的历史表现。</div>
  <div class="note"><b>用途：</b>仅用于研究策略在近期市场环境下的历史表现，不构成投资建议。短线交易风险高，实盘请严格执行止损与仓位纪律。</div>
</div>
<footer>数据：新浪日K · 生成 {datetime.now().strftime('%Y-%m-%d %H:%M')} · shortterm_backtest.py</footer>
</div>
<script>
function t(){{const h=document.documentElement,d=h.dataset.theme==='dark';h.dataset.theme=d?'light':'dark';
document.querySelector('.theme').textContent=d?'🌙 夜间':'☀️ 白天';localStorage.setItem('bt-theme',h.dataset.theme);}}
(function(){{const x=localStorage.getItem('bt-theme');if(x){{document.documentElement.dataset.theme=x;
document.querySelector('.theme').textContent=x==='dark'?'☀️ 白天':'🌙 夜间';}}}})();
</script>
</body></html>"""


def main():
    res = run_backtest()
    m = metrics(res)
    save_json(DATA / "backtest_30d.json", {"meta": res["meta"], "metrics": m,
                                           "curve": res["curve"], "trades": res["trades"],
                                           "open_positions": res["open_positions"]})
    fp = OUT_DIR / f"短线捕捉策略30日回测_{res['meta']['end']}.html"
    fp.write_text(build_html(res, m), encoding="utf-8")
    log(f"回测完成：期末 {m['final']:,.0f}（{m['ret']:+.2f}%），上证 {m['bench_ret']:+.2f}%，"
        f"交易 {m['trades']} 笔，胜率 {m['win_rate']:.0f}%")
    log(f"报告：{fp}")
    print("RESULT_JSON " + json.dumps({
        "final": m["final"], "ret": round(m["ret"], 2), "bench": round(m["bench_ret"], 2),
        "trades": m["trades"], "win_rate": round(m["win_rate"], 1), "report": str(fp),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
