#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""盘中大盘分析 → 飞书推送（daily_stock_analysis）

由 stock_platform/server.py 的 intraday_autopilot 在交易日的固定时点调用：
  09:45 / 10:45 / 11:00 / 12:30 / 13:45 / 14:00 / 14:45

用法:
  py intraday_market_push.py --slot 09:45            # 常规推送
  py intraday_market_push.py --slot 09:45 --dry-run  # 只打印消息，不发送
  py intraday_market_push.py --slot 手动 --force      # 非交易日测试（用最近交易数据）

数据源（本机东财 push2 被拦截，按平台惯例全部走可用源）:
  - 指数/分时/日K: 腾讯 qt.gtimg.cn + web.ifzq.gtimg.cn
  - 行业板块/涨跌家数: 同花顺 thshy（宽度=各行业涨跌家数求和，兜底新浪全A扫描）
  - 涨停/跌停/炸板: 东财 push2ex 涨停池
  - 持仓: 报告/持仓追踪/holdings.json + 腾讯实时（复用 holdings_context.fetch_quotes）
输出:
  - 飞书文本消息（HMAC-SHA256 签名）
  - stock_platform/market_push_state.json：pushed / skip_date
"""
import argparse
import base64
import hashlib
import hmac
import html as html_mod
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HOME = Path.home()
PLATFORM = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform"
CONFIG_PATH = PLATFORM / "config.json"
STATE_PATH = PLATFORM / "market_push_state.json"

# 知识库归档（随 buddy_stock skill 记忆存放）
MEMORY_ROOT = HOME / ".claude" / "skills" / "buddy_stock" / "memory"
MARKET_DAILY_DIR = MEMORY_ROOT / "market_daily"
MARKET_RECORDS_DIR = MARKET_DAILY_DIR / "records"
MARKET_DAILY_MD_DIR = MARKET_DAILY_DIR / "daily"
MARKET_INDEX_PATH = MARKET_DAILY_DIR / "index.json"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
S = requests.Session()
S.trust_env = False
S.proxies = {}

TX_INDEXES = [
    ("sh000001", "上证指数"),
    ("sz399001", "深证成指"),
    ("sz399006", "创业板指"),
    ("sh000688", "科创50"),
    ("sh000300", "沪深300"),
    ("bj899050", "北证50"),
]

# 双创专项：走势/量能 + 对应 ETF 放量监测
DUAL_INDEXES = [("科创50", "sh000688"), ("创业板指", "sz399006")]
ETF_GROUPS = [
    ("科创50", ["sh588000", "sh588080"]),
    ("创业板", ["sz159915", "sz159952"]),
]
ETF_FALLBACK_NAMES = {
    "sh588000": "科创50ETF", "sh588080": "科创50ETF易方达",
    "sz159915": "创业板ETF", "sz159952": "创业板ETF广发",
}

SLOT_LABELS = {
    "09:45": "早盘观察",
    "10:45": "上午中段",
    "11:00": "上午收官",
    "12:30": "午间小结",
    "13:45": "午后开局",
    "14:00": "午后中段",
    "14:45": "尾盘定调",
}

FMT = "%Y-%m-%d"


def log(msg):
    print(msg, flush=True)


def nf(v, d=None):
    try:
        x = float(v)
        if x != x:  # NaN
            return d
        return x
    except Exception:
        return d


def rd(v, n=2):
    return round(v, n) if isinstance(v, (int, float)) else v


# ------------------------------------------------------------------ 腾讯行情
def fetch_tx_quotes(syms):
    """批量腾讯行情（指数/ETF 通用）→ {sym: {name, price, prev, pct, amount_wan, time, open, high, low, liangbi}}"""
    syms = list(syms)
    if not syms:
        return {}
    url = "https://qt.gtimg.cn/q=" + ",".join(syms)
    try:
        r = S.get(url, headers={**UA, "Referer": "https://gu.qq.com/"}, timeout=10)
        txt = r.content.decode("gbk", "ignore")
    except Exception as e:
        log(f"[intraday] 行情失败: {e}")
        return {}
    out = {}
    for line in txt.split(";"):
        line = line.strip()
        if "=" not in line or "~" not in line:
            continue
        key = line.split("=", 1)[0].replace("v_", "").strip()
        p = line.split("=", 1)[1].strip().strip('"').split("~")
        if key not in syms or len(p) < 38:
            continue
        price, prev = nf(p[3]), nf(p[4])
        if not price or not prev:
            continue
        out[key] = {
            "name": p[1], "price": price, "prev": prev,
            "pct": rd(nf(p[32], 0.0)), "open": nf(p[5]),
            "high": nf(p[33]), "low": nf(p[34]),
            "amount_wan": nf(p[37], 0.0), "time": str(p[30] or ""),
            "liangbi": nf(p[49]) if len(p) > 49 else None,
        }
    return out


def fetch_index_quotes():
    return fetch_tx_quotes([s for s, _ in TX_INDEXES])


def fetch_minute(sym="sh000001"):
    """腾讯分时 → [(hhmm, price, cum_amount_yuan)]"""
    try:
        u = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={sym}"
        r = S.get(u, headers=UA, timeout=10)
        d = r.json().get("data", {}).get(sym, {})
        rows = (d.get("data") or {}).get("data") or []
    except Exception as e:
        log(f"[intraday] 分时数据失败: {e}")
        return []
    out = []
    for row in rows:
        p = str(row).split()
        if len(p) >= 2:
            px = nf(p[1])
            if px is None:
                continue
            amt = nf(p[3]) if len(p) >= 4 else None
            out.append((p[0], px, amt))
    return out


def fetch_daily(sym, days=30):
    """腾讯日K（前复权）→ [{date, close, amount_wan}]"""
    try:
        r = S.get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                  params={"param": f"{sym},day,,,{days},qfq"}, headers=UA, timeout=12)
        d = r.json().get("data", {}).get(sym, {})
        rows = d.get("qfqday") or d.get("day") or []
    except Exception as e:
        log(f"[intraday] 日K失败 {sym}: {e}")
        return []
    out = []
    for a in rows:
        try:
            amt = None
            for i in (8, 6):  # newfqkline: 8=成交额(万)，部分端点 6=成交额
                if len(a) > i:
                    v = nf(a[i])
                    if v is not None:
                        amt = v
                        break
            out.append({"date": str(a[0]), "close": float(a[2]),
                        "amount_wan": amt})
        except Exception:
            continue
    return out


def trade_minutes(hhmm):
    """交易分钟内进度（9:30-11:30 + 13:00-15:00 各120分钟）"""
    try:
        t = int(str(hhmm)[:2]) * 60 + int(str(hhmm)[2:4])
    except Exception:
        return 0
    am0, am1, pm0, pm1 = 9 * 60 + 30, 11 * 60 + 30, 13 * 60, 15 * 60
    if t <= am0:
        return 0
    if t <= am1:
        return t - am0
    if t < pm0:
        return 120
    if t <= pm1:
        return 120 + (t - pm0)
    return 240


def avg_amount_yi(daily, today_key, n=5):
    """最近 n 个完整交易日的日均成交额（亿）"""
    rows = [x for x in daily if x["date"] < today_key and x.get("amount_wan")]
    if not rows:
        return None
    rows = rows[-n:]
    return sum(x["amount_wan"] for x in rows) / len(rows) / 1e4


def volume_pace(today_wan, avg5_yi, progress):
    """当日累计成交额 → (今日亿, 外推全天亿, 外推/5日均量)"""
    today_yi = today_wan / 1e4 if today_wan else None
    pred = ratio = None
    if today_yi and avg5_yi and progress >= 0.1:
        pred = today_yi / progress
        ratio = pred / avg5_yi
    return today_yi, pred, ratio


def vol_label(ratio, fallback=None):
    r = ratio if ratio is not None else fallback
    if r is None:
        return "—"
    if r >= 1.5:
        return "显著放量"
    if r >= 1.1:
        return "放量"
    if r <= 0.6:
        return "显著缩量"
    if r <= 0.9:
        return "缩量"
    return "平量"


def trend_shape(mf, q):
    """走势定性（冲高回落/探底回升/单边下行…）+ 日内位置/较开盘/近30分"""
    if mf:
        last, high, low = mf["last"], mf["high"], mf["low"]
        pos = (last - low) / (high - low) if high > low else 0.5
        cdo = mf.get("chg_from_open")
        ht, lt = mf.get("high_time") or "", mf.get("low_time") or ""
        last_t = mf.get("last_time") or ""
        if high > low and ht < last_t and (last / high - 1) * 100 <= -0.5:
            shape = "冲高回落"
        elif high > low and lt < last_t and (last / low - 1) * 100 >= 0.5:
            shape = "探底回升"
        elif cdo is not None and cdo <= -0.8 and pos <= 0.35:
            shape = "单边下行"
        elif cdo is not None and cdo >= 0.8 and pos >= 0.65:
            shape = "震荡上行"
        elif cdo is not None and abs(cdo) <= 0.3:
            shape = "窄幅震荡"
        else:
            shape = "震荡偏弱" if (cdo or 0) < 0 else "震荡偏强"
        return {"shape": shape, "pos": pos, "cdo": cdo, "last30": mf.get("last30")}
    if q.get("open") and q.get("high") and q.get("low"):
        pos = (q["price"] - q["low"]) / (q["high"] - q["low"]) if q["high"] > q["low"] else 0.5
        cdo = (q["price"] / q["open"] - 1) * 100 if q["open"] else None
        return {"shape": "—", "pos": pos, "cdo": cdo, "last30": None}
    return {}


def build_dual_index(name, sym, quote, progress, today_key):
    """双创指数专项：走势 + 量能（成交额/5日均量）"""
    if not quote:
        return None
    mf = minute_features(fetch_minute(sym))
    daily = fetch_daily(sym, 30)
    closes = [x["close"] for x in daily if x["date"] < today_key]
    ma5 = sum(closes[-5:]) / 5 if len(closes) >= 5 else None
    ma20 = sum(closes[-20:]) / 20 if len(closes) >= 20 else None
    avg5 = avg_amount_yi(daily, today_key)
    today_yi, pred_yi, ratio = volume_pace(quote.get("amount_wan"), avg5, progress)
    ts = trend_shape(mf, quote)
    ma_state = ""
    if ma20:
        if quote["price"] > ma20 * 1.003:
            ma_state = "MA20上方"
        elif quote["price"] < ma20 * 0.997:
            ma_state = "MA20下方"
        else:
            ma_state = "MA20附近"
    return {"name": name, "sym": sym, "price": quote["price"], "pct": quote["pct"],
            "today_yi": today_yi, "pred_yi": pred_yi, "avg5_yi": avg5, "ratio": ratio,
            "ma5": ma5, "ma20": ma20, "ma_state": ma_state, **ts}


def build_etf_stats(sym, quote, daily, progress, today_key):
    """对应ETF放量：今日成交额按进度外推 vs 5日日均，参考量比"""
    if not quote:
        return None
    avg5 = avg_amount_yi(daily, today_key)
    today_yi, pred_yi, ratio = volume_pace(quote.get("amount_wan"), avg5, progress)
    return {"sym": sym, "name": quote.get("name") or ETF_FALLBACK_NAMES.get(sym, sym),
            "price": quote["price"], "pct": quote["pct"],
            "today_yi": today_yi, "avg5_yi": avg5, "ratio": ratio,
            "liangbi": quote.get("liangbi"), "label": vol_label(ratio, quote.get("liangbi"))}


def dual_read(duals, etfs):
    """双创规则化解读（走势×量能；ETF放量确认）"""
    def sentence(d):
        pct, ratio = d.get("pct"), d.get("ratio")
        if pct is None:
            return None
        if pct <= -1:
            if ratio is not None and ratio >= 1.1:
                return f"{d['name']}放量下跌，抛压较重"
            if ratio is not None and ratio <= 0.9:
                return f"{d['name']}缩量下跌，抛压衰减中"
            return f"{d['name']}平量下跌"
        if pct >= 1:
            if ratio is not None and ratio >= 1.1:
                return f"{d['name']}放量上涨，动能较强"
            if ratio is not None and ratio <= 0.9:
                return f"{d['name']}缩量反弹，持续性待观察"
            return f"{d['name']}平量上涨"
        return f"{d['name']}窄幅震荡"
    parts = [s for s in (sentence(d) for d in duals) if s]
    hot = [e for e in etfs if (e.get("ratio") or 0) >= 1.5]
    if hot:
        parts.append("对应ETF显著放量：" + "、".join(e["name"] for e in hot))
    elif etfs and all((e.get("ratio") or 0) <= 0.9 for e in etfs):
        parts.append("对应ETF普遍缩量")
    return "；".join(parts)


def minute_features(arr):
    if not arr:
        return {}
    pts = [(t, px) for t, px, _ in arr]
    hi = max(pts, key=lambda x: x[1])
    lo = min(pts, key=lambda x: x[1])
    last_t, last_px = pts[-1]
    open_px = pts[0][1]
    # 最近30分钟（上午/下午分段，跨午休取下午首点）
    seg = [p for p in pts if (p[0] <= "1130" if last_t <= "1130" else p[0] >= "1300")] or pts
    base = seg[max(0, len(seg) - 31)][1]
    last30 = (last_px / base - 1) * 100 if base else None
    return {"open": open_px, "last_time": last_t, "last": last_px,
            "high": hi[1], "high_time": hi[0], "low": lo[1], "low_time": lo[0],
            "chg_from_open": (last_px / open_px - 1) * 100 if open_px else None,
            "last30": last30}


# ------------------------------------------------------------------ 同花顺板块
THS_HEADERS = {**UA, "Referer": "http://q.10jqka.com.cn/"}


def _ths_num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return None


def fetch_ths_boards():
    """同花顺行业板块（~90个）→ [{code,name,pct,amount_yi,net_yi,up,down,leader,leader_pct}]"""
    rows, seen = [], set()
    for page in (1, 2):
        u = f"https://q.10jqka.com.cn/thshy/index/field/199112/order/desc/page/{page}/"
        text = ""
        for attempt in (0, 1):
            try:
                r = S.get(u, headers=THS_HEADERS, timeout=15)
                r.encoding = "gbk"
                text = r.text
                break
            except Exception:
                if attempt == 0:
                    time.sleep(0.8)
        if not text:
            continue
        for m in re.finditer(
                r"<tr>\s*<td>(\d+)</td>\s*<td><a[^>]*code/(\d{6})/[^>]*>([^<]+)</a></td>(.*?)</tr>",
                text, re.S):
            code = m.group(2)
            if code in seen:
                continue
            tds = [html_mod.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                   for x in re.findall(r"<td[^>]*>(.*?)</td>", m.group(4), re.S)]
            if len(tds) < 9:
                continue
            seen.add(code)
            rows.append({
                "code": code,
                "name": html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip(),
                "pct": _ths_num(tds[0]),
                "amount_yi": _ths_num(tds[2]),
                "net_yi": _ths_num(tds[3]),
                "up": int(_ths_num(tds[4]) or 0),
                "down": int(_ths_num(tds[5]) or 0),
                "leader": tds[7] or "",
                "leader_pct": _ths_num(tds[9]) if len(tds) > 9 else None,
            })
    return rows


def sina_breadth(max_sec=20):
    """新浪全A兜底扫描 → {up, down, flat, complete, n}（限时20s/40页）"""
    u = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
    t0 = time.time()
    up = down = flat = 0
    page, complete, total_rows = 1, False, 0
    while page <= 40 and (time.time() - t0) < max_sec:
        try:
            r = S.get(u, params={"page": page, "num": 100, "node": "hs_a",
                                 "symbol": "", "_s_r_a": "page"},
                      headers={**UA, "Referer": "https://finance.sina.com.cn/"}, timeout=8)
            txt = r.text.strip()
            try:
                data = json.loads(txt)
            except Exception:
                data = json.loads(txt.replace("'", '"')) if txt.startswith("[") else []
        except Exception:
            break
        if not data:
            complete = True
            break
        total_rows += len(data)
        for x in data:
            cp = nf(x.get("changepercent"), 0.0)
            if cp > 0:
                up += 1
            elif cp < 0:
                down += 1
            else:
                flat += 1
        if len(data) < 100:
            complete = True
            break
        page += 1
    if not (up or down):
        return None
    return {"up": up, "down": down, "flat": flat, "complete": complete, "n": total_rows}


# ------------------------------------------------------------------ 涨停池
def fetch_pool(ep, date_compact):
    p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
         "Pageindex": "0", "pagesize": "300",
         "sort": ("fund:asc" if "DTPool" in ep else "fbt:asc"),
         "date": date_compact, "_": "1"}
    try:
        r = S.get(f"https://push2ex.eastmoney.com/{ep}", params=p, headers=UA, timeout=12)
        d = r.json()
        return (d.get("data") or {}).get("pool") or []
    except Exception as e:
        log(f"[intraday] {ep} 失败: {e}")
        return []


def pool_stats(date_compact):
    zt = fetch_pool("getTopicZTPool", date_compact)
    dt = fetch_pool("getTopicDTPool", date_compact)
    zb = fetch_pool("getTopicZBPool", date_compact)
    if not (zt or dt or zb):
        return {}
    max_board = max([(x.get("lbc") or 1) for x in zt], default=0)
    return {"zt": len(zt), "dt": len(dt), "zb": len(zb),
            "zb_rate": rd(len(zb) / max(1, len(zt) + len(zb)) * 100, 0),
            "max_board": max_board}


# ------------------------------------------------------------------ 持仓
def holdings_summary():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import holdings_context as hc  # noqa: E402
        hs = json.loads(hc.HOLDINGS.read_text(encoding="utf-8"))
        quotes = hc.fetch_quotes([hc.sym_of(h["code"]) for h in hs])
    except Exception as e:
        log(f"[intraday] 持仓数据失败: {e}")
        return None
    if not quotes:
        return None
    rows = []
    for h in hs:
        code = str(h["code"])
        q = quotes.get(code) or {}
        price, chg = q.get("price"), q.get("chg")
        shares = h.get("shares") or 0
        fx = 0.92 if len(code) == 5 else 1.0
        mv = price * shares * fx if price else None
        rows.append({"name": h.get("name") or code, "sector": h.get("sector") or "其他",
                     "chg": chg, "mv": mv})
    valid = [r for r in rows if r["chg"] is not None and r["mv"]]
    if not valid:
        return None
    mv_sum = sum(r["mv"] for r in valid)
    chg_w = sum(r["mv"] * r["chg"] for r in valid) / mv_sum if mv_sum else None
    movers = sorted(valid, key=lambda x: x["chg"], reverse=True)
    themes = {}
    for r in valid:
        t = themes.setdefault(r["sector"], {"mv": 0.0, "chgw": 0.0})
        t["mv"] += r["mv"]
        t["chgw"] += r["mv"] * r["chg"]
    theme_rows = []
    for name, t in themes.items():
        if t["mv"] <= 0:
            continue
        theme_rows.append({"name": name, "weight": t["mv"] / mv_sum * 100,
                           "chg": t["chgw"] / t["mv"]})
    theme_rows.sort(key=lambda x: x["weight"], reverse=True)
    return {
        "chg_w": rd(chg_w), "count": len(valid),
        "total_mv_yi": rd(mv_sum / 1e8, 1),
        "up": [m for m in movers if (m["chg"] or 0) > 0][:2],
        "down": [m for m in movers if (m["chg"] or 0) < 0][-2:][::-1],
        "themes": theme_rows,
    }


# ------------------------------------------------------------------ 规则化判断
def build_verdict(ctx):
    sh = ctx["sh"]
    cyb = ctx["cyb"]
    ret_parts = []
    if sh:
        ret_parts.append((sh["pct"], 0.6))
    if cyb:
        ret_parts.append((cyb["pct"], 0.4))
    ret = (sum(v * w for v, w in ret_parts) / sum(w for _, w in ret_parts)) if ret_parts else 0.0

    breadth = ctx.get("breadth") or {}
    up, down = breadth.get("up"), breadth.get("down")
    up_ratio = (up / (up + down)) if (up is not None and down is not None and (up + down) > 0) else None
    pools = ctx.get("pools") or {}
    zt, dt = pools.get("zt"), pools.get("dt")
    vol = ctx.get("volume") or {}
    ratio = vol.get("ratio")
    ma20 = (ctx.get("ma") or {}).get("ma20")
    price = sh["price"] if sh else None
    mf = ctx.get("minute") or {}

    score, drivers = 0.0, []
    # 指数方向
    if ret >= 1.2:
        score += 2.2
    elif ret >= 0.5:
        score += 1.4
    elif ret >= 0.1:
        score += 0.6
    elif ret > -0.1:
        score += 0.0
    elif ret > -0.5:
        score -= 0.6
    elif ret > -1.2:
        score -= 1.4
    else:
        score -= 2.2
    # 宽度
    if up_ratio is not None:
        if up_ratio >= 0.65:
            score += 1.5
            drivers.append(f"宽度健康（上涨占比 {up_ratio * 100:.0f}%）")
        elif up_ratio >= 0.55:
            score += 0.9
            drivers.append(f"涨多跌少（上涨占比 {up_ratio * 100:.0f}%）")
        elif up_ratio >= 0.45:
            score += 0.2
            drivers.append("多空均衡")
        elif up_ratio >= 0.35:
            score -= 0.6
            drivers.append(f"跌多涨少（上涨占比 {up_ratio * 100:.0f}%）")
        elif up_ratio >= 0.25:
            score -= 1.2
            drivers.append(f"普跌（上涨占比仅 {up_ratio * 100:.0f}%）")
        else:
            score -= 1.8
            drivers.append(f"恐慌式普跌（上涨占比 {up_ratio * 100:.0f}%）")
    # 涨跌停情绪
    if zt is not None and dt is not None:
        if dt > zt * 1.5:
            score -= 1.0
            drivers.append(f"跌停 {dt} 远超涨停 {zt}，情绪退潮")
        elif dt > zt:
            score -= 0.5
            drivers.append(f"跌停 {dt} 多于涨停 {zt}")
        elif zt >= max(10, dt * 2):
            score += 0.8
            drivers.append(f"涨停 {zt}、跌停 {dt}，情绪活跃")
        else:
            drivers.append(f"涨停 {zt}/跌停 {dt}")
    # 量能 × 方向（开盘前 25 分钟进度太小，量能外推噪声大，不参与打分）
    if ratio is not None and (vol.get("progress") or 0) >= 0.1:
        vol_tag = "放量" if ratio >= 1.1 else ("缩量" if ratio <= 0.9 else "平量")
        if ret > 0.2 and ratio >= 1.1:
            score += 0.6
        elif ret > 0.2 and ratio <= 0.85:
            score -= 0.2
        elif ret < -0.2 and ratio >= 1.15:
            score -= 0.9
            vol_tag = "放量下跌"
        elif ret < -0.2 and ratio <= 0.85:
            score += 0.4
            vol_tag = "缩量下跌（抛压减轻）"
        drivers.append(vol_tag)
    # 位置 vs MA20
    if price and ma20:
        if price > ma20 * 1.003:
            score += 0.5
            drivers.append(f"运行于 MA20（{ma20:.0f}）上方")
        elif price < ma20 * 0.997:
            score -= 0.5
            drivers.append(f"跌破 MA20（{ma20:.0f}）")
    # 日内方向
    cdo = mf.get("chg_from_open")
    if cdo is not None:
        if cdo > 0.4:
            score += 0.3
        elif cdo < -0.4:
            score -= 0.3

    if score >= 3:
        label, tone = "强势上行", "up"
    elif score >= 1.2:
        label, tone = "偏强震荡", "up"
    elif score > -1.2:
        label, tone = "分化震荡", "flat"
    elif score > -3:
        label, tone = "偏弱震荡", "down"
    else:
        label, tone = "弱势下行", "down"

    advisory = {
        "强势上行": ["持股待涨，不追高；涨幅过大可分批止盈",
                 "回踩不破 MA5 可继续持有/低吸",
                 "跟踪领涨板块，关注量能能否维持"],
        "偏强震荡": ["持股为主，回调不破 MA20 可低吸",
                 "不追高，等回踩确认再加仓",
                 "关注宽度能否扩散、量能是否配合"],
        "分化震荡": ["结构性行情：强势板块持股，弱势票反弹换仓",
                 "控制总仓位，不追涨杀跌",
                 "关注上涨家数能否修复"],
        "偏弱震荡": ["控制仓位，反弹优先减弱势股",
                 "不抄底，等缩量企稳信号",
                 "跌破关键位的持仓设好止损"],
        "弱势下行": ["防守为主：降低仓位、多看少动",
                 "不接飞刀，等待放量止跌/缩量筑底",
                 "持仓严格执行止损，避免情绪化操作"],
    }[label]

    return {"label": label, "tone": tone, "score": rd(score, 1),
            "drivers": drivers[:3], "advice": advisory}


# ------------------------------------------------------------------ 组装消息
def fmt_amount(yi):
    if yi is None:
        return "—"
    if yi >= 10000:
        return f"{yi / 10000:.2f} 万亿"
    return f"{yi:.0f} 亿"


def fmt_pct(v, sign=True):
    if v is None:
        return "—"
    return f"{v:+.2f}%" if sign else f"{v:.2f}%"


def compose_message(ctx, verdict, args):
    slot = args.slot
    label = SLOT_LABELS.get(slot) or "手动推送"
    now = datetime.now()
    head = f"📊 盘中大盘分析 · {now.strftime('%m-%d')} {slot}（{label}）"
    test_data = ctx["data_date"] != now.strftime("%Y%m%d")
    if args.force and test_data:
        head += "【测试】"

    lines = [head, "━━━━━━━━━━━━"]
    show_hm = ctx.get("show_hm") or ctx["data_hm"]
    dh, dm = show_hm[:2], show_hm[2:4]
    lines.append(f"⏱ 数据截至 {dh}:{dm}（{ctx['data_date'][:4]}-{ctx['data_date'][4:6]}-{ctx['data_date'][6:]}）")

    # 指数
    idx_line = []
    for name in ("上证指数", "深证成指", "创业板指", "科创50", "沪深300"):
        rec = ctx["idx_names"].get(name)
        if not rec:
            continue
        idx_line.append(f"{name} {rec['price']:.2f} {rec['pct']:+.2f}%")
    if idx_line:
        lines.append("【指数】" + " | ".join(idx_line))

    # 量能
    vol = ctx.get("volume") or {}
    if vol.get("today_yi") is not None:
        s = f"【量能】两市成交 {fmt_amount(vol['today_yi'])}"
        if vol.get("pred_yi") and 0.1 <= vol.get("progress", 0) <= 0.95:
            s += f"，按进度预估全天约 {fmt_amount(vol['pred_yi'])}"
        if vol.get("avg5_yi"):
            tag = ("放量" if (vol.get("ratio") or 1) >= 1.1
                   else "缩量" if (vol.get("ratio") or 1) <= 0.9 else "平量")
            s += f"（5日均量 {fmt_amount(vol['avg5_yi'])}，{vol.get('ratio', 1):.2f}×，{tag}）"
        lines.append(s)

    # 宽度 + 涨跌停
    breadth = ctx.get("breadth") or {}
    pools = ctx.get("pools") or {}
    parts = []
    up, down = breadth.get("up"), breadth.get("down")
    if up is not None and down is not None:
        ratio = up / (up + down) * 100 if (up + down) else 0
        src = "全A" if breadth.get("complete") else "样本"
        parts.append(f"上涨 {up} / 下跌 {down}（{src}，上涨占比 {ratio:.0f}%）")
    if pools:
        p = f"涨停 {pools.get('zt')} / 跌停 {pools.get('dt')} / 炸板 {pools.get('zb')}"
        if pools.get("max_board"):
            p += f"（最高 {pools['max_board']} 板）"
        parts.append(p)
    if parts:
        lines.append("【宽度】" + "；".join(parts))

    # 板块
    boards = ctx.get("boards") or []
    if boards:
        mb = [b for b in boards if b.get("pct") is not None]
        top = sorted([b for b in mb if b["pct"] > 0], key=lambda x: x["pct"], reverse=True)[:3]
        bot = sorted([b for b in mb if b["pct"] < 0], key=lambda x: x["pct"])[:3]
        up_s = "、".join(f"{b['name']} {b['pct']:+.1f}%" for b in top) or "全线下跌"
        dn_s = "、".join(f"{b['name']} {b['pct']:+.1f}%" for b in bot) or "全线飘红"
        lines.append(f"【板块】↑ {up_s}  ｜  ↓ {dn_s}")
        inflow = [b for b in mb if b.get("net_yi") is not None]
        if inflow:
            inf = sorted(inflow, key=lambda x: x["net_yi"], reverse=True)[:2]
            lines.append("【资金】净流入前列：" + "、".join(
                f"{b['name']} {b['net_yi']:+.1f} 亿" for b in inf))

    # 关键位
    mf = ctx.get("minute") or {}
    if ctx.get("sh"):
        lv = []
        if ctx["ma"].get("ma5"):
            lv.append(f"MA5 {ctx['ma']['ma5']:.0f}")
        if ctx["ma"].get("ma20"):
            lv.append(f"MA20 {ctx['ma']['ma20']:.0f}")
        if mf.get("high") and mf.get("low"):
            lv.append(f"日内高 {mf['high']:.2f} / 低 {mf['low']:.2f}")
        if lv:
            lines.append("【关键位】上证 " + " ｜ ".join(lv))

    # 双创走势/量能 + 对应ETF放量
    for i, d in enumerate(ctx.get("duals") or []):
        head = "【双创】" if i == 0 else "　　　　"
        seg = [f"{d['name']} {d['price']:.2f} {d['pct']:+.2f}%"]
        meta = []
        if d.get("shape"):
            meta.append(d["shape"])
        if d.get("pos") is not None:
            meta.append(f"日内位置{d['pos'] * 100:.0f}%")
        if d.get("last30") is not None:
            meta.append(f"近30分{d['last30']:+.2f}%")
        if d.get("ma_state"):
            meta.append(d["ma_state"])
        if meta:
            seg.append(" · ".join(meta))
        if d.get("today_yi"):
            vol = f"成交{d['today_yi']:.0f}亿"
            if d.get("ratio") is not None and d.get("avg5_yi"):
                vol += f"（5日均量{d['ratio']:.2f}×，{vol_label(d['ratio'])}）"
            seg.append(vol)
        lines.append(head + " ｜ ".join(s for s in seg if s))
    for gname, syms in ETF_GROUPS:
        items = [e for e in (ctx.get("etfs") or []) if e["sym"] in syms]
        if not items:
            continue
        txts = []
        for e in items:
            bits = [f"{e['name']} {e['pct']:+.1f}%"]
            if e.get("today_yi"):
                bits.append(f"成交{e['today_yi']:.0f}亿")
            if e.get("liangbi") is not None:
                bits.append(f"量比{e['liangbi']:.2f}")
            if e.get("ratio") is not None:
                bits.append(f"估算{e['ratio']:.1f}×")
            bits.append(f"（{e['label']}）")
            txts.append(" ".join(bits))
        lines.append(f"【双创ETF·{gname}】" + " ｜ ".join(txts))
    if ctx.get("dual_read"):
        lines.append("【解读】" + ctx["dual_read"])

    # 持仓
    hd = ctx.get("holdings")
    if hd:
        sh_pct = ctx["sh"]["pct"] if ctx.get("sh") else None
        diff = ""
        if sh_pct is not None and hd.get("chg_w") is not None:
            d = hd["chg_w"] - sh_pct
            if d <= -0.05:
                diff = f"（跑输上证 {abs(d):.2f}pct）"
            elif d >= 0.05:
                diff = f"（跑赢上证 {d:.2f}pct）"
            else:
                diff = "（与上证基本同步）"
        s = f"【持仓】组合 {fmt_pct(hd['chg_w'])}{diff}"
        ups = "、".join(f"{m['name']} {m['chg']:+.1f}%" for m in hd.get("up") or [])
        dns = "、".join(f"{m['name']} {m['chg']:+.1f}%" for m in hd.get("down") or [])
        extra = []
        if ups:
            extra.append("领涨 " + ups)
        if dns:
            extra.append("领跌 " + dns)
        if extra:
            s += "；" + "；".join(extra)
        lines.append(s)
        worst = next((t for t in hd.get("themes") or []
                      if t["weight"] >= 10 and t["chg"] <= -1.0), None)
        if worst:
            lines.append(f"⚠️ 重仓主题「{worst['name']}」{worst['chg']:+.1f}%（权重 {worst['weight']:.0f}%）"
                         "走弱，留意主线退潮风险")

    # 判断 / 操作
    drv = "；".join(verdict["drivers"]) if verdict["drivers"] else ""
    lines.append(f"【判断】{verdict['label']}" + (f"：{drv}" if drv else ""))
    lines.append("【操作】" + "；".join(f"{chr(0x2460 + i)} {a}" for i, a in enumerate(verdict["advice"])))
    if slot == "14:45":
        lines.append("⏰ 尾盘提示：临近收盘，按计划执行，避免追涨杀跌")
    if args.force and test_data:
        lines.append("⚠️ 非交易日测试消息（使用最近交易日数据）")
    lines.append("━━━━━━━━━━━━")
    lines.append("数据：腾讯行情/同花顺/东财涨停池 · 自动推送，仅供参考，不构成投资建议")
    return "\n".join(lines)


# ------------------------------------------------------------------ 飞书
def load_feishu_cfg():
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        f = (cfg.get("intraday_push") or {}).get("feishu") or {}
        return f.get("webhook"), f.get("secret")
    except Exception as e:
        log(f"[intraday] 读取 config.json 失败: {e}")
        return None, None


def send_feishu(text):
    webhook, secret = load_feishu_cfg()
    if not webhook or not secret:
        return False, "config.json 缺少 intraday_push.feishu.webhook/secret"
    ts = str(int(time.time()))
    sign = base64.b64encode(hmac.new(
        (ts + "\n" + secret).encode("utf-8"), digestmod=hashlib.sha256).digest()).decode()
    payload = {"timestamp": ts, "sign": sign, "msg_type": "text",
               "content": {"text": text}}
    try:
        r = S.post(webhook, json=payload, headers={"Content-Type": "application/json"}, timeout=12)
        d = r.json()
    except Exception as e:
        return False, f"请求失败: {e}"
    if d.get("code") == 0:
        return True, "success"
    return False, json.dumps(d, ensure_ascii=False)


# ------------------------------------------------------------------ 状态
def read_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def write_state(st):
    try:
        st["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:
        log(f"[intraday] 状态写入失败: {e}")


def mark_skip(day_key):
    st = read_state()
    st["skip_date"] = day_key
    write_state(st)


def mark_pushed(day_key, slot):
    st = read_state()
    pushed = st.setdefault("pushed", {})
    arr = pushed.setdefault(day_key, [])
    if slot not in arr:
        arr.append(slot)
    for k in sorted(pushed)[:-10]:
        pushed.pop(k, None)
    st["last_push"] = {"date": day_key, "slot": slot, "at": time.time()}
    write_state(st)


# ------------------------------------------------------------------ 知识库归档
def set_record_dir(base):
    """测试/自定义归档目录（默认写入 buddy_stock skill memory）"""
    global MARKET_DAILY_DIR, MARKET_RECORDS_DIR, MARKET_DAILY_MD_DIR, MARKET_INDEX_PATH
    base = Path(base)
    MARKET_DAILY_DIR = base
    MARKET_RECORDS_DIR = base / "records"
    MARKET_DAILY_MD_DIR = base / "daily"
    MARKET_INDEX_PATH = base / "index.json"


def _read_json_file(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _write_json_file(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def is_test_record(ctx, args):
    """非交易日/强制模式生成的分析标为测试，不入索引与每日 MD"""
    return bool(args.force and ctx.get("data_date") != datetime.now().strftime("%Y%m%d"))


def build_record(ctx, verdict, args, text):
    """把一次盘中分析整理为结构化记录（供预测复盘）"""
    now = datetime.now()
    indices = []
    for _, name in TX_INDEXES:
        r = (ctx.get("idx_names") or {}).get(name)
        if not r:
            continue
        indices.append({"name": name, "price": r.get("price"), "pct": r.get("pct"),
                        "amount_yi": rd((r.get("amount_wan") or 0) / 1e4, 1)})
    boards = [b for b in (ctx.get("boards") or []) if b.get("pct") is not None]
    sectors = {
        "top": [{"name": b["name"], "pct": b["pct"]}
                for b in sorted(boards, key=lambda x: x["pct"], reverse=True)[:5]],
        "bottom": [{"name": b["name"], "pct": b["pct"]}
                   for b in sorted(boards, key=lambda x: x["pct"])[:5]],
    }
    b = ctx.get("breadth") or {}
    up, down = b.get("up"), b.get("down")
    up_ratio = rd(up / (up + down), 3) if (up is not None and down is not None and (up + down) > 0) else None
    hd = ctx.get("holdings") or {}
    mf = ctx.get("minute") or {}
    duals = [{"name": d["name"], "pct": d["pct"], "shape": d.get("shape"),
              "pos": rd(d.get("pos"), 3), "last30": rd(d.get("last30")),
              "ma_state": d.get("ma_state"), "amount_yi": rd(d.get("today_yi"), 1),
              "ratio": rd(d.get("ratio"), 2)} for d in (ctx.get("duals") or [])]
    etfs = [{"code": e["sym"], "name": e["name"], "pct": e["pct"],
             "amount_yi": rd(e.get("today_yi"), 1), "liangbi": rd(e.get("liangbi")),
             "ratio": rd(e.get("ratio"), 2), "label": e.get("label")} for e in (ctx.get("etfs") or [])]
    return {
        "date": now.strftime(FMT),
        "slot": args.slot,
        "at": now.strftime("%Y-%m-%d %H:%M:%S"),
        "data_date": ctx.get("data_date"),
        "data_hm": ctx.get("show_hm"),
        "test": is_test_record(ctx, args),
        "indices": indices,
        "volume": ctx.get("volume") or {},
        "breadth": {"up": up, "down": down, "up_ratio": up_ratio,
                    "source": "全A" if b.get("complete") else ("样本" if b else None)},
        "pools": ctx.get("pools") or {},
        "sectors": sectors,
        "duals": duals,
        "etfs": etfs,
        "levels": {"ma5": rd((ctx.get("ma") or {}).get("ma5")),
                   "ma20": rd((ctx.get("ma") or {}).get("ma20")),
                   "day_high": mf.get("high"), "day_low": mf.get("low")},
        "holdings": {
            "chg_w": hd.get("chg_w"), "total_mv_yi": hd.get("total_mv_yi"),
            "up": [{"name": m["name"], "pct": m["chg"]} for m in (hd.get("up") or [])],
            "down": [{"name": m["name"], "pct": m["chg"]} for m in (hd.get("down") or [])],
            "themes": [{"name": t["name"], "weight": rd(t["weight"], 1), "pct": rd(t["chg"], 2)}
                       for t in (hd.get("themes") or [])[:6]],
        },
        "verdict": {"label": verdict.get("label"), "score": verdict.get("score"),
                    "drivers": verdict.get("drivers"), "advice": verdict.get("advice")},
        "text": text,
    }


def compose_daily_md(rec, day):
    lines = [f"# 大盘分析归档 · {day}", "",
             f"> 最新快照：{rec['slot']}（{rec['at']}，数据截至 {rec.get('data_hm') or '—'}）。"
             "由 intraday_market_push.py 自动写入，供后续行情研判与预测复盘；"
             "14:45 为收盘前最后自动快照，收盘口径以盘后简报为准。", ""]
    idx_txt = "；".join(f"{x['name']} {x.get('price')}（{x['pct']:+.2f}%）"
                       for x in rec.get("indices") or [] if x.get("price") is not None)
    if idx_txt:
        lines.append(f"- **指数**：{idx_txt}")
    vol = rec.get("volume") or {}
    if vol.get("today_yi"):
        s = f"- **量能**：两市 {vol['today_yi']} 亿"
        if vol.get("ratio"):
            s += f"（预估 {vol['ratio']:.2f}× 5日均量）"
        lines.append(s)
    br = rec.get("breadth") or {}
    if br.get("up") is not None:
        s = f"- **宽度**：上涨 {br.get('up')} / 下跌 {br.get('down')}"
        if br.get("up_ratio") is not None:
            s += f"（{br['up_ratio'] * 100:.0f}%）"
        p = rec.get("pools") or {}
        if p:
            s += f"；涨停 {p.get('zt')} / 跌停 {p.get('dt')} / 炸板 {p.get('zb')}"
        lines.append(s)
    sec = rec.get("sectors") or {}
    if sec.get("top"):
        top = "、".join(f"{x['name']} {x['pct']:+.1f}%" for x in sec["top"][:3])
        bot = "、".join(f"{x['name']} {x['pct']:+.1f}%" for x in sec["bottom"][:3])
        lines.append(f"- **板块**：↑ {top} ｜ ↓ {bot}")
    if rec.get("duals"):
        dd = "；".join(f"{x['name']} {x['pct']:+.2f}%（{x.get('shape') or '—'}，量能×{x.get('ratio') if x.get('ratio') is not None else '—'}）"
                       for x in rec["duals"])
        lines.append(f"- **双创**：{dd}")
    if rec.get("etfs"):
        ee = "；".join(f"{x['name']} {x['pct']:+.1f}%（{x.get('label')}）" for x in rec["etfs"])
        lines.append(f"- **ETF**：{ee}")
    hd = rec.get("holdings") or {}
    if hd.get("chg_w") is not None:
        s = f"- **持仓**：组合 {hd['chg_w']:+.2f}%"
        if hd.get("down"):
            s += "；领跌 " + "、".join(f"{m['name']} {m['pct']:+.1f}%" for m in hd["down"])
        lines.append(s)
    v = rec.get("verdict") or {}
    if v.get("label"):
        s = f"- **判断**：{v['label']}（score {v.get('score')}）"
        if v.get("drivers"):
            s += "：" + "；".join(v["drivers"])
        lines.append(s)
        if v.get("advice"):
            lines.append("- **操作**：" + "；".join(v["advice"]))
    lines += ["", "## 原始推送文本", "", rec.get("text") or "", ""]
    return "\n".join(lines)


def save_record(rec):
    """写入当日分时点记录；非测试记录同时更新 index.json 与 daily MD"""
    day = rec["date"]
    MARKET_RECORDS_DIR.mkdir(parents=True, exist_ok=True)
    path = MARKET_RECORDS_DIR / f"{day}.json"
    doc = _read_json_file(path)
    doc.setdefault("date", day)
    doc.setdefault("slots", {})
    doc["slots"][rec["slot"]] = rec
    doc["updated_at"] = rec["at"]
    _write_json_file(path, doc)
    info = {"record": str(path), "index": False, "md": None}
    if rec.get("test"):
        return info

    idx = _read_json_file(MARKET_INDEX_PATH)
    days = idx.get("days") or {}
    sh = next((x for x in rec["indices"] if x["name"] == "上证指数"), {})
    cyb = next((x for x in rec["indices"] if x["name"] == "创业板指"), {})
    kc = next((x for x in rec["indices"] if x["name"] == "科创50"), {})
    vol = rec.get("volume") or {}
    br = rec.get("breadth") or {}
    pools = rec.get("pools") or {}
    hd = rec.get("holdings") or {}
    days[day] = {
        "slot": rec["slot"], "at": rec["at"], "data_hm": rec.get("data_hm"),
        "sh_close": sh.get("price"), "sh_pct": sh.get("pct"),
        "cyb_pct": cyb.get("pct"), "kc_pct": kc.get("pct"),
        "total_yi": vol.get("today_yi"), "vol_ratio": vol.get("ratio"),
        "up": br.get("up"), "down": br.get("down"), "up_ratio": br.get("up_ratio"),
        "zt": pools.get("zt"), "dt": pools.get("dt"),
        "verdict": (rec.get("verdict") or {}).get("label"),
        "score": (rec.get("verdict") or {}).get("score"),
        "holdings_chg": hd.get("chg_w"),
        "levels": rec.get("levels"),
    }
    idx["days"] = dict(sorted(days.items()))
    idx["updated_at"] = rec["at"]
    idx["version"] = 1
    _write_json_file(MARKET_INDEX_PATH, idx)
    info["index"] = True

    md_path = MARKET_DAILY_MD_DIR / f"{day}.md"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(compose_daily_md(rec, day), encoding="utf-8")
    info["md"] = str(md_path)
    return info


# ------------------------------------------------------------------ 主流程
def main():
    ap = argparse.ArgumentParser(description="盘中大盘分析 → 飞书推送")
    ap.add_argument("--slot", default="手动", help="时点 HH:MM（用于标题与状态）")
    ap.add_argument("--dry-run", action="store_true", help="只打印消息，不发送")
    ap.add_argument("--no-send", action="store_true", help="同 --dry-run")
    ap.add_argument("--force", action="store_true", help="跳过交易日校验（测试用）")
    ap.add_argument("--record-only", action="store_true", help="只写入知识库归档，不发送飞书")
    ap.add_argument("--record-dir", default=None, help="覆盖归档目录（测试用）")
    args = ap.parse_args()
    if args.record_dir:
        set_record_dir(args.record_dir)

    now = datetime.now()
    today_key = now.strftime(FMT)
    today_compact = now.strftime("%Y%m%d")

    # 1) 指数快照（必需）
    idx = fetch_index_quotes()
    sh = idx.get("sh000001")
    if not sh or not sh.get("time"):
        log("[intraday] 上证指数行情不可用，放弃推送")
        return 1
    data_date = sh["time"][:8]
    data_hm = sh["time"][8:12] or now.strftime("%H%M")

    # 2) 交易日门禁（9:45 行情源可能瞬时未刷新，10:00 后才把「行情陈旧」记为当日休市，
    #    避免数据延迟导致整天跳过；节假日 09:45 只会空跑一次）
    if not args.force and (now.weekday() >= 5 or data_date != today_compact):
        if now.weekday() < 5 and now.hour * 60 + now.minute >= 10 * 60:
            mark_skip(today_key)
        log(f"[intraday] 非交易日（行情日期 {data_date}），跳过推送")
        return 0

    # 3) 采集
    minute = fetch_minute("sh000001")
    mf = minute_features(minute)
    last_hm = mf.get("last_time") or now.strftime("%H%M")
    progress = max(0.05, trade_minutes(last_hm) / 240.0)

    d_sh = fetch_daily("sh000001", 30)
    d_sz = fetch_daily("sz399001", 30)
    closes = [x["close"] for x in d_sh if x["date"] < today_key]
    ma = {}
    if len(closes) >= 5:
        ma["ma5"] = sum(closes[-5:]) / 5
    if len(closes) >= 20:
        ma["ma20"] = sum(closes[-20:]) / 20

    today_yi = None
    sz = idx.get("sz399001")
    if sh.get("amount_wan") is not None and sz and sz.get("amount_wan") is not None:
        today_yi = (sh["amount_wan"] + sz["amount_wan"]) / 1e4
    avg5_yi = None
    sh_amt = {x["date"]: x["amount_wan"] for x in d_sh if x["date"] < today_key and x["amount_wan"]}
    sz_amt = {x["date"]: x["amount_wan"] for x in d_sz if x["date"] < today_key and x["amount_wan"]}
    common = sorted(set(sh_amt) & set(sz_amt))[-5:]
    if common:
        avg5_yi = sum((sh_amt[d] + sz_amt[d]) / 1e4 for d in common) / len(common)
    vol = {"today_yi": rd(today_yi, 1) if today_yi else None,
           "progress": progress,
           "pred_yi": rd(today_yi / progress, 1) if today_yi else None,
           "avg5_yi": rd(avg5_yi, 1) if avg5_yi else None,
           "ratio": rd(today_yi / progress / avg5_yi, 2) if (today_yi and avg5_yi) else None}

    boards = fetch_ths_boards()
    breadth = None
    if boards:
        up = sum(b["up"] for b in boards)
        down = sum(b["down"] for b in boards)
        if 3000 < up + down < 7000:
            breadth = {"up": up, "down": down, "complete": True, "src": "ths"}
    if breadth is None:
        breadth = sina_breadth()
        if breadth:
            breadth["src"] = "sina"

    pools = pool_stats(data_date)
    hd = holdings_summary()

    # 双创指数走势/量能 + 对应ETF放量
    duals = []
    for name, sym in DUAL_INDEXES:
        d = build_dual_index(name, sym, idx.get(sym), progress, today_key)
        if d:
            duals.append(d)
    etf_quotes = fetch_tx_quotes([s for _, syms in ETF_GROUPS for s in syms])
    etfs = []
    for _, syms in ETF_GROUPS:
        for sym in syms:
            e = build_etf_stats(sym, etf_quotes.get(sym), fetch_daily(sym, 30), progress, today_key)
            if e:
                etfs.append(e)
    dual_read_text = dual_read(duals, etfs)

    ctx = {
        "idx_names": {rec["name"]: rec for rec in idx.values()},
        "sh": sh, "cyb": idx.get("sz399006"),
        "minute": mf, "ma": ma, "volume": vol,
        "breadth": breadth, "pools": pools, "boards": boards,
        "holdings": hd, "data_date": data_date, "data_hm": data_hm,
        "show_hm": mf.get("last_time") or data_hm,
        "duals": duals, "etfs": etfs, "dual_read": dual_read_text,
    }
    verdict = build_verdict(ctx)
    text = compose_message(ctx, verdict, args)

    log(text)
    log(f"[intraday] 交易日 {data_date} slot={args.slot} "
        f"指数{len(idx)} 板块{len(boards)} 宽度{'有' if breadth else '无'} "
        f"涨停{pools.get('zt')}/跌停{pools.get('dt')} 双创{len(duals)} ETF{len(etfs)} "
        f"持仓{'有' if hd else '无'}")

    if args.record_only:
        info = save_record(build_record(ctx, verdict, args, text))
        log(f"[intraday] 已归档{args.slot}：{info['record']}"
            + ("（测试记录，不入索引）" if info.get("index") is False else ""))
        return 0

    if args.dry_run or args.no_send:
        log("[intraday] dry-run：未发送")
        return 0

    ok, msg = send_feishu(text)
    if ok:
        mark_pushed(today_key, args.slot)
        info = save_record(build_record(ctx, verdict, args, text))
        log(f"[intraday] 飞书推送成功（{args.slot}），已归档：{info['record']}"
            + ("（测试记录，不入索引）" if info.get("index") is False else ""))
        return 0
    log(f"[intraday] 飞书推送失败：{msg}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
