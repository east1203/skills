#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
持仓操作指引 & 验证复盘生成器（静态 HTML，可离线打开）

用法：
  py holdings_guide.py guide  [YYYY-MM-DD] [--refresh]   # 早间：生成持仓操作指引
  py holdings_guide.py verify [YYYY-MM-DD] [--refresh]   # 收盘后：用当日行情验证指引
  py holdings_guide.py index                              # 重建索引页

输出目录：C:\\Users\\dongyongkang\\OneDrive\\2. 学习\\ai_agent\\stock_platform\\报告\\持仓追踪\\
  ├── holdings.json                  # 持仓清单（可编辑，现14只）
  ├── 持仓操作指引_YYYY-MM-DD.html
  ├── 持仓验证复盘_YYYY-MM-DD.html
  ├── index.html                     # 每日报告索引
  └── data/
      ├── guide_YYYY-MM-DD.json      # 早间护栏（机器可读，verify 的输入；含 pm_digest 盘前消息汇总）
      └── verify_YYYY-MM-DD.json     # 晚间验证结果

盘前消息汇总（pm_digest，报告「二」）：
  热点事件（东财7×24/财联社）· 公告精选（异常/停复牌/增减持/异动）· 全球市场 ·
  连板梯队+涨停分布（东财池，同花顺兜底）· 机构席位与游资（龙虎榜席位）·
  股价新高（强势股池 nh=1）· 人气热榜（东财+同花顺）。guide --refresh 重建。
"""
import sys, json, re, time, statistics
from datetime import datetime, timedelta
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\持仓追踪")
DATA = BASE / "data"
# 隔夜深度数据：新路径 data/overnight_{date}.json 优先，兼容旧“盘前观察/overnight/{date}.json”
LEGACY_OV_DIR = BASE.parent / "A股盘前观察" / "overnight"
DATA.mkdir(parents=True, exist_ok=True)

S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                  "Referer": "https://gu.qq.com/"})

GUIDE_PREFIX = "持仓操作指引_"
VERIFY_PREFIX = "持仓验证复盘_"
GUIDE_HTML = BASE / "持仓操作指引.html"      # 单页常驻：每次原地更新
VERIFY_HTML = BASE / "持仓验证复盘.html"
JOURNAL_DIR = BASE / "journal"
JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
TASK_WIDGET = Path(__file__).resolve().parent.parent / "assets" / "report-task-refresh-widget.html"


def task_widget(meta):
    try:
        return TASK_WIDGET.read_text(encoding="utf-8").replace(
            "__TASK_REFRESH_META__", json.dumps(meta, ensure_ascii=False))
    except Exception as e:
        print("[widget] fail", e)
        return ""

DEFAULT_HOLDINGS = [
    {"code": "600346", "name": "恒力石化", "sector": "石化化工"},
    {"code": "300596", "name": "利安隆", "sector": "石化化工"},
    {"code": "600150", "name": "中国船舶", "sector": "高端制造"},
    {"code": "000887", "name": "中鼎股份", "sector": "汽车零部件"},
    {"code": "600699", "name": "均胜电子", "sector": "汽车零部件"},
    {"code": "01810", "name": "小米集团-W", "sector": "智能硬件", "hk": True},
    {"code": "002415", "name": "海康威视", "sector": "智能硬件"},
    {"code": "000938", "name": "紫光股份", "sector": "算力服务器"},
    {"code": "000977", "name": "浪潮信息", "sector": "算力服务器"},
    {"code": "300378", "name": "鼎捷数智", "sector": "工业软件"},
    {"code": "300223", "name": "君正股份", "sector": "半导体"},
    {"code": "301536", "name": "星宸科技", "sector": "半导体"},
    {"code": "300012", "name": "华测检测", "sector": "检测服务"},
    {"code": "300502", "name": "新易盛", "sector": "光模块/CPO"},
]

ACTION_META = {
    "reduce": ("减仓", "tag reduce"),
    "trim": ("反弹减", "tag trim"),
    "hold": ("持有", "tag hold"),
    "watch": ("观察", "tag watch"),
}


# ---------------------------------------------------------------- utils
def sym(code):
    code = str(code).replace(".HK", "")
    if code.startswith("hk"):
        return code
    if len(code) == 5:
        return "hk" + code
    if code.startswith(("6", "9")):
        return "sh" + code
    return "sz" + code


def num(f, i):
    try:
        x = f[i].strip()
        return float(x) if x not in ("", "-") else None
    except Exception:
        return None


def fmt_qtime(qt):
    if qt and re.match(r"^\d{14}$", qt):
        return f"{qt[0:4]}-{qt[4:6]}-{qt[6:8]} {qt[8:10]}:{qt[10:12]}"
    return qt or ""


def fetch_quotes(symbols):
    out = {}
    for i in range(0, len(symbols), 40):
        url = "https://qt.gtimg.cn/q=" + ",".join(symbols[i:i + 40])
        r = None
        for _ in range(2):
            try:
                r = S.get(url, timeout=15)
                r.encoding = "gbk"
                break
            except Exception:
                time.sleep(0.3)
        if r is None:
            # 系统代理不可用时直连兜底
            try:
                r = S.get(url, timeout=15, proxies={"http": None, "https": None})
                r.encoding = "gbk"
            except Exception:
                r = None
        if r is None:
            continue
        for line in r.text.strip().split("\n"):
            if '="' not in line:
                continue
            key = line.split("=")[0].replace("v_", "").strip()
            out[key] = line.split('="', 1)[1].rstrip('";').split("~")
    return out


def parse_quote(f):
    if not f or len(f) < 50:
        return None
    return {
        "name": f[1], "price": num(f, 3), "prev_close": num(f, 4), "open": num(f, 5),
        "high": num(f, 33), "low": num(f, 34), "amount": num(f, 37),
        "turn": num(f, 38), "pe": num(f, 39), "amplitude": num(f, 43),
        "fmcap": num(f, 44), "mcap": num(f, 45), "pb": num(f, 46),
        "volratio": num(f, 49), "chg": num(f, 32), "qtime": fmt_qtime(f[30] if len(f) > 30 else ""),
    }


def fetch_kline_em(s, limit=260):
    """东方财富日K备用源（前复权）。s 形如 sh600346 / sz002493 / hk01810。"""
    if s.startswith("sh"):
        secid = "1." + s[2:]
    elif s.startswith("sz"):
        secid = "0." + s[2:]
    elif s.startswith("hk"):
        secid = "116." + s[2:]
    else:
        return []
    beg = (datetime.now() - timedelta(days=max(400, limit * 2))).strftime("%Y%m%d")
    params = {
        "secid": secid, "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57",
        "klt": "101", "fqt": "1", "beg": beg, "end": "20500101", "lmt": str(limit),
    }
    try:
        # 本机系统代理会断开东财连接，备用源必须直连
        d = S.get("https://push2his.eastmoney.com/api/qt/stock/kline/get",
                  params=params, timeout=20,
                  proxies={"http": None, "https": None}).json()
        kl = (d.get("data") or {}).get("klines") or []
        out = []
        for x in kl:
            a = x.split(",")
            try:
                out.append({"date": a[0], "open": float(a[1]), "close": float(a[2]),
                            "high": float(a[3]), "low": float(a[4]), "vol": float(a[5])})
            except Exception:
                continue
        return out[-limit:] if out else []
    except Exception:
        return []


def fetch_kline_sina(s, limit=260):
    """新浪日K备用源（仅 A 股；前复权由 sina 自行处理为不复权，仅作兜底）。"""
    if not s.startswith(("sh", "sz")):
        return []
    u = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
         f"CN_MarketData.getKLineData?symbol={s}&scale=240&ma=no&datalen={limit}")
    try:
        rows = S.get(u, timeout=20, proxies={"http": None, "https": None}).json()
        out = []
        for r in rows or []:
            try:
                out.append({"date": r["day"], "open": float(r["open"]), "close": float(r["close"]),
                            "high": float(r["high"]), "low": float(r["low"]), "vol": float(r["volume"])})
            except Exception:
                continue
        return out[-limit:]
    except Exception:
        return []


def fetch_kline_symbol(s, limit=260):
    # web.ifzq 常被腾讯 WAF 拦截（501），优先用同源的 ifzq 直连域名
    hosts = [
        f"https://ifzq.gtimg.cn/appstock/app/fqkline/get?param={s},day,,,{limit},qfq",
        f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={s},day,,,{limit},qfq",
    ]
    for u in hosts:
        for attempt in range(3):
            try:
                kw = {"proxies": {"http": None, "https": None}} if attempt else {}
                d = S.get(u, timeout=20, **kw).json().get("data", {}).get(s, {})
                rows = d.get("qfqday") or d.get("day") or []
                out = []
                for r in rows:
                    try:
                        out.append({"date": r[0], "open": float(r[1]), "close": float(r[2]),
                                    "high": float(r[3]), "low": float(r[4]), "vol": float(r[5])})
                    except Exception:
                        continue
                if out:
                    return out
            except Exception:
                pass
            time.sleep(0.3)
    # 腾讯被 WAF 限流时切东财 / 新浪
    for _ in range(2):
        out = fetch_kline_em(s, limit)
        if out:
            return out
        time.sleep(0.3)
    return fetch_kline_sina(s, limit)


def ma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def rsi(vals, n=14):
    if len(vals) < n + 1:
        return None
    g = l = 0.0
    for i in range(len(vals) - n, len(vals)):
        ch = vals[i] - vals[i - 1]
        g += max(ch, 0)
        l += max(-ch, 0)
    return 100.0 if l == 0 else 100 - 100 / (1 + (g / n) / (l / n))


def kdj(rows, n=9):
    K = D = 50.0
    out = None
    for i in range(n - 1, len(rows)):
        hh = max(r["high"] for r in rows[i + 1 - n:i + 1])
        ll = min(r["low"] for r in rows[i + 1 - n:i + 1])
        rsv = 50 if hh == ll else (rows[i]["close"] - ll) / (hh - ll) * 100
        K = (K * 2 + rsv) / 3
        D = (D * 2 + K) / 3
        out = (K, D, 3 * K - 2 * D)
    return out


def indicators(rows):
    c = [r["close"] for r in rows]
    h = [r["high"] for r in rows]
    l = [r["low"] for r in rows]
    v = [r["vol"] for r in rows]
    if len(c) < 30:
        return {}
    mas = {p: ma(c, p) for p in (5, 10, 20, 60)}

    def ema_series(vals, n):
        a = 2 / (n + 1)
        x = vals[0]
        out = []
        for val in vals:
            x = val * a + x * (1 - a)
            out.append(x)
        return out

    e12, e26 = ema_series(c, 12), ema_series(c, 26)
    dif = [a - b for a, b in zip(e12, e26)]
    dea = ema_series(dif, 9)
    hist = (dif[-1] - dea[-1]) * 2
    r = rsi(c)
    kd = kdj(rows)
    mid = mas[20]
    std = statistics.pstdev(c[-20:]) if len(c) >= 20 else 0

    def ret(days):
        return round((c[-1] / c[-1 - days] - 1) * 100, 2) if len(c) > days else None

    return {
        "price": c[-1], "ma5": mas[5], "ma10": mas[10], "ma20": mas[20], "ma60": mas[60],
        "r5": ret(5), "r20": ret(20), "r60": ret(60),
        "rsi14": round(r, 1) if r is not None else None,
        "kdj": [round(x, 1) for x in kd] if kd else None,
        "macd": {"dif": round(dif[-1], 3), "dea": round(dea[-1], 3), "hist": round(hist, 3)},
        "boll": {"mid": mid, "up": mid + 2 * std, "low": mid - 2 * std},
        "high20": max(h[-20:]), "low20": min(l[-20:]), "high60": max(h[-60:]), "low60": min(l[-60:]),
        "vol_ratio20": round(v[-1] / (sum(v[-20:]) / 20), 2) if len(v) >= 20 else None,
    }


GLOBAL_GROUPS = {
    "道琼斯": "美股", "纳斯达克": "美股", "标普500": "美股", "费城半导体": "美股", "中概金龙": "美股",
    "恒生指数": "亚太", "日经225": "亚太", "英国富时100": "欧洲",
    "纽约黄金": "商品", "纽约白银": "商品", "布伦特原油": "商品",
    "A50期货": "期指汇率", "美元指数": "期指汇率",
}


def fetch_global():
    """隔夜外盘：新浪为主（美股/费半/中概/日经/富时/商品/A50/美元）+ 腾讯恒指。

    返回 [{name, price, pct, group}]；接口返回空值/失败时自动跳过。
    """
    out = []

    def add(name, price, pct):
        try:
            price, pct = float(price), float(pct)
        except Exception:
            return
        out.append({"name": name, "price": round(price, 2), "pct": round(pct, 2),
                    "group": GLOBAL_GROUPS.get(name, "其他")})

    def gb_fmt(a):   # gb_*: [名称, 最新价, 涨跌幅%, 时间, ...]
        return (a[1], a[2]) if len(a) >= 3 else None

    def int_fmt(a):  # int_*: [名称, 点位, 涨跌额, 涨跌幅%]
        return (a[1], a[3]) if len(a) >= 4 else None

    def hf_fmt(a):   # hf_*: [最新价, 买价, 卖价, 最高, 最低, 时间, 昨收, 开盘, ...]
        if len(a) >= 8:
            try:
                prev = float(a[7])
                if prev > 0:
                    return (a[0], (float(a[0]) / prev - 1) * 100)
            except Exception:
                return None
        return None

    sina = [("gb_dji", "道琼斯", "gb"), ("gb_ixic", "纳斯达克", "gb"),
            ("gb_$inx", "标普500", "gb"), ("gb_sox", "费城半导体", "gb"),
            ("gb_$hxc", "中概金龙", "gb"),
            ("int_nikkei", "日经225", "int"), ("int_ftse", "英国富时100", "int"),
            ("hf_GC", "纽约黄金", "hf"), ("hf_SI", "纽约白银", "hf"),
            ("hf_OIL", "布伦特原油", "hf"), ("hf_CHA50CFD", "A50期货", "hf")]
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
    try:
        r = S.get("https://hq.sinajs.cn/list=" + ",".join(c for c, _, _ in sina),
                  headers={"User-Agent": ua, "Referer": "https://finance.sina.com.cn/"},
                  timeout=10, proxies={"http": None, "https": None})
        r.encoding = "gbk"
        txt = r.text
        fmt = {"gb": gb_fmt, "int": int_fmt, "hf": hf_fmt}
        for code, name, kind in sina:
            m = re.search(r'hq_str_' + re.escape(code) + r'="([^"]*)"', txt)
            if not m or not m.group(1):
                continue
            v = fmt[kind](m.group(1).split(","))
            if v:
                add(name, v[0], v[1])
    except Exception:
        pass
    # 美元指数（新浪 DINIW：[时间, 买, 卖, 昨收, ..., 最新价]）
    try:
        r = S.get("https://hq.sinajs.cn/list=DINIW",
                  headers={"User-Agent": ua, "Referer": "https://finance.sina.com.cn/"},
                  timeout=8, proxies={"http": None, "https": None})
        r.encoding = "gbk"
        m = re.search(r'hq_str_DINIW="([^"]*)"', r.text)
        if m:
            a = m.group(1).split(",")
            add("美元指数", a[8], (float(a[8]) / float(a[3]) - 1) * 100)
    except Exception:
        pass
    # 恒指（腾讯）
    try:
        r = S.get("https://qt.gtimg.cn/q=hkHSI", timeout=8)
        a = r.content.decode("gbk", "ignore").split('"')[1].split("~")
        add("恒生指数", a[3], (float(a[3]) / float(a[4]) - 1) * 100)
    except Exception:
        pass
    return out


# ---------------------------------------------------------------- premarket context (merged from /premarket)
def load_overnight_ctx(target):
    """读取隔夜深度数据：新 data/overnight_{date}.json 优先，旧 盘前观察/overnight/{date}.json 兜底。"""
    for fp in (DATA / f"overnight_{target}.json", LEGACY_OV_DIR / f"{target}.json"):
        if fp.exists():
            d = jload(fp)
            if isinstance(d, dict):
                return d
    return None


def _ov_tone(ov, fallback):
    """外盘基调：ov.global 优先；缺失时用 fetch_global() 的涨跌幅兜底。"""
    g = (ov or {}).get("global", {}) or {}
    us = g.get("us", {}) or {}
    cmd = g.get("commodities", {}) or {}
    hk = g.get("hk", {}) or {}
    tone = {"sox": us.get("sox"), "nasdaq": us.get("nasdaq"), "china_dragon": us.get("china_dragon"),
            "gold": cmd.get("gold"), "brent": cmd.get("brent"), "hsi": hk.get("hsi")}
    if all(v is None for v in tone.values()) and fallback:
        m = {x.get("name"): x.get("pct") for x in fallback}
        tone["nasdaq"] = m.get("纳斯达克")
        tone["sox"] = m.get("费城半导体")
        tone["china_dragon"] = m.get("中概金龙")
        tone["gold"] = m.get("纽约黄金")
        tone["brent"] = m.get("布伦特原油")
        tone["hsi"] = m.get("恒生指数")
    return tone


def gap_model_ctx(ov, fallback):
    """开盘情景（高开/平开/低开概率 + bias + 应对）。"""
    g = (ov or {}).get("global", {}) or {}
    us = g.get("us", {}) or {}
    cmd = g.get("commodities", {}) or {}
    hk = g.get("hk", {}) or {}
    if us or cmd or hk:
        z = (0.30 * us.get("nasdaq", 0) + 0.15 * us.get("sp500", 0) + 0.10 * us.get("dow", 0)
             + 0.15 * hk.get("hsi", 0) + 0.10 * us.get("china_dragon", 0)
             + 0.15 * us.get("sox", 0) - 0.05 * cmd.get("brent", 0))
    else:
        m = {x.get("name"): (x.get("pct") or 0) for x in (fallback or [])}
        z = (0.30 * m.get("纳斯达克", 0) + 0.15 * m.get("标普500", 0)
             + 0.10 * m.get("道琼斯", 0) + 0.15 * m.get("恒生指数", 0)
             + 0.15 * m.get("费城半导体", 0))
    up = max(0.12, min(0.55, 0.33 + z * 0.07))
    dn = max(0.12, min(0.55, 0.33 - z * 0.07))
    flat = max(0.15, 1 - up - dn)
    tot = up + flat + dn
    up, flat, dn = up / tot, flat / tot, dn / tot
    tone = "偏暖" if z > 0.3 else ("偏冷" if z < -0.3 else "分化")
    note = ("外盘偏暖，高开不追、等承接；半导体高开不追高。"
            if z > 0.3 else
            ("外盘偏冷，低开看支撑与承接；半导体低开不抄底、等止跌。"
             if z < -0.3 else
             "外盘分化，按自身量能做；高开不追、低开不慌。"))
    return {"up": round(up * 100), "flat": round(flat * 100), "down": round(dn * 100),
            "bias": round(z, 2), "gap": round(z * 0.5, 2), "tone": tone, "note": note}


def ov_impact(sector, tone):
    """按持仓行业给出隔夜外盘影响一句话。"""
    s = sector or ""

    def fv(x):
        return f"{x:+.1f}%" if isinstance(x, (int, float)) else "—"

    if any(k in s for k in ("半导体", "算力", "服务器", "光模块", "CPO", "智能硬件",
                            "工业软件", "通信", "消费电子")):
        sox, nas = tone.get("sox"), tone.get("nasdaq")
        parts = []
        if isinstance(sox, (int, float)):
            parts.append(f"费半{fv(sox)}")
        if isinstance(nas, (int, float)):
            parts.append(f"纳指{fv(nas)}")
        ref = sox if isinstance(sox, (int, float)) else nas
        if isinstance(ref, (int, float)):
            if ref >= 1:
                tail = "情绪修复；高开不追、等承接"
            elif ref <= -1:
                tail = "低开承压、不抄底，等止跌"
            else:
                tail = "中性；以A股自身量能为主"
            return "、".join(parts) + "，" + tail
        return "外盘数据待补充；以A股自身量能为主"
    if any(k in s for k in ("汽车", "机器人", "智能驾驶")):
        nas = tone.get("nasdaq")
        return ("纳指" + fv(nas) + "，风险偏好主导；特斯拉/机器人链看情绪，高开不追"
                if isinstance(nas, (int, float)) else "外盘数据待补充")
    if any(k in s for k in ("黄金", "有色", "贵金属")):
        g = tone.get("gold")
        return f"黄金{fv(g)}，" + ("情绪偏暖但不追高" if isinstance(g, (int, float)) and g > 0 else "不追多")
    if any(k in s for k in ("油", "煤", "航运")):
        b = tone.get("brent")
        return f"布伦特{fv(b)}，" + ("波动加大，回避追涨" if isinstance(b, (int, float)) and abs(b) > 2 else "波动收敛，等方向")
    if any(k in s for k in ("证券", "保险", "银行")):
        return "政策/流动性主导，关注承接"
    if any(k in s for k in ("传媒", "软件", "互联网")):
        c = tone.get("china_dragon")
        return "中概金龙" + fv(c) + ("，AI应用/传媒有惯性" if isinstance(c, (int, float)) and c > 0 else "，等回调")
    return ""


def attach_premarket(d, target):
    """把盘前外盘/情景/事件/风险/深度传导挂到 guide 数据上（合并自原 /premarket）。"""
    try:
        ov_live = fetch_global()
    except Exception:
        ov_live = []
    stored = (d.get("market") or {}).get("overnight") or []
    overnight = ov_live or stored
    d.setdefault("market", {})["overnight"] = overnight
    ov = load_overnight_ctx(target)
    tone = _ov_tone(ov, overnight)
    gap = gap_model_ctx(ov, overnight)
    for s in d.get("stocks", []):
        im = ov_impact(s.get("sector", ""), tone)
        if im:
            s["ov_impact"] = im  # 每次用最新外盘重算（覆盖旧的占位/陈旧值）
    deep = (ov or {}).get("deep", {}) or {}
    d["premarket"] = {
        "ov_available": bool(ov),
        "tone": tone,
        "gap": gap,
        "global_summary": (ov or {}).get("global_summary", ""),
        "readthrough": ((ov or {}).get("global", {}) or {}).get("readthrough", ""),
        "policy": (ov or {}).get("policy", [])[:5],
        "geopolitics": (ov or {}).get("geopolitics", [])[:4],
        "calendar": (ov or {}).get("calendar", []),
        "risks": (ov or {}).get("risks", []),
        "deep_summary": deep.get("summary", ""),
        "treasuries": deep.get("treasuries", {}),
        "asset_impact": deep.get("asset_impact", []),
        "a_share_map": deep.get("a_share_map", []),
    }
    return d


def jload(fp):
    try:
        return json.loads(Path(fp).read_text(encoding="utf-8"))
    except Exception:
        return None


def jsave(fp, obj):
    Path(fp).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def f2(x):
    return f"{x:,.2f}" if isinstance(x, (int, float)) else "—"


def fpct(x):
    return f"{x:+.2f}%" if isinstance(x, (int, float)) else "—"


def cls(x):
    if not isinstance(x, (int, float)):
        return "muted"
    return "up" if x > 0 else ("down" if x < 0 else "muted")


def load_holdings():
    fp = BASE / "holdings.json"
    if not fp.exists():
        jsave(fp, DEFAULT_HOLDINGS)
        return DEFAULT_HOLDINGS
    data = jload(fp)
    return data if isinstance(data, list) and data else DEFAULT_HOLDINGS


# ---------------------------------------------------------------- signals
def build_exec(action, support, pressure, stop, trim):
    if action == "reduce":
        return f"反弹 {trim:.2f} 附近减 1/3–1/2；{support:.2f} 支撑；跌破 {stop:.2f} 止损；不低吸"
    if action == "trim":
        return f"反弹 {trim:.2f} 附近减 1/3；{support:.2f} 支撑；跌破 {stop:.2f} 止损"
    if action == "hold":
        return f"持有；回踩 {support:.2f} 可低吸；{pressure:.2f} 压力；跌破 {stop:.2f} 止损"
    return f"观察；{support:.2f} 支撑、{pressure:.2f} 压力；跌破 {stop:.2f} 止损，不抄底"


def action_and_levels(price, ind):
    ma20, ma60 = ind.get("ma20"), ind.get("ma60")
    rsi14 = ind.get("rsi14")
    J = ind["kdj"][2] if ind.get("kdj") else None
    r20 = ind.get("r20") or 0
    below20 = bool(ma20 and price < ma20)
    below60 = bool(ma60 and price < ma60)

    s_cands = [x for x in (ma20, ma60, ind.get("low20"), (ind.get("boll") or {}).get("low"))
               if x and x < price * 0.999]
    support = max(s_cands) if s_cands else (ind.get("low20") or price * 0.95)
    p_cands = [x for x in (ma20, ma60, ind.get("high20"), (ind.get("boll") or {}).get("up"))
               if x and x > price * 1.001]
    pressure = min(p_cands) if p_cands else (ind.get("high20") or price * 1.05)
    stop = round(support * 0.985, 2)

    overbought = (rsi14 is not None and rsi14 >= 70) or (J is not None and J >= 90)
    oversold = (rsi14 is not None and rsi14 <= 30) or (J is not None and J <= 10)
    near20 = bool(ma20 and abs(price / ma20 - 1) < 0.01)

    if below20 and below60 and r20 <= -12 and not (J is not None and J <= 10):
        action, reason = "reduce", "均线空头、20日跌幅大，反弹是减仓机会"
    elif overbought:
        action, reason = "trim", "RSI/KDJ 超买，逢高减仓"
    elif below60 and r20 <= -8:
        action, reason = "trim", "位于 MA60 下方且 20 日走弱，反弹减仓"
    elif near20 and r20 > -8:
        action, reason = "hold", "MA20 附近震荡，持有观察"
    elif ma20 and price >= ma20 and r20 > 0:
        action, reason = "hold", "站上 MA20 且 20 日为正，持有"
    elif oversold:
        action, reason = "watch", "超跌，等待企稳，不抄底"
    elif below20:
        action, reason = "watch", "位于 MA20 下方，观察"
    else:
        action, reason = "hold", "均线结构中性，持有"

    # 反弹减触发价封顶在现价 +3%，保证每日可执行（避免卖点定在遥远的前高）
    trim = round(min(pressure, price * 1.03), 2)

    return {
        "action": action, "action_label": ACTION_META[action][0], "reason": reason,
        "support": round(support, 2), "pressure": round(pressure, 2),
        "stop": stop, "trim": trim,
        "exec": build_exec(action, support, pressure, stop, trim),
    }


# ---------------------------------------------------------------- build guide
def default_guide_date():
    now = datetime.now()
    d = now.date()
    if now.weekday() < 5 and now.hour < 15:
        return d
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def default_verify_date():
    now = datetime.now()
    d = now.date()
    if now.weekday() < 5 and now.hour >= 15:
        return d
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


# ---------------------------------------------------------------- auto events
# 公司公告/行业消息/隔夜快讯的自动兜底：只填空字段，不覆盖人工编辑。
# 目的：避免脚本先跑、Claude 忘写 company_events/sector_events 时页面静默留白。
ANN_KW = ("减持", "增持", "回购", "定增", "非公开发行", "向特定对象发行", "可转债",
          "可转换公司债", "中标", "重大合同", "签订", "业绩预告", "业绩快报",
          "业绩预增", "停牌", "复牌", "解禁", "限售", "诉讼", "仲裁", "处罚",
          "立案", "问询", "股东大会", "分红", "权益分派", "股权激励", "收购",
          "重大资产", "对外投资", "投产", "停产", "复产", "澄清", "异常波动",
          "风险提示", "经营情况", "增资", "关联交易", "募集资金", "股东会",
          "业绩说明会", "会议材料")
ANN_SKIP = ("投资者关系活动记录", "独立董事", "征求意见", "监事会", "公告编号",
            "摘要", "英文版", "审计报告", "内部控制", "法律意见书",
            "前十大股东", "前十名股东", "前十名无限售", "持股情况")
ANN_NOISE = ("指数", "大盘", "收跌", "收涨", "跌超", "涨超", "跳水", "大跌", "大涨",
             "涨停", "跌停", "涨逾", "跌逾")
POLICY_KW = ("政策", "印发", "发布", "会议", "规划", "通知", "补贴", "关税", "标准",
             "指导意见", "方案", "试点", "支持", "监管", "数据")

SECTOR_KW = {
    "石化化工": ("石化", "炼化", "化工", "PX", "PTA", "涤纶", "乙烯", "丙烯",
                 "原油", "成品油", "化纤", "聚氨酯", "油价"),
    "高端制造": ("造船", "船舶", "海工", "高端装备", "机械工业", "装备制造"),
    "汽车零部件": ("汽车", "整车", "零部件", "智能驾驶", "自动驾驶", "新能源车",
                   "汽配", "人形机器人", "机器人"),
    "智能硬件": ("消费电子", "可穿戴", "AI眼镜", "智能手机", "安防", "智能硬件"),
    "算力服务器": ("算力", "服务器", "数据中心", "IDC", "英伟达", "GPU", "H200",
                   "B200", "液冷", "交换机", "AI芯片"),
    "工业软件": ("工业软件", "ERP", "MES", "数字化转型", "智能制造", "工业互联网"),
    "半导体": ("半导体", "芯片", "晶圆", "光刻", "存储", "封测", "国产替代", "集成电路"),
    "检测服务": ("检测", "认证", "检验", "TIC", "计量"),
    "光模块/CPO": ("光模块", "CPO", "光通信", "800G", "1.6T", "硅光", "光纤", "光缆"),
}


def _strip_tags(t):
    return re.sub(r"<[^>]+>", "", t or "").strip()


# ---------------------------------------------------------------- 事件分类与短期催化
# (类别, 关键词, 方向, 强度, 窗口, 催化逻辑)
EVENT_RULES = [
    ("收购重组", ("收购", "并购", "重大资产", "重组", "吸收合并", "资产注入", "要约收购"),
     "偏利好", "强", "1-3日", "重组/并购为事件驱动，披露或复牌后短线活跃；重点看标的估值、是否摊薄与业绩承诺"),
    ("回购增持", ("回购", "增持", "员工持股", "股份回购", "回购注销"),
     "偏利好", "中", "1-2周", "回购/增持释放信心、托底股价，注销式回购更强；关注金额与实施进度"),
    ("减持", ("减持", "清仓", "协议转让", "询价转让"),
     "利空", "中", "1-2周", "减持/转让增加供给，短期压制；关注比例、价格与是否高位"),
    ("融资发债", ("定增", "非公开发行", "向特定对象发行", "配股", "增发", "可转债", "可转换公司债",
                "公司债", "中期票据", "超短融", "发债", "募集资金", "增资扩股"),
     "偏利空", "弱-中", "1-2周", "再融资/发债摊薄或增财务费用，短期中性偏空；若募投扩产/并购可转中性"),
    ("管理层变动", ("董事长", "总经理", "总裁", "财务总监", "财务负责人", "董事会秘书", "辞职", "辞任",
                "聘任", "换届", "实际控制人", "控制权变更", "实控人"),
     "偏利空", "中", "1-2周", "核心管理层/实控人变动增加不确定性；控制权变更偏事件驱动，需看新股东背景"),
    ("业绩预告", ("业绩预告", "业绩快报", "预增", "预减", "扭亏", "预亏", "预盈", "业绩说明会"),
     "分向", "强", "1-3日", "业绩超预期/预增偏利好，预减/预亏偏空；关注是否已被股价提前反映"),
    ("新产品技术", ("新产品", "新技术", "新机型", "发布", "上市", "量产", "首发", "投产", "研发",
                "专利", "认证", "中标", "重大合同", "签订", "订单", "获得"),
     "偏利好", "中-强", "1-3日", "新品/量产/订单是业绩预期催化，中标与大单对短期业绩弹性更直接；关注金额占比"),
    ("解禁", ("解禁", "限售股上市流通", "限售解禁"),
     "偏利空", "中", "1-2周", "解禁增加流通盘，短期承压；关注解禁比例与股东减持意愿"),
    ("监管风险", ("立案", "处罚", "问询", "诉讼", "仲裁", "违规", "风险提示", "停牌核查",
               "警示函", "监管函"),
     "利空", "强", "1-3日", "监管/诉讼/核查偏空，易引发短期抛压；复牌方向取决于事项性质"),
    ("分红激励", ("分红", "权益分派", "股权激励", "限制性股票", "期权激励"),
     "偏利好", "弱-中", "当日-1周", "分红/激励偏正面，但短期股价弹性有限"),
    ("停复牌", ("停牌", "复牌"),
     "中性", "中", "1-3日", "停复牌为事件窗口，复牌后看事项落地与补跌/补涨"),
]


def classify_event(text):
    """按公告/消息标题判定事件类别与短期催化（方向/强度/窗口/逻辑）。"""
    t = text or ""
    if any(k in t for k in ("前十大股东", "前十名股东", "前十名无限售", "持股情况", "持有人")):
        return {"category": "其他", "dir": "中性", "strength": "弱", "window": "当日",
                "logic": "常规持股/股东披露，非催化事件"}
    for cat, kws, direction, strength, window, logic in EVENT_RULES:
        if any(k in t for k in kws):
            if cat == "业绩预告":
                if any(k in t for k in ("预增", "扭亏", "预盈", "增长", "超预期")):
                    direction = "利好"
                elif any(k in t for k in ("预减", "预亏", "亏损", "下降", "下滑")):
                    direction = "利空"
                else:
                    direction = "中性"
            return {"category": cat, "dir": direction, "strength": strength,
                    "window": window, "logic": logic}
    return {"category": "其他", "dir": "中性", "strength": "弱", "window": "当日",
            "logic": "常规事项，短期催化有限"}


def _ev_cls(e):
    """事件催化字段：已有 category 则沿用，否则按标题分类。"""
    if e.get("category") and e.get("dir"):
        return e
    c = classify_event(e.get("text", ""))
    out = dict(e)
    out.update(c)
    return out


def _dir_cls(d):
    if d in ("利好", "偏利好"):
        return "up"
    if d in ("利空", "偏利空"):
        return "down"
    return "muted"


def _strength_rank(s):
    return {"强": 5, "中-强": 4, "强-中": 4, "中": 3, "中-弱": 2, "弱-中": 2, "弱": 1}.get(s, 0)


def _sector_covered(sec, covered):
    """行业覆盖判定：允许 "高端制造（船舶）" 覆盖 "高端制造" 这类人工写法。"""
    return any(c and sec and (sec == c or sec in c or c in sec) for c in covered)


def _norm_title(t):
    t = _strip_tags(t)
    t = re.sub(r"[（(][^）)]{0,12}[）)]", "", t)
    t = t.replace("关于", "").replace("的公告", "").replace("公告", "")
    return re.sub(r"\s+", "", t)


def _substantive(title):
    if any(k in title for k in ANN_SKIP):
        return False
    return any(k in title for k in ANN_KW)


def _cninfo_announcements(code, page_size=40):
    code = str(code)
    if code.startswith("6"):
        org_id = f"gssh0{code}"
    elif code.startswith(("8", "4")):
        org_id = f"gsbj0{code}"
    else:
        org_id = f"gssz0{code}"
    payload = {
        "stock": f"{code},{org_id}", "tabName": "fulltext", "pageSize": str(page_size),
        "pageNum": "1", "column": "", "category": "", "plate": "", "seDate": "",
        "searchkey": "", "secid": "", "sortName": "", "sortType": "", "isHLtitle": "true",
    }
    headers = {"User-Agent": S.headers.get("User-Agent"),
               "Content-Type": "application/x-www-form-urlencoded",
               "Referer": "https://www.cninfo.com.cn/new/disclosure",
               "Origin": "https://www.cninfo.com.cn"}
    r = S.post("https://www.cninfo.com.cn/new/hisAnnouncement/query", data=payload,
               headers=headers, timeout=12)
    out = []
    for it in r.json().get("announcements") or []:
        ts = it.get("announcementTime")
        if isinstance(ts, (int, float)):
            dt = datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d")
        else:
            dt = str(ts)[:10] if ts else ""
        adj = it.get("adjunctUrl") or ""
        url = f"https://static.cninfo.com.cn/{adj.lstrip('/')}" if adj else ""
        out.append({"title": _strip_tags(it.get("announcementTitle", "")), "date": dt,
                    "url": url, "announcement_id": it.get("announcementId")})
    return out


def auto_company_events(target, holdings):
    """近 5 个自然日（覆盖周末）巨潮实质公告，每家公司最多 2 条。"""
    try:
        tdate = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        tdate = datetime.now().date()
    lo, hi = (tdate - timedelta(days=4)).isoformat(), tdate.isoformat()
    events, seen = [], set()
    for h in holdings:
        if h.get("hk") or str(h.get("code", "")).startswith("01810"):
            continue  # 港股不在巨潮，由人工补（港交所披露）
        try:
            rows = _cninfo_announcements(h["code"])
        except Exception as e:
            print(f"[events] {h.get('name')} 公告获取失败：{e}")
            time.sleep(0.15)
            continue
        picks = sorted((r for r in rows if lo <= r["date"] <= hi and _substantive(r["title"])),
                       key=lambda r: r["date"], reverse=True)
        n = 0
        for r in picks:
            key = (str(h["code"]), _norm_title(r["title"]))
            if key in seen:
                continue
            seen.add(key)
            ev = {"name": h.get("name", ""), "code": str(h.get("code", "")),
                  "kind": "公告", "text": r["title"], "date": r["date"],
                  "source": "巨潮资讯", "url": r.get("url") or ""}
            ev.update(classify_event(r["title"]))
            events.append(ev)
            n += 1
            if n >= 3:
                break
        time.sleep(0.12)
    return events


_FAST_NEWS_CACHE = {"ts": 0.0, "rows": None}


def _fetch_fast_news():
    """东财 7x24 + 财联社电报，按标题去重。返回 [{title,summary,source,url,time}]。"""
    rows = []
    try:
        import uuid
        r = S.get("https://np-weblist.eastmoney.com/comm/web/getFastNewsList",
                  params={"client": "web", "biz": "web_724", "fastColumn": "102",
                          "sortEnd": "", "pageSize": "80", "req_trace": str(uuid.uuid4())},
                  headers={"User-Agent": S.headers.get("User-Agent"),
                           "Referer": "https://kuaixun.eastmoney.com/"}, timeout=10)
        for it in (r.json().get("data") or {}).get("fastNewsList") or []:
            t = _strip_tags(it.get("title") or it.get("digest") or "")
            if t:
                code = str(it.get("code") or "")
                url = f"https://finance.eastmoney.com/a/{code}.html" if code else ""
                rows.append({"title": t, "summary": _strip_tags(it.get("summary") or it.get("digest") or "")[:200],
                             "source": "东财7x24", "url": url,
                             "time": str(it.get("showTime") or it.get("date") or "")[:16]})
    except Exception as e:
        print(f"[events] 东财快讯获取失败：{e}")
    try:
        import hashlib, urllib.parse
        params = {"app": "CailianpressWeb", "category": "", "last_time": str(int(time.time())),
                  "os": "web", "refresh_type": "1", "rn": "100", "sv": "7.7.5"}
        q = urllib.parse.urlencode(sorted(params.items()))
        params["sign"] = hashlib.md5(hashlib.sha1(q.encode()).hexdigest().encode()).hexdigest()
        r = S.get("https://www.cls.cn/v1/roll/get_roll_list", params=params,
                  headers={"User-Agent": S.headers.get("User-Agent"),
                           "Referer": "https://www.cls.cn/"}, timeout=10)
        for it in (r.json().get("data") or {}).get("roll_data") or []:
            t = _strip_tags(it.get("title") or it.get("brief") or "")
            if t:
                url = it.get("shareurl") or (f"https://www.cls.cn/detail/{it.get('id')}" if it.get("id") else "")
                ct = it.get("ctime")
                try:
                    tm = time.strftime("%m-%d %H:%M", time.localtime(int(ct))) if ct else ""
                except Exception:
                    tm = ""
                rows.append({"title": t, "summary": _strip_tags(it.get("brief") or it.get("content") or "")[:200],
                             "source": "财联社", "url": url, "time": tm})
    except Exception as e:
        print(f"[events] 财联社快讯获取失败：{e}")
    out, seen = [], set()
    for it in rows:
        key = re.sub(r"\s+", "", it["title"])[:40]
        if key and key not in seen:
            seen.add(key)
            out.append(it)
    return out


def _fast_news_cached():
    """同一进程内 120 秒缓存，避免热点事件/公告事件各拉一遍。"""
    now = time.time()
    if _FAST_NEWS_CACHE["rows"] is not None and now - _FAST_NEWS_CACHE["ts"] < 120:
        return _FAST_NEWS_CACHE["rows"]
    rows = _fetch_fast_news()
    _FAST_NEWS_CACHE.update({"ts": now, "rows": rows})
    return rows


def auto_news(rows, limit=6):
    """从快讯自动抽取隔夜/宏观条目（仅当 news 为空时使用）。"""
    if not rows:
        return []
    buckets = {"外盘": [], "政策": [], "商品": [], "快讯": []}
    for it in rows[:60]:
        t = it["title"]
        if len(t) < 8:
            continue
        if any(k in t for k in ("美股", "纳指", "道指", "标普", "美元", "美债", "美联储",
                                "加息", "降息", "欧股", "日经", "A50", "黄金")):
            tag = "外盘"
        elif any(k in t for k in ("原油", "铜", "锂", "碳酸锂", "商品", "油价")):
            tag = "商品"
        elif any(k in t for k in ("政策", "国务院", "发改委", "财政部", "央行", "证监会",
                                  "会议", "印发", "监管")):
            tag = "政策"
        else:
            tag = "快讯"
        if len(buckets[tag]) < 2:
            buckets[tag].append(it)
    picks = buckets["外盘"] + buckets["政策"] + buckets["商品"]
    for it in buckets["快讯"]:
        if len(picks) >= limit:
            break
        picks.append(it)
    return [{"tag": next(k for k, v in buckets.items() if it in v),
             "text": f"{it['title']}（{it['source']}）"} for it in picks[:limit]]


def auto_sector_events(sectors, existing, rows, target):
    """按持仓行业分组补条目：命中快讯取最多 2 条；扫描成功且无命中写"无重大"。"""
    covered = {e.get("sector") for e in (existing or [])}
    missing = [s for s in sectors if not _sector_covered(s, covered)]
    if not missing or len(rows) < 15:
        return [], False
    used, out = set(), []
    for sec in missing:
        kws = SECTOR_KW.get(sec) or (sec,)
        picked = [it for it in rows
                  if it["title"] not in used
                  and any(k.lower() in (it["title"] + it["summary"]).lower() for k in kws)]
        if not picked:
            out.append({"sector": sec, "text": "未检索到该行业重大政策或消息（自动扫描东财7x24/财联社，未经人工复核）。",
                        "date": target, "source": "东财7x24/财联社（自动）"})
            continue
        for it in picked[:2]:
            used.add(it["title"])
            body = it["title"]
            sm = it.get("summary") or ""
            if sm and sm[:20] not in body:
                body += "。" + sm[:100]
            out.append({"sector": sec, "text": body, "date": target,
                        "source": it["source"] + "（自动）", "url": it.get("url") or ""})
    return out, True


def ensure_events(d, target, holdings=None):
    """补 news / company_events / sector_events 空缺字段，返回是否有改动。

    仅对目标日期距今 ≤2 天生效（行情/快讯接口只有近期数据）；
    历史报告保持原样，由质量门提示人工补写。
    """
    try:
        tdate = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        return False
    if abs((datetime.now().date() - tdate).days) > 2:
        return False
    holdings = holdings or load_holdings()
    sectors = sorted({s.get("sector") for s in d.get("stocks", []) if s.get("sector")})
    meta = d.setdefault("events_meta", {})
    changed = False

    if not d.get("company_events"):
        ev = auto_company_events(target, holdings)
        meta["company_scanned"] = True
        meta["company_scanned_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        if ev:
            d["company_events"] = ev
            changed = True
            print(f"[events] 自动写入公司公告 {len(ev)} 条（巨潮）")

    need_news = len(d.get("news") or []) < 3
    need_sector = [s for s in sectors
                   if not _sector_covered(s, {e.get("sector") for e in (d.get("sector_events") or [])})]
    if need_news or need_sector:
        rows = _fast_news_cached()
        if need_news:
            news = auto_news(rows)
            if news:
                d["news"] = news
                changed = True
                print(f"[events] 自动写入隔夜/宏观快讯 {len(news)} 条")
        if need_sector and rows:
            add, ok = auto_sector_events(sectors, d.get("sector_events") or [], rows, target)
            if ok:
                meta["sector_scanned"] = True
                meta["sector_scanned_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            if add:
                d["sector_events"] = (d.get("sector_events") or []) + add
                changed = True
                print(f"[events] 自动补写行业条目 {len(add)} 条（覆盖 {len(need_sector)} 个缺省行业）")

    # 为历史/手工事件补齐催化分类字段（不覆盖已有 category/dir）
    for key in ("company_events", "catalysts"):
        for e in (d.get(key) or []):
            if not (e.get("category") and e.get("dir")):
                e.update(classify_event(e.get("text", "")))
                changed = True
    return changed


# ---------------------------------------------------------------- 盘前消息汇总（pm_digest）
# 结构：hot_events / announcements{abnormal,halt,usual,holder} / global /
#       ladder{连板梯队+涨停分布} / lhb{机构席位+游资} / new_highs / hot_rank
EM_POOL_UT = "7eea3edcaed734bea9cbfc24409ed989"
HOT_EVENT_KW = {
    "政策": ("国务院", "央行", "证监会", "财政部", "发改委", "商务部", "工信部", "政策",
             "印发", "部署", "会议", "监管", "关税", "降准", "降息"),
    "宏观": ("美联储", "非农", "CPI", "PPI", "GDP", "PMI", "美债", "美元指数",
             "美元兑", "美元走", "汇率", "国债收益率", "LPR", "加息", "议息", "降息"),
    "产业": ("AI", "人工智能", "算力", "芯片", "半导体", "机器人", "新能源", "锂", "光伏",
             "储能", "军工", "稀土", "创新药", "卫星", "核聚变", "量子", "汽车", "地产", "消费"),
    "海外": ("美股", "纳指", "道指", "标普", "欧股", "日经", "黄金", "原油", "比特币",
             "地缘", "制裁", "出口管制", "战争"),
}
HOT_SEAT_ALIAS = {
    "国泰君安证券股份有限公司上海江苏路证券营业部": "章盟主（俗称）",
    "华鑫证券有限责任公司上海分公司": "养家/量化（俗称）",
    "中国银河证券股份有限公司绍兴证券营业部": "绍兴帮（俗称）",
    "华泰证券股份有限公司深圳益田路荣超商务中心证券营业部": "益田路（俗称）",
    "中信证券股份有限公司上海溧阳路证券营业部": "溧阳路（俗称）",
    "国盛证券有限责任公司宁波桑田路证券营业部": "桑田路（俗称）",
    "财通证券股份有限公司杭州上塘路证券营业部": "上塘路（俗称）",
    "东方财富证券股份有限公司拉萨团结路第二证券营业部": "拉萨天团（俗称）",
    "东方财富证券股份有限公司拉萨东环路第二证券营业部": "拉萨天团（俗称）",
    "东方财富证券股份有限公司拉萨东环路第一证券营业部": "拉萨天团（俗称）",
    "招商证券股份有限公司深圳蛇口工业七路证券营业部": "蛇口（俗称）",
}


def _fn(v):
    """宽松数值解析（支持 '1,234' / '5.5%' / None）。"""
    try:
        s = str(v).replace(",", "").replace("%", "").strip()
        return float(s) if s not in ("", "-", "None", "nan") else 0.0
    except Exception:
        return 0.0


def _fmt_hms(v):
    try:
        s = str(int(float(v))).zfill(6)
        return f"{s[:2]}:{s[2:4]}"
    except Exception:
        return "—"


def _seat_alias(name):
    for key, alias in HOT_SEAT_ALIAS.items():
        if key == name or (len(name) >= 8 and (key in name or name in key)):
            return alias
    return ""


def _em_data(report, filter_str="", page_size=200, sort_columns="", sort_types="-1", pn=1):
    """东方财富数据中心通用查询（直连，绕过系统代理）。"""
    params = {"reportName": report, "columns": "ALL", "filter": filter_str,
              "pageNumber": str(pn), "pageSize": str(page_size),
              "sortColumns": sort_columns, "sortTypes": sort_types,
              "source": "WEB", "client": "WEB"}
    r = S.get("https://datacenter-web.eastmoney.com/api/data/v1/get", params=params,
              timeout=15, proxies={"http": None, "https": None})
    d = r.json()
    return ((d.get("result") or {}).get("data")) or []


_POOL_CACHE = {}


def _parse_high_days(hd):
    """同花顺 high_days（如 首板 / 6天6板 / 3连板）→ (板数, 天数)。"""
    s = str(hd or "")
    m = re.search(r"(\d+)天(\d+)板", s)
    if m:
        return int(m.group(2)), int(m.group(1))
    m = re.search(r"(\d+)连板", s)
    if m:
        return int(m.group(1)), int(m.group(1))
    return 1, None


def _epoch_hms(v):
    try:
        return int(datetime.fromtimestamp(int(float(v))).strftime("%H%M%S"))
    except Exception:
        return None


def _ths_limit_pool(iso):
    """同花顺涨停池兜底（字段已归一化为东财格式）。返回 (pool, total)。"""
    allrows, total = [], 0
    for page in range(1, 4):
        r = S.get("https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool",
                  params={"page": page, "limit": 100,
                          "field": "199112,10,9001,330323,330324,330325,9002,330329,133971,133970,1968584,3475914,9003,9004",
                          "filter": "HS,GEM2STAR", "order_field": "330324", "order_type": "0",
                          "date": iso.replace("-", "")},
                  headers={"User-Agent": S.headers.get("User-Agent"),
                           "Referer": "https://data.10jqka.com.cn/"},
                  timeout=15, proxies={"http": None, "https": None})
        d = r.json().get("data") or {}
        info = d.get("info") or []
        total = int((d.get("page") or {}).get("total") or total or len(info))
        allrows.extend(info)
        if len(allrows) >= total or len(info) < 100:
            break
    out = []
    for x in allrows:
        lb, days = _parse_high_days(x.get("high_days"))
        out.append({"c": str(x.get("code") or ""), "n": x.get("name") or "",
                    "p": _fn(x.get("latest")) * 1000, "zdp": x.get("change_rate"),
                    "amount": None, "lbc": lb, "fbt": _epoch_hms(x.get("first_limit_up_time")),
                    "zbc": x.get("open_num") or 0, "fund": x.get("order_amount"),
                    "hybk": x.get("reason_type") or "", "hs": x.get("turnover_rate"),
                    "zttj": {"days": days, "ct": lb}})
    return out, total or len(out)


def _ths_pool_total(kind, iso):
    ep = {"ZB": "open_limit_pool", "DT": "lower_limit_pool"}.get(kind)
    if not ep:
        return 0
    r = S.get("https://data.10jqka.com.cn/dataapi/limit_up/" + ep,
              params={"page": 1, "limit": 1, "filter": "HS,GEM2STAR",
                      "order_field": "330324", "order_type": "0",
                      "date": iso.replace("-", "")},
              headers={"User-Agent": S.headers.get("User-Agent"),
                       "Referer": "https://data.10jqka.com.cn/"},
              timeout=12, proxies={"http": None, "https": None})
    d = r.json().get("data") or {}
    return int((d.get("page") or {}).get("total") or 0)


def _fetch_pool(kind, iso):
    """涨停/炸板/跌停池（东财优先、同花顺兜底）。

    返回 (pool, total, qdate, source)。
    """
    key = (kind, iso)
    if key in _POOL_CACHE:
        return _POOL_CACHE[key]
    ep = {"ZT": "getTopicZTPool", "ZB": "getTopicZBPool", "DT": "getTopicDTPool"}.get(kind)
    pool, tc, qdate, source = [], 0, iso, "东财"
    if ep:
        params = {"ut": EM_POOL_UT, "dpt": "wz.ztzt", "Pageindex": 0, "pagesize": 600,
                  "sort": "fund:asc" if kind == "DT" else "fbt:asc",
                  "date": iso.replace("-", "")}
        for attempt in range(2):
            try:
                r = S.get("https://push2ex.eastmoney.com/" + ep, params=params,
                          timeout=15, proxies={"http": None, "https": None})
                j = r.json()
                if int(j.get("rc") or 0) == 0:
                    data = j.get("data") or {}
                    pool = data.get("pool") or []
                    tc = int(data.get("tc") or len(pool))
                    qd = str(data.get("qdate") or "")
                    if len(qd) == 8:
                        qdate = f"{qd[:4]}-{qd[4:6]}-{qd[6:8]}"
                    break
                time.sleep(0.5)
            except Exception as e:
                print(f"[pm] {kind} 池 {iso} 失败：{e}")
                time.sleep(0.4)
    if not pool and not tc:
        try:
            if kind == "ZT":
                pool, tc = _ths_limit_pool(iso)
            else:
                tc = _ths_pool_total(kind, iso)
            if pool or tc:
                source, qdate = "同花顺", iso
                print(f"[pm] {kind} 池 {iso} 改走同花顺兜底：{tc} 家")
        except Exception as e:
            print(f"[pm] {kind} 池同花顺兜底失败：{e}")
    _POOL_CACHE[key] = (pool, tc, qdate, source)
    return _POOL_CACHE[key]


def _fetch_qs_pool(iso):
    """东财强势股池（含 nh=是否新高 标记）。返回 (pool, qdate)。"""
    for attempt in range(2):
        try:
            r = S.get("https://push2ex.eastmoney.com/getTopicQSPool",
                      params={"ut": EM_POOL_UT, "dpt": "wz.ztzt", "Pageindex": 0,
                              "pagesize": 600, "sort": "zdp:desc",
                              "date": iso.replace("-", "")},
                      timeout=15, proxies={"http": None, "https": None})
            j = r.json()
            if int(j.get("rc") or 0) != 0:
                time.sleep(1.0)
                continue
            data = j.get("data") or {}
            qd = str(data.get("qdate") or "")
            qdate = f"{qd[:4]}-{qd[4:6]}-{qd[6:8]}" if len(qd) == 8 else iso
            return data.get("pool") or [], qdate
        except Exception as e:
            print(f"[pm] 强势股池 {iso} 失败：{e}")
            time.sleep(0.8)
    return [], iso


def _resolve_market_day(target):
    """取最近交易日：优先上证日K的最后日期，其次回溯涨停池。返回 (iso, pool, tc, source)。"""
    try:
        d0 = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        d0 = datetime.now().date()
    try:
        rows = fetch_kline_symbol("sh000001", 30)
        now = datetime.now()
        today_iso = now.date().isoformat()
        if (rows and now.hour * 60 + now.minute < 15 * 60 + 5
                and rows[-1]["date"] == today_iso):
            rows = rows[:-1]  # 盘前当日K线可能是残缺/占位bar
        if rows:
            iso = rows[-1]["date"]
            pool, tc, qdate, src = _fetch_pool("ZT", iso)
            if tc or pool:
                real = qdate if (qdate and qdate <= iso) else iso
                return real, pool, tc, src
    except Exception as e:
        print(f"[pm] 交易日解析失败：{e}")
    for i in range(0, 10):
        iso = (d0 - timedelta(days=i)).isoformat()
        if datetime.strptime(iso, "%Y-%m-%d").weekday() >= 5:
            continue
        pool, tc, qdate, src = _fetch_pool("ZT", iso)
        if tc or pool:
            real = qdate if (qdate and qdate <= iso) else iso
            return real, pool, tc, src
    return (d0 - timedelta(days=1)).isoformat(), [], 0, "无"


def _tag_hot_event(title):
    for tag, kws in HOT_EVENT_KW.items():
        if any(k in title for k in kws):
            return tag
    return ""


def build_pm_hot_events(rows, limit=10):
    """从 7x24/财联社快讯挑盘前热点：政策>宏观>海外>产业，过滤个股公告式标题。"""
    if not rows:
        return []
    picked, seen = [], set()

    def company_like(t):
        if re.match(r"^[^：:]{2,10}[：:]", t) and not _tag_hot_event(t):
            return True
        # 个股行为类（减持/增持/回购/解禁/质押/中标等）不属于盘前市场热点
        if any(k in t for k in ("减持", "增持", "回购", "解禁", "质押", "中标", "签订")):
            return not any(k in t for k in ("国务院", "央行", "证监会", "财政部",
                                            "发改委", "商务部", "工信部", "监管"))
        return False

    topic_once = ("国债收益率", "日经", "美股", "黄金", "原油", "比特币")
    used_topics = set()
    # 隔夜要闻/早餐类优先参与去重，避免被同主题快讯挤掉
    candidates = sorted(rows[:80], key=lambda it: 0 if any(
        k in (it.get("title") or "") for k in ("要闻", "早餐", "早报", "晨报")) else 1)
    for it in candidates:
        t = (it.get("title") or "").strip()
        if len(t) < 8 or "公告" in t or company_like(t):
            continue
        marks = {m for m in topic_once if m in t}
        if marks & used_topics:
            continue
        k = re.sub(r"\s+", "", t)[:28]
        if k in seen:
            continue
        seen.add(k)
        used_topics |= marks
        picked.append({"tag": _tag_hot_event(t) or "快讯", "text": t,
                       "source": it.get("source", ""), "url": it.get("url", ""),
                       "time": it.get("time", ""),
                       "top": any(k in t for k in ("要闻", "早餐", "早报", "晨报"))})
    order = ["政策", "宏观", "海外", "产业"]
    buckets = {k: [] for k in order}
    leftovers, misc = [], []
    for x in picked:
        if x["tag"] in buckets:
            if len(buckets[x["tag"]]) < 3:
                buckets[x["tag"]].append(x)
            else:
                leftovers.append(x)
        else:
            misc.append(x)
    out = []
    for k in order:
        out.extend(buckets[k])
    for x in leftovers + misc:
        if len(out) >= limit:
            break
        out.append(x)
    out.sort(key=lambda x: 0 if x.get("top") else 1)  # 隔夜要闻/早餐类置顶
    return out[:limit]


def _em_notices(page_size=100, max_pages=12, min_date=None):
    """东财全市场公告列表（最新在前，滚到 min_date 之前即停）。"""
    rows, seen = [], set()
    for pn in range(1, max_pages + 1):
        try:
            r = S.get("https://np-anotice-stock.eastmoney.com/api/security/ann",
                      params={"sr": -1, "page_size": page_size, "page_index": pn,
                              "ann_type": "A", "client_source": "web"},
                      headers={"User-Agent": S.headers.get("User-Agent"),
                               "Referer": "https://data.eastmoney.com/"}, timeout=12)
            lst = ((r.json().get("data") or {}).get("list")) or []
        except Exception as e:
            print(f"[pm] 公告列表第{pn}页失败：{e}")
            break
        if not lst:
            break
        page_dates = [str(x.get("notice_date") or "")[:10] for x in lst]
        for x in lst:
            codes = x.get("codes") or []
            c0 = codes[0] if codes else {}
            code = str(c0.get("stock_code") or "")
            name = c0.get("short_name") or ""
            art = x.get("art_code") or ""
            url = (f"https://data.eastmoney.com/notices/detail/{code}/{art}.html"
                   if code and art else "")
            title = x.get("title") or ""
            key = (code, title)
            if not title or key in seen:
                continue
            seen.add(key)
            rows.append({"title": title, "date": str(x.get("notice_date") or "")[:10],
                         "code": code, "name": name, "url": url})
        if min_date and page_dates and all(d and d < min_date for d in page_dates):
            break
        time.sleep(0.08)
    return rows


def build_pm_holder_changes(target):
    """股东增减持（东财数据中心，按公告日近3天）。"""
    try:
        d0 = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        d0 = datetime.now().date()
    lo = (d0 - timedelta(days=3)).isoformat()
    try:
        rows = _em_data("RPT_SHARE_HOLDER_INCREASE", f"(NOTICE_DATE>='{lo}')",
                        page_size=200, sort_columns="NOTICE_DATE", sort_types="-1")
    except Exception as e:
        print(f"[pm] 增减持失败：{e}")
        rows = []
    add, cut = [], []
    for x in rows:
        rate = _fn(x.get("CHANGE_RATE"))
        direction = x.get("DIRECTION") or ("增持" if rate > 0 else "减持")
        item = {"name": x.get("SECURITY_NAME_ABBR") or "",
                "code": str(x.get("SECURITY_CODE") or ""),
                "dir": direction, "num": _fn(x.get("CHANGE_NUM")), "rate": rate,
                "date": str(x.get("NOTICE_DATE") or "")[:10]}
        (cut if ("减持" in direction) else add).append(item)

    def _agg(items):
        dct = {}
        for it in items:
            k = (it["code"], it["name"], it["date"], it["dir"])
            cur = dct.setdefault(k, {"name": it["name"], "code": it["code"],
                                     "dir": it["dir"], "date": it["date"],
                                     "num": 0.0, "rate": 0.0, "holders": 0})
            cur["num"] += it["num"]
            cur["holders"] += 1
            if abs(it["rate"]) > abs(cur["rate"]):
                cur["rate"] = it["rate"]
        return list(dct.values())

    return {"n_add": len(add), "n_cut": len(cut),
            "add": _agg(add)[:6], "cut": _agg(cut)[:6]}


def build_pm_announcements(target):
    try:
        d0 = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        d0 = datetime.now().date()
    lo = (d0 - timedelta(days=2)).isoformat()
    rows = _em_notices(min_date=lo)
    rows = [r for r in rows if r.get("date") and r["date"] >= lo and r.get("title")]
    rows.sort(key=lambda r: r["date"], reverse=True)

    def pick(kws, exclude=(), n=7):
        out, used = [], set()
        for r in rows:
            t = r["title"]
            if any(k in t for k in exclude):
                continue
            if not any(k in t for k in kws):
                continue
            k = (r["code"], t)
            if k in used:
                continue
            used.add(k)
            out.append(r)
            if len(out) >= n:
                break
        return out

    abnormal = pick(("异常波动", "严重异常"))
    halt = pick(("停牌", "复牌"))
    unusual = pick(("异动",), exclude=("异常波动", "严重异常"))
    return {"abnormal": abnormal, "halt": halt, "unusual": unusual,
            "holder": build_pm_holder_changes(target)}


def build_pm_ladder(market_day, pool_zt, pool_zb, pool_dt, source="东财"):
    """连板梯队 + 涨停分布（行业/板数）+ 情绪指标。"""
    def stock_of(x):
        zt = x.get("zttj") or {}
        return {"name": x.get("n") or "", "code": str(x.get("c") or ""),
                "ind": x.get("hybk") or "",
                "price": round(_fn(x.get("p")) / 1000, 2),
                "pct": round(_fn(x.get("zdp")), 2),
                "fund": _fn(x.get("fund")), "fbt": _fmt_hms(x.get("fbt")),
                "zbc": int(_fn(x.get("zbc"))), "turn": round(_fn(x.get("hs")), 1),
                "zt_days": zt.get("days"), "zt_ct": zt.get("ct")}

    tiers, ind_cnt = {}, {}
    sum_amt = 0.0
    for x in pool_zt or []:
        st = stock_of(x)
        lb = int(_fn(x.get("lbc")) or 1)
        tiers.setdefault(lb, []).append(st)
        ind_cnt[st["ind"] or "其他"] = ind_cnt.get(st["ind"] or "其他", 0) + 1
        sum_amt += _fn(x.get("amount"))
    n_zt, n_zb, n_dt = len(pool_zt or []), len(pool_zb or []), len(pool_dt or [])
    zb_rate = round(n_zb / (n_zt + n_zb) * 100, 1) if (n_zt + n_zb) else 0.0
    max_lb = max(tiers) if tiers else 0
    tier_rows = []
    for lb in sorted(tiers, reverse=True):
        if lb < 2:
            continue
        stocks = sorted(tiers[lb], key=lambda s: s.get("fund") or 0, reverse=True)[:40]
        tier_rows.append({"lb": lb, "stocks": stocks})
    first = sorted(tiers.get(1, []), key=lambda s: s.get("fund") or 0, reverse=True)
    dist_ind = [{"label": k, "n": v} for k, v in
                sorted(ind_cnt.items(), key=lambda kv: kv[1], reverse=True)[:10]]
    dist_lb = [{"label": f"{lb}板", "n": len(tiers[lb])}
               for lb in (1, 2, 3, 4, 5) if lb in tiers]
    hi = sum(len(v) for k, v in tiers.items() if k >= 5)
    if hi:
        dist_lb.append({"label": "5板+", "n": hi})
    return {"date": market_day, "source": source,
            "n_zt": n_zt, "n_zb": n_zb, "n_dt": n_dt,
            "zb_rate": zb_rate, "max_lb": max_lb,
            "sum_amt_yi": round(sum_amt / 1e8, 1),
            "tiers": tier_rows, "first_n": len(first), "first_top": first[:6],
            "dist_ind": dist_ind, "dist_lb": dist_lb}


def _lhb_details(kind, day, max_pages=3):
    report = ("RPT_BILLBOARD_DAILYDETAILSBUY" if kind == "buy"
              else "RPT_BILLBOARD_DAILYDETAILSSELL")
    rows = []
    for pn in range(1, max_pages + 1):
        try:
            page = _em_data(report, f"(TRADE_DATE='{day}')", page_size=500,
                            sort_columns="SECURITY_CODE,NET", sort_types="1,-1", pn=pn)
        except Exception as e:
            print(f"[pm] 龙虎榜{kind}第{pn}页失败：{e}")
            break
        if not page:
            break
        rows.extend(page)
        if len(page) < 500:
            break
    return rows


def build_pm_lhb(market_day):
    """龙虎榜：机构专用 / 营业部（游资）净买卖。买方取 BUY 明细、卖方取 SELL 明细，避免重复计算。"""
    if not market_day:
        return None
    rows_buy = _lhb_details("buy", market_day)
    rows_sell = _lhb_details("sell", market_day)
    if not rows_buy and not rows_sell:
        try:
            d0 = datetime.strptime(market_day, "%Y-%m-%d").date()
        except ValueError:
            return None
        for i in range(1, 7):
            iso = (d0 - timedelta(days=i)).isoformat()
            if datetime.strptime(iso, "%Y-%m-%d").weekday() >= 5:
                continue
            if _lhb_details("buy", iso, 1):
                market_day = iso
                rows_buy = _lhb_details("buy", market_day)
                rows_sell = _lhb_details("sell", market_day)
                break
    if not rows_buy and not rows_sell:
        return None

    def agg_rows(rows, inst_only=False, seat_out=False):
        dct = {}
        for x in rows:
            code = str(x.get("SECURITY_CODE") or "")
            nm = x.get("SECURITY_NAME_ABBR") or ""
            net = _fn(x.get("NET"))
            seat = x.get("OPERATEDEPT_NAME") or ""
            is_inst = "机构专用" in seat
            if inst_only and not is_inst:
                continue
            if not inst_only and (not seat or is_inst or "股通" in seat):
                continue
            key = seat if seat_out else (code or seat)
            cur = dct.get(key) or ({"seat": seat, "alias": _seat_alias(seat), "net": 0.0}
                                   if seat_out else
                                   {"name": nm, "code": code, "net": 0.0})
            if not seat_out and nm and not cur.get("name"):
                cur["name"] = nm
            cur["net"] += net
            dct[key] = cur
        return list(dct.values())

    def top(rows, rev, n=5):
        return sorted(rows, key=lambda r: r.get("net") or 0, reverse=rev)[:n]

    inst_buy = [r for r in top(agg_rows(rows_buy, inst_only=True), True) if (r.get("net") or 0) > 0]
    inst_sell = [r for r in top(agg_rows(rows_sell, inst_only=True), False) if (r.get("net") or 0) < 0]
    seat_buy = [r for r in top(agg_rows(rows_buy, seat_out=True), True) if (r.get("net") or 0) > 0]
    seat_sell = [r for r in top(agg_rows(rows_sell, seat_out=True), False) if (r.get("net") or 0) < 0]
    stock_buy = [r for r in top(agg_rows(rows_buy), True, 6) if (r.get("net") or 0) > 0]

    # 龙虎榜明细不带股票名称，用腾讯行情批量补齐
    def _sym_for(code):
        c = str(code or "")
        if c.startswith(("4", "8")) or c.startswith("92"):
            return "bj" + c
        if c.startswith(("6", "9")):
            return "sh" + c
        return "sz" + c

    colls = (inst_buy, inst_sell, stock_buy)
    codes = sorted({r.get("code") for coll in colls for r in coll if r.get("code")})
    if codes:
        try:
            q = fetch_quotes([_sym_for(c) for c in codes])
            for coll in colls:
                for r in coll:
                    f = q.get(_sym_for(r.get("code")))
                    if f and len(f) > 1 and f[1]:
                        r["name"] = f[1]
        except Exception as e:
            print(f"[pm] 龙虎榜名称补齐失败：{e}")
    return {"date": market_day, "inst_buy": inst_buy, "inst_sell": inst_sell,
            "seat_buy": seat_buy, "seat_sell": seat_sell, "stock_buy": stock_buy}


def build_pm_new_highs(market_day):
    """股价新高：东财强势股池中 nh=1（近60日有涨停且创新高）的活跃股。"""
    pool, qdate = _fetch_qs_pool(market_day) if market_day else ([], market_day)
    out = []
    for x in pool:
        try:
            if int(_fn(x.get("nh"))) != 1:
                continue
        except Exception:
            continue
        zt = x.get("zttj") or {}
        out.append({"name": x.get("n") or "", "code": str(x.get("c") or ""),
                    "ind": x.get("hybk") or "", "pct": round(_fn(x.get("zdp")), 2),
                    "turn": round(_fn(x.get("hs")), 1),
                    "zt_days": zt.get("days"), "zt_ct": zt.get("ct")})
    out.sort(key=lambda r: (r.get("zt_ct") or 0, r.get("pct") or 0), reverse=True)
    use_date = qdate if (qdate and qdate <= market_day) else market_day
    return {"date": use_date, "n": len(out), "rows": out[:12]}


def build_pm_hot_rank(holdings=None):
    """人气热榜：东财人气榜 + 同花顺热榜（补实时涨跌幅与持仓命中）。"""
    em, ths = [], []
    try:
        r = S.post("https://emappdata.eastmoney.com/stockrank/getAllCurrentList",
                   json={"appId": "appId01", "globalId": "786e4c21-70dc-435a-93bb-38",
                         "marketType": "", "pageNo": 1, "pageSize": 10},
                   headers={"User-Agent": S.headers.get("User-Agent"),
                            "Referer": "https://emappdata.eastmoney.com/stockrankhtml"},
                   timeout=12, proxies={"http": None, "https": None})
        data = r.json().get("data") or []
        recs, syms = [], []
        for i, x in enumerate(data[:10]):
            m = re.match(r"^(SH|SZ|BJ)(\d{5,6})$", str(x.get("sc") or "").upper())
            if not m:
                continue
            sym = (m.group(1) + m.group(2)).lower()
            recs.append({"rank": i + 1, "sym": sym, "code": m.group(2),
                         "chg": x.get("hisRc")})
            syms.append(sym)
        q = fetch_quotes(syms) if syms else {}
        for rec in recs:
            f = q.get(rec["sym"])
            if f and len(f) > 32:
                rec["name"] = f[1]
                rec["pct"] = num(f, 32)
                em.append(rec)
    except Exception as e:
        print(f"[pm] 东财人气榜失败：{e}")
    try:
        r = S.get("https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock",
                  params={"stock_type": "a", "type": "hour", "list_type": "normal"},
                  headers={"User-Agent": S.headers.get("User-Agent"),
                           "Referer": "https://eq.10jqka.com.cn/"},
                  timeout=12, proxies={"http": None, "https": None})
        lst = ((r.json().get("data") or {}).get("stock_list")) or []
        codes = []
        for i, x in enumerate(lst[:10]):
            code = re.sub(r"\D", "", str(x.get("code") or ""))[:6]
            ths.append({"rank": i + 1, "name": x.get("name") or code, "code": code,
                        "rank_chg": x.get("hot_rank_chg")})
            if len(code) == 6:
                codes.append(("sh" if code.startswith(("6", "9")) else "sz") + code)
        if codes:
            q = fetch_quotes(codes)
            for t in ths:
                c = t.get("code") or ""
                if len(c) != 6:
                    continue
                f = q.get(("sh" if c.startswith(("6", "9")) else "sz") + c)
                if f and len(f) > 32:
                    t["pct"] = num(f, 32)
    except Exception as e:
        print(f"[pm] 同花顺热榜失败：{e}")
    hold_names = {h.get("name") for h in (holdings or [])}
    hits = sorted({t.get("name") for t in em + ths
                   if t.get("name") and t.get("name") in hold_names})
    return {"em": em, "ths": ths, "holdings_hits": hits}


def build_pm_global(glob):
    order = ["美股", "亚太", "欧洲", "商品", "期指汇率", "其他"]
    groups = {}
    for g in glob or []:
        groups.setdefault(g.get("group") or "其他", []).append(g)
    return [{"group": k, "items": groups[k]} for k in order if k in groups]


def attach_premarket_digest(d, target, refresh=False, holdings=None):
    """生成/保留盘前消息汇总（pm_digest）。已有数据且非 --refresh 时不覆盖（保留人工修订）。"""
    if d.get("pm_digest") and not refresh:
        return d
    try:
        tdate = datetime.strptime(target, "%Y-%m-%d").date()
    except ValueError:
        tdate = datetime.now().date()
    if not refresh and abs((datetime.now().date() - tdate).days) > 2:
        return d  # 历史报告不自动补，避免拿旧接口数据冒充当日
    holdings = holdings or load_holdings()
    out = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    print("[pm] 生成盘前消息汇总…")
    try:
        out["hot_events"] = build_pm_hot_events(_fast_news_cached())
        print(f"[pm] 盘前热点事件 {len(out['hot_events'])} 条")
    except Exception as e:
        print(f"[pm] 热点事件失败：{e}")
        out["hot_events"] = []
    market_day, pool_zt, _, zt_src = _resolve_market_day(target)
    out["data_date"] = market_day
    try:
        out["announcements"] = build_pm_announcements(target)
        ann = out["announcements"]
        print(f"[pm] 公告精选：异常 {len(ann.get('abnormal') or [])} / 停复牌 "
              f"{len(ann.get('halt') or [])} / 异动 {len(ann.get('unusual') or [])} / "
              f"增减持 {ann.get('holder', {}).get('n_add', 0)}+{ann.get('holder', {}).get('n_cut', 0)}")
    except Exception as e:
        print(f"[pm] 公告精选失败：{e}")
        out["announcements"] = {}
    glob = (d.get("market") or {}).get("overnight") or []
    out["global"] = build_pm_global(glob)
    try:
        pool_zb, _, _, _ = _fetch_pool("ZB", market_day)
        pool_dt, _, _, _ = _fetch_pool("DT", market_day)
        out["ladder"] = build_pm_ladder(market_day, pool_zt, pool_zb, pool_dt, zt_src)
        lad = out["ladder"]
        print(f"[pm] 连板梯队：涨停 {lad.get('n_zt')} / 炸板 {lad.get('n_zb')} / "
              f"跌停 {lad.get('n_dt')} / 最高 {lad.get('max_lb')} 板")
    except Exception as e:
        print(f"[pm] 连板梯队失败：{e}")
        out["ladder"] = {}
    try:
        out["lhb"] = build_pm_lhb(market_day)
        if out.get("lhb"):
            print(f"[pm] 龙虎榜 {out['lhb'].get('date')}：机构买 "
                  f"{len(out['lhb'].get('inst_buy') or [])} / 游资买 "
                  f"{len(out['lhb'].get('seat_buy') or [])}")
    except Exception as e:
        print(f"[pm] 龙虎榜失败：{e}")
        out["lhb"] = None
    try:
        out["new_highs"] = build_pm_new_highs(market_day)
        print(f"[pm] 股价新高 {out['new_highs'].get('n')} 只（强势股池口径）")
    except Exception as e:
        print(f"[pm] 股价新高失败：{e}")
        out["new_highs"] = {}
    try:
        out["hot_rank"] = build_pm_hot_rank(holdings)
        print(f"[pm] 人气热榜：东财 {len(out['hot_rank']['em'])} / 同花顺 {len(out['hot_rank']['ths'])}")
    except Exception as e:
        print(f"[pm] 人气热榜失败：{e}")
        out["hot_rank"] = {}
    d["pm_digest"] = out
    return d


def guide_gate_issues(d):
    """报告内容完整性检查：返回问题列表，空列表=通过。"""
    issues = []
    news = d.get("news") or []
    ce = d.get("company_events") or []
    se = d.get("sector_events") or []
    meta = d.get("events_meta") or {}
    sectors = sorted({s.get("sector") for s in d.get("stocks", []) if s.get("sector")})
    covered = {e.get("sector") for e in se}
    missing = [s for s in sectors if not _sector_covered(s, covered)]
    if len(news) < 3:
        issues.append(f"news 仅 {len(news)} 条（需≥3）")
    if not ce and not meta.get("company_scanned"):
        issues.append("company_events 为空且未核对公告")
    if missing:
        issues.append("sector_events 缺行业：" + "、".join(missing))
    # 盘前消息汇总：仅近日报告强校验（历史报告不追溯）
    try:
        near = abs((datetime.now().date()
                    - datetime.strptime(str(d.get("date", "")), "%Y-%m-%d").date()).days) <= 2
    except Exception:
        near = False
    if near:
        pg = d.get("pm_digest") or {}
        if not pg:
            issues.append("pm_digest 缺失（盘前消息汇总）")
        else:
            if not (pg.get("hot_events") or []):
                issues.append("盘前消息汇总缺热点事件")
            lad = pg.get("ladder") or {}
            if not lad.get("n_zt"):
                issues.append("盘前消息汇总缺连板梯队/涨停池")
    return issues


def print_guide_gate(d, target):
    news = d.get("news") or []
    ce = d.get("company_events") or []
    se = d.get("sector_events") or []
    sectors = {s.get("sector") for s in d.get("stocks", []) if s.get("sector")}
    covered = {e.get("sector") for e in se}
    issues = guide_gate_issues(d)
    n_cov = sum(1 for s in sectors if _sector_covered(s, covered))
    print(f"[QUALITY] news {len(news)} · company_events {len(ce)} · "
          f"sector_events {len(se)}（行业覆盖 {n_cov}/{len(sectors)}）")
    pg = d.get("pm_digest") or {}
    lad = pg.get("ladder") or {}
    print(f"[QUALITY] 盘前消息：热点 {len(pg.get('hot_events') or [])} 条 · "
          f"涨停 {lad.get('n_zt', '—')} 家 / 最高 {lad.get('max_lb', '—')} 板 · "
          f"龙虎榜 {'有' if pg.get('lhb') else '无'} · "
          f"新高 {(pg.get('new_highs') or {}).get('n', '—')} 只")
    if issues:
        print("[GATE] ❌ 内容不完整：" + "；".join(issues))
        print(f"[GATE] 请补写 data/guide_{target}.json 后重跑："
              f"py holdings_guide.py guide {target}（未补全前不要向用户汇报完成）")
        return False
    print("[GATE] ✅ 内容完整，可汇报")
    return True


def build_guide(target, refresh=False):
    fp = DATA / f"guide_{target}.json"
    if fp.exists() and not refresh:
        print(f"[holdings] 已存在 {fp.name}，直接渲染（--refresh 可强制刷新数据）")
        d = jload(fp)
        if d:
            attach_premarket(d, target)
            ensure_events(d, target)
            attach_premarket_digest(d, target, refresh=False)
            jsave(fp, d)
        return d

    holdings = load_holdings()
    syms = [sym(h["code"]) for h in holdings]
    qmap = fetch_quotes(syms)
    idx_syms = [("sh000001", "上证指数"), ("sz399001", "深证成指"),
                ("sz399006", "创业板指"), ("sh000688", "科创50")]
    iq = fetch_quotes([s for s, _ in idx_syms])

    now = datetime.now()
    today_iso = now.date().isoformat()
    stocks = []
    for h in holdings:
        s = sym(h["code"])
        f = qmap.get(s)
        q = parse_quote(f) if f else None
        rows = fetch_kline_symbol(s, 260)
        if rows and now.hour * 60 + now.minute < 15 * 60 + 5 and rows[-1]["date"] == today_iso:
            rows = rows[:-1]
        if not rows:
            print(f"[WARN] {h['name']} K线为空")
            continue
        ind = indicators(rows)
        if not ind:
            print(f"[WARN] {h['name']} 指标不足")
            continue
        price = (q or {}).get("price") or ind["price"]
        lv = action_and_levels(price, ind)
        stocks.append({
            "code": h["code"], "name": h["name"], "sector": h.get("sector", ""),
            "price": round(price, 2), "prev_close": (q or {}).get("prev_close"),
            "chg": (q or {}).get("chg"), "turn": (q or {}).get("turn"),
            "pe": (q or {}).get("pe"), "pb": (q or {}).get("pb"),
            "mcap": (q or {}).get("mcap"), "qtime": (q or {}).get("qtime", ""),
            "ma20": round(ind["ma20"], 2) if ind.get("ma20") else None,
            "ma60": round(ind["ma60"], 2) if ind.get("ma60") else None,
            "r20": ind.get("r20"), "r60": ind.get("r60"),
            "rsi": ind.get("rsi14"), "kdj": ind.get("kdj"),
            "macd_hist": (ind.get("macd") or {}).get("hist"),
            "vol_ratio20": ind.get("vol_ratio20"),
            **lv,
            "ov_action": None, "ov_exec": None, "note": "",
        })
        time.sleep(0.05)

    indices = []
    for s, name in idx_syms:
        q = parse_quote(iq.get(s)) if iq.get(s) else None
        rows = fetch_kline_symbol(s, 120)
        ind = indicators(rows) if rows else {}
        if not q:
            continue
        price = q["price"]
        s_cands = [x for x in (ind.get("ma20"), ind.get("low20")) if x and x < price * 0.999]
        p_cands = [x for x in (ind.get("ma20"), ind.get("ma60"), ind.get("high20"))
                   if x and x > price * 1.001]
        indices.append({
            "name": name, "sym": s, "close": round(price, 2), "chg": q["chg"],
            "ma20": round(ind["ma20"], 2) if ind.get("ma20") else None,
            "ma60": round(ind["ma60"], 2) if ind.get("ma60") else None,
            "support": round(max(s_cands), 2) if s_cands else None,
            "pressure": round(min(p_cands), 2) if p_cands else None,
            "amount_yi": round(q["amount"] / 1e4, 0) if q.get("amount") else None,
        })

    total_amount = sum((i.get("amount_yi") or 0) for i in indices[:2])
    overnight = fetch_global()

    chgs = [s["chg"] for s in stocks if s.get("chg") is not None]
    avg_chg = sum(chgs) / len(chgs) if chgs else 0
    cnt = {"reduce": 0, "trim": 0, "hold": 0, "watch": 0}
    for s in stocks:
        cnt[s["action"]] += 1
    above20 = sum(1 for s in stocks if s.get("ma20") and s["price"] >= s["ma20"])
    ob_names = [f"{s['name']}(RSI {s['rsi']}/J {s['kdj'][2] if s.get('kdj') else '—'})"
                for s in stocks
                if (s.get("rsi") or 0) >= 70 or (s.get("kdj") and s["kdj"][2] >= 90)]
    weak_names = [s["name"] for s in stocks if s["action"] in ("reduce", "trim")]
    ix = indices[0] if indices else None
    if ix and ix.get("ma20") and ix["close"] < ix["ma20"]:
        bias = "防守：指数在 MA20 下方，高开不追、逢高减弱势/超买"
    elif cnt["reduce"] + cnt["trim"] >= max(3, len(stocks) // 3):
        bias = "偏防守：高开逢高减，回踩再接，不全面加仓"
    else:
        bias = "中性偏积极：持有为主，回踩低吸，不追高开"

    overnight_txt = "、".join(f"{g['name']} {g['pct']:+.2f}%" for g in overnight[:4]) if overnight else "隔夜数据待补充"
    ix_txt = f"上证收 {ix['close']}（{fpct(ix['chg'])}）" if ix else "指数数据缺失"
    summary = (f"组合 {len(stocks)} 只：{cnt['reduce']} 减仓、{cnt['trim']} 反弹减、"
               f"{cnt['hold']} 持有、{cnt['watch']} 观察；{above20} 只站上 MA20。"
               f"{ix_txt}；隔夜：{overnight_txt}。")

    risks = []
    if ob_names:
        risks.append("超买：" + "、".join(ob_names) + "；高开优先止盈部分。")
    if weak_names:
        risks.append("弱势/破位：" + "、".join(weak_names) + "；反弹是减仓机会，不低吸。")
    risks.append("未提供持仓成本，不计算浮盈/仓位比例；请按自身成本与风险承受调整，不构成投资建议。")

    d = {
        "date": target, "mode": "guide",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "holdings_n": len(stocks),
        "market": {
            "indices": indices, "total_amount_yi": round(total_amount, 0),
            "overnight": overnight, "bias": bias,
            "data_note": (stocks[0]["qtime"] if stocks else ""),
        },
        "summary": summary,
        "summary_note": "",
        "news": [],
        "company_events": [],
        "sector_events": [],
        "risks_auto": risks,
        "risks_extra": [],
        "stocks": stocks,
        "stats": {"avg_chg": round(avg_chg, 2), "above20": above20, "count": cnt},
    }

    # 刷新时保留人工编辑字段
    old = jload(fp) if fp.exists() else None
    if old:
        om = {s.get("code"): s for s in old.get("stocks", [])}
        for s in stocks:
            o = om.get(s["code"], {})
            for k in ("ov_action", "ov_exec", "note"):
                if o.get(k):
                    s[k] = o[k]
        for k in ("news", "summary_note", "risks_extra", "company_events", "sector_events"):
            if old.get(k):
                d[k] = old[k]

    attach_premarket(d, target)
    ensure_events(d, target, holdings)
    attach_premarket_digest(d, target, refresh=True, holdings=holdings)
    jsave(fp, d)
    print(f"[holdings] 已生成护栏数据 {fp}")
    return d


# ---------------------------------------------------------------- render guide
def attach_costs(d):
    """把 holdings.json 的成本/股数挂到个股上，计算浮盈与 A 股市值。"""
    hm = {str(h.get("code")): h for h in load_holdings()}
    a_val = a_pnl = hk_val = 0.0
    missing = []
    for s in d.get("stocks", []):
        h = hm.get(str(s.get("code")), {})
        cost, shares = h.get("cost"), h.get("shares")
        if cost and shares:
            s["cost"] = cost
            s["shares"] = shares
            s["pnl_pct"] = round((s["price"] / cost - 1) * 100, 2)
            s["value"] = round(s["price"] * shares, 0)
            if str(s.get("code")) == "01810":
                hk_val += s["value"]
            else:
                a_val += s["value"]
                a_pnl += s["pnl_pct"] * s["value"]
        else:
            s["cost"] = s["shares"] = s["pnl_pct"] = s["value"] = None
            missing.append(s["name"])
    d["cost_stats"] = {
        "a_value": round(a_val, 0),
        "a_pnl": round(a_pnl / a_val, 2) if a_val else None,
        "hk_value": round(hk_val, 0),
        "missing": missing,
    }
    return d


CSS = """
:root{
  --bg:#f3f6f8;--bg2:#eef2f5;--card:#fff;--card2:#f7fafb;
  --text:#182430;--text2:#475563;--muted:#7a8794;
  --border:#e0e7ec;--border2:#cdd8e1;
  --accent:#0f766e;--accent2:#1f6feb;--green:#1e8449;--red:#c0392b;--gold:#b7791f;
  --shadow:0 2px 10px rgba(20,35,55,.05);--radius:14px;
}
html[data-theme="dark"]{
  --bg:#0d1117;--bg2:#111820;--card:#161d26;--card2:#1b2430;
  --text:#e6edf3;--text2:#b8c2cf;--muted:#8b96a5;
  --border:#2d3945;--border2:#3a4856;
  --accent:#2dd4bf;--accent2:#58a6ff;--green:#3fb950;--red:#f85149;--gold:#d29922;
  --shadow:0 2px 14px rgba(0,0,0,.35);
}
*{box-sizing:border-box} html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font-family:"Microsoft YaHei","PingFang SC","Noto Sans SC",system-ui,sans-serif;line-height:1.65;font-size:14px}
a{color:var(--accent2);text-decoration:none}
.wrap{max-width:1240px;margin:0 auto;padding:0 18px 70px}
.topbar{position:sticky;top:0;z-index:50;background:var(--bg);border-bottom:1px solid var(--border)}
.topbar-in{max-width:1240px;margin:auto;display:flex;align-items:center;gap:10px;padding:10px 18px;overflow-x:auto}
.logo{font-weight:900;letter-spacing:.5px;white-space:nowrap;color:var(--accent)}
.logo span{color:var(--text2);font-weight:600;font-size:12px;margin-left:6px}
.nav{margin-left:auto;display:flex;gap:2px;flex-wrap:nowrap;align-items:center}
.nav a{color:var(--text2);font-size:12.5px;padding:6px 10px;border-radius:8px;white-space:nowrap}
.nav a:hover{background:var(--card2);color:var(--accent2)}
.nav select{border:1px solid var(--border2);background:var(--card);color:var(--text2);border-radius:8px;padding:5px 8px;font-size:12.5px}
.theme-btn{margin-left:8px;border:1px solid var(--border2);background:var(--card);color:var(--text2);border-radius:20px;padding:5px 12px;cursor:pointer;font-size:12.5px;white-space:nowrap}
.theme-btn:hover{border-color:var(--accent2);color:var(--accent2)}
.hero{position:relative;margin-top:22px;padding:30px 30px 26px;border-radius:20px;overflow:hidden;color:#fff;background:linear-gradient(135deg,#0b1f2a 0%,#123c45 50%,#334155 100%);box-shadow:var(--shadow)}
.hero:after{content:"";position:absolute;right:-70px;top:-90px;width:300px;height:300px;border-radius:50%;background:rgba(255,255,255,.07)}
.hero:before{content:"";position:absolute;right:120px;bottom:-100px;width:220px;height:220px;border-radius:50%;background:rgba(45,212,191,.18)}
.hero h1{margin:0 0 6px;font-size:28px;letter-spacing:.5px;position:relative;z-index:1}
.hero h1 .code{font-size:14px;font-weight:500;color:#c9d6e2;margin-left:8px}
.hero .meta{color:#c9d6e2;font-size:12.8px;position:relative;z-index:1}
.hero .badges{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px;position:relative;z-index:1}
.badge{display:inline-flex;align-items:center;gap:6px;padding:6px 13px;border-radius:20px;font-size:13px;font-weight:700}
.badge.main{background:#0f766e;color:#fff}
.badge.warn{background:#b7791f;color:#fff}
.badge.score{background:#1f6feb;color:#fff;font-size:16px}
.badge.ghost{background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.22);font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:14px 0}
.kpi{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:11px 10px;text-align:center;box-shadow:var(--shadow)}
.kpi .v{font-size:19px;font-weight:850;color:var(--text);line-height:1.25}
.kpi .l{font-size:11px;color:var(--muted);margin-top:2px}
.up{color:var(--red)!important}.down{color:var(--green)!important}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:20px 22px;margin:14px 0;box-shadow:var(--shadow)}
.card h2{font-size:19px;margin:0 0 12px;padding-left:10px;border-left:4px solid var(--accent);line-height:1.3}
.card h3{font-size:14.5px;margin:16px 0 8px;color:var(--text2)}
.card p{margin:8px 0;color:var(--text2);font-size:13.3px}
.card ul{margin:6px 0;padding-left:20px;color:var(--text2);font-size:13.2px}
.card li{margin:4px 0}
.muted{color:var(--muted);font-size:12px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:900px){.kpis{grid-template-columns:repeat(3,1fr)}.grid2,.grid3{grid-template-columns:1fr}.hero h1{font-size:24px}.nav{display:none}}
.twrap{overflow-x:auto;margin:10px 0;border:1px solid var(--border);border-radius:10px}
table{width:100%;border-collapse:collapse;font-size:12.2px;min-width:1050px}
th{background:var(--card2);text-align:left;padding:8px 8px;border-bottom:1px solid var(--border2);color:var(--text2);font-weight:700;white-space:nowrap;position:sticky;top:0}
td{padding:7px 8px;border-bottom:1px solid var(--border);vertical-align:top;color:var(--text2)}
tr:last-child td{border-bottom:none}
tr:hover td{background:rgba(31,111,235,.05)}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tag{display:inline-block;font-size:11px;padding:2px 7px;border-radius:10px;background:rgba(31,111,235,.12);border:1px solid rgba(31,111,235,.35);color:var(--accent2);margin:1px 2px 1px 0;white-space:nowrap}
.tag.reduce{background:rgba(192,57,43,.12);border-color:rgba(192,57,43,.4);color:var(--red)}
.tag.trim{background:rgba(183,121,31,.14);border-color:rgba(183,121,31,.4);color:var(--gold)}
.tag.hold{background:rgba(15,118,110,.12);border-color:rgba(15,118,110,.4);color:var(--accent)}
.tag.watch{background:rgba(31,111,235,.10);border-color:rgba(31,111,235,.3);color:var(--accent2)}
.stock{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:12px 14px;box-shadow:var(--shadow)}
.stock h4{margin:0 0 4px;font-size:15px}
.stock .p{font-size:18px;font-weight:900}
.stock .m{font-size:11.5px;color:var(--muted)}
.stock p{font-size:12.3px;margin:6px 0;color:var(--text2)}
.stock.jz{border-top:4px solid var(--red)}
.stock.hd{border-top:4px solid var(--accent)}
.stock.ob{border-top:4px solid var(--gold)}
.stock.wt{border-top:4px solid var(--accent2)}
.callout{border-left:4px solid var(--gold);background:rgba(183,121,31,.08);padding:10px 14px;border-radius:8px;font-size:13px;color:var(--text2);margin:10px 0}
.callout.green{border-left-color:var(--green);background:rgba(30,132,73,.07)}
.callout.red{border-left-color:var(--red);background:rgba(192,57,43,.07)}
.callout.blue{border-left-color:var(--accent2);background:rgba(31,111,235,.07)}
.timeline{position:relative;margin:10px 0;padding-left:18px}
.timeline:before{content:"";position:absolute;left:4px;top:4px;bottom:4px;width:2px;background:var(--border2)}
.titem{position:relative;padding:7px 0 7px 14px}
.titem:before{content:"";position:absolute;left:-18px;top:14px;width:9px;height:9px;border-radius:50%;background:var(--accent);border:2px solid var(--card)}
.titem b{color:var(--text);font-size:13px}
.titem p{margin:2px 0;font-size:12.7px;color:var(--text2)}
.news{display:flex;gap:10px;padding:8px 0;border-bottom:1px dashed var(--border)}
.news:last-child{border-bottom:none}
.news .t{flex:none;font-size:11px;padding:1px 8px;border-radius:9px;background:rgba(31,111,235,.1);color:var(--accent2);height:20px;line-height:18px}
.index-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:900px){.index-grid{grid-template-columns:1fr}}
.icard{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:14px 16px;box-shadow:var(--shadow)}
.icard .d{font-weight:800;font-size:16px}
.icard .w{font-size:11.5px;color:var(--muted);margin-bottom:8px}
.icard .links{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
.btn{display:inline-block;font-size:12px;padding:4px 10px;border-radius:8px;border:1px solid var(--border2);color:var(--text2)}
.btn:hover{border-color:var(--accent2);color:var(--accent2)}
.btn.pri{background:rgba(31,111,235,.1);border-color:rgba(31,111,235,.4);color:var(--accent2)}
.btn.dis{opacity:.45;pointer-events:none}
.nav .btn{font-size:12px;padding:5px 9px;white-space:nowrap}
.score-val{font-size:22px;font-weight:900;color:var(--accent2)}
.month-links{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 12px}
.month-links a{font-size:12px;padding:3px 9px;border:1px solid var(--border2);border-radius:8px;color:var(--text2)}
.month-links a:hover{border-color:var(--accent2);color:var(--accent2)}
.sidebar{display:none}
@media(min-width:1280px){
  .sidebar{display:flex;flex-direction:column;position:fixed;left:0;top:49px;bottom:0;width:240px;z-index:40;
    background:var(--card);border-right:1px solid var(--border);padding:10px}
  .wrap{max-width:1240px;margin-left:calc(240px + max(0px,(100vw - 1480px)/2));margin-right:auto}
}
.sb-head{font-weight:800;font-size:13px;color:var(--text);padding:2px 6px 8px;display:flex;justify-content:space-between;align-items:center;gap:6px}
.sb-head a{font-size:11.5px;font-weight:600}
.sb-search{width:100%;box-sizing:border-box;margin:0 0 8px;padding:6px 9px;border:1px solid var(--border2);border-radius:8px;background:var(--bg2);color:var(--text);font-size:12px;outline:none}
.sb-search:focus{border-color:var(--accent2)}
.sb-list{flex:1;overflow-y:auto;padding-right:2px}
.sb-month{font-size:11px;color:var(--muted);padding:8px 6px 4px;font-weight:700;letter-spacing:.4px}
.sb-day{padding:5px 6px;border-radius:8px;margin-bottom:2px}
.sb-day:hover{background:var(--card2)}
.sb-day.cur{background:rgba(31,111,235,.08);box-shadow:inset 2px 0 0 var(--accent2)}
.sb-date{font-size:12px;font-weight:700;color:var(--text2);display:flex;justify-content:space-between;align-items:center}
.sb-date span{font-weight:400;color:var(--muted);font-size:10.5px}
.sb-links{display:flex;gap:5px;margin-top:3px}
.sb-btn{flex:1;text-align:center;font-size:11px;padding:3px 4px;border:1px solid var(--border2);border-radius:7px;color:var(--text2)}
.sb-btn:hover{border-color:var(--accent2);color:var(--accent2)}
.sb-btn.on{border-color:var(--accent2);background:rgba(31,111,235,.12);color:var(--accent2);font-weight:700}
.sb-btn.dis{opacity:.4;pointer-events:none}
.sb-foot{border-top:1px solid var(--border);padding-top:8px;margin-top:6px;display:flex;gap:8px;flex-wrap:wrap}
.pm-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media(max-width:900px){.pm-grid{grid-template-columns:1fr}}
.pm-chips{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0}
.pm-block{border:1px solid var(--border);border-radius:10px;padding:10px 12px;background:var(--card2)}
.pm-block h4{margin:0 0 6px;font-size:13px;color:var(--text)}
.pm-item{display:flex;gap:8px;padding:5px 0;border-bottom:1px dashed var(--border);font-size:12.3px;color:var(--text2);align-items:baseline}
.pm-item:last-child{border-bottom:none}
.pm-item .no{flex:none;width:20px;color:var(--muted);font-weight:700}
.pm-item .nm{flex:none;font-weight:700;color:var(--text);min-width:64px}
.pm-item .ex{margin-left:auto;white-space:nowrap;flex:none}
.bar-row{display:flex;align-items:center;gap:8px;margin:5px 0;font-size:12px;color:var(--text2)}
.bar-name{flex:none;width:84px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar-track{flex:1;display:block;height:14px;border-radius:5px;background:var(--bg2);overflow:hidden}
.bar-fill{display:block;height:100%;border-radius:5px;background:var(--red);opacity:.75}
.bar-n{flex:none;width:56px;text-align:right;color:var(--muted)}
.tier{display:flex;gap:10px;padding:7px 0;border-bottom:1px dashed var(--border);align-items:flex-start}
.tier:last-child{border-bottom:none}
.tier-lb{flex:none;font-weight:900;color:var(--red);font-size:14px;min-width:44px}
.tier-list{display:flex;flex-wrap:wrap;gap:6px;font-size:12px}
.ladder-chip{display:inline-flex;flex-direction:column;border:1px solid var(--border2);border-radius:8px;padding:4px 8px;background:var(--card)}
.ladder-chip b{font-size:12.5px}
.ladder-chip span{font-size:10.5px;color:var(--muted)}
.foot{margin-top:24px;border-top:1px dashed var(--border2);padding-top:14px;color:var(--muted);font-size:11.5px}
@media print{.topbar,.theme-btn,.sidebar{display:none}body{background:#fff}.card{break-inside:avoid;box-shadow:none}}
"""

JS = """
function applyTheme(t){
  document.documentElement.setAttribute('data-theme',t);
  const b=document.getElementById('themeBtn');
  if(b) b.textContent = t==='dark' ? '☀️ 白天' : '🌙 夜间';
  try{localStorage.setItem('holdings-theme',t)}catch(e){}
}
function toggleTheme(){applyTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark')}
function filterNav(q){const x=(q||'').trim();document.querySelectorAll('.sb-day').forEach(e=>{e.style.display=(!x||e.dataset.d.includes(x))?'block':'none'})}
(function(){let s='light';try{s=localStorage.getItem('holdings-theme')||'light'}catch(e){}applyTheme(s)})();
"""


def page(title, body, sidebar="", widget=""):
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>{CSS}</style>
</head>
<body>
{sidebar}
{body}
{widget}
<script>{JS}</script>
</body>
</html>"""


def data_dates(kind):
    pat = "guide_*.json" if kind == "guide" else "verify_*.json"
    dates = set()
    for p in DATA.glob(pat):
        m = re.search(r"(\d{4}-\d{2}-\d{2})", p.name)
        if m:
            dates.add(m.group(1))
    return sorted(dates, reverse=True)


def report_dates(kind):
    return data_dates(kind)


def build_sidebar(kind="", current=""):
    guides = set(data_dates("guide"))
    verifies = set(data_dates("verify"))
    dates = sorted(guides | verifies | ({current} if current else set()), reverse=True)
    weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    items, last_month = [], ""
    for d in dates:
        if d[:7] != last_month:
            items.append(f'<div class="sb-month">{d[:7]}</div>')
            last_month = d[:7]
        try:
            wd = weekdays[datetime.strptime(d, "%Y-%m-%d").weekday()]
        except Exception:
            wd = ""
        tags = ""
        if d in guides:
            tags += '<span class="muted" style="font-size:10.5px;margin-right:6px;color:var(--gold,#a5761f)">📋指引</span>'
        if d in verifies:
            tags += '<span class="muted" style="font-size:10.5px;color:var(--blue,#3d76a0)">🔍复盘</span>'
        items.append(
            f'<a class="sb-day{" cur" if d == current else ""}" data-d="{d}" href="index.html#d-{d}" '
            f'style="color:inherit;text-decoration:none">'
            f'<div class="sb-date">{d} <span>{wd}</span></div>'
            f'<div class="sb-links">{tags}</div></a>')
    return f"""
<aside class="sidebar">
  <div class="sb-head"><span>📓 投资日志（{len(dates)}）</span><a href="index.html">日志总览</a></div>
  <input class="sb-search" id="navSearch" placeholder="筛选日期，如 11-10" oninput="filterNav(this.value)">
  <div class="sb-list">{''.join(items) if items else '<p class="muted" style="padding:6px">暂无记录</p>'}</div>
</aside>"""


def _nav_data(kind, current):
    dates = report_dates(kind)
    if current not in dates:
        dates = sorted(dates + [current], reverse=True)
    i = dates.index(current)
    older = dates[i + 1] if i + 1 < len(dates) else None
    newer = dates[i - 1] if i - 1 >= 0 else None
    other_kind = "verify" if kind == "guide" else "guide"
    other_file = VERIFY_HTML if other_kind == "verify" else GUIDE_HTML
    other_label = "🔍 验证复盘页" if other_kind == "verify" else "📋 操作指引页"
    return {"dates": dates, "older": older, "newer": newer,
            "other_file": other_file.name, "other_label": other_label,
            "other_exists": other_file.exists()}


def related_nav(kind, current):
    n = _nav_data(kind, current)

    def a(d, txt):
        if d:
            return f'<a class="btn" href="index.html#d-{d}">{txt}</a>'
        return f'<span class="btn dis">{txt}</span>'

    other = (f'<a class="btn pri" href="{n["other_file"]}">{n["other_label"]}</a>'
             if n["other_exists"] else
             f'<span class="btn dis">{n["other_label"]}（未生成）</span>')
    return (f'<div class="links" style="display:flex;gap:10px;flex-wrap:wrap">'
            f'{a(n["older"], "← 前一日")}{a(n["newer"], "后一日 →")}{other}'
            f'<a class="btn" href="index.html">📓 投资日志</a></div>')


def topbar(title, subtitle, kind, current):
    n = _nav_data(kind, current)
    opts = "".join(
        f'<option value="index.html#d-{d}"{" selected" if d == current else ""}>{d}</option>'
        for d in n["dates"])

    def a(d, txt):
        if d:
            return f'<a class="btn" href="index.html#d-{d}">{txt}</a>'
        return f'<span class="btn dis">{txt}</span>'

    other = (f'<a class="btn pri" href="{n["other_file"]}">{n["other_label"]}</a>'
             if n["other_exists"] else
             f'<span class="btn dis">{n["other_label"]}</span>')
    return f"""
<div class="topbar"><div class="topbar-in">
  <div class="logo">{title}<span>{subtitle}</span></div>
  <div class="nav">
    <select onchange="location.href=this.value">{opts}</select>
    {a(n['older'], '← 前日')}{a(n['newer'], '后日 →')}{other}
    <a class="btn" href="index.html">📚 日志</a>
    <button class="theme-btn" id="themeBtn" onclick="toggleTheme()">🌙 夜间</button>
  </div>
</div></div>"""


# ---------------------------------------------------------------- render 盘前消息汇总
def _link(label, url):
    u = str(url or "")
    if not u.startswith("http"):
        return label
    safe = u.replace('"', "%22").replace("<", "%3C").replace(">", "%3E")
    return f'<a href="{safe}" target="_blank" rel="noopener">{label}</a>'


def _amt_cn(v):
    v = _fn(v)
    if abs(v) >= 1e8:
        return f"{v / 1e8:+.2f} 亿"
    return f"{v / 1e4:+.0f} 万"


def _pm_news_html(items):
    if not items:
        return '<p class="muted">暂无（快讯接口未返回或已过滤个股公告）。</p>'
    out = []
    for x in items or []:
        meta = " · ".join([z for z in (x.get("time") or "", x.get("source") or "") if z])
        meta_html = f' <span class="muted">{meta}</span>' if meta else ""
        out.append(f'<div class="news"><span class="t">{x.get("tag", "快讯")}</span>'
                   f'<div>{_link(x.get("text", ""), x.get("url"))}{meta_html}</div></div>')
    return "".join(out)


def _pm_notice_block(title, items, empty="无相关公告"):
    rows = "".join(
        f'<div class="pm-item"><span class="nm">{r.get("name", "")}</span>'
        f'<span>{_link(r.get("title", ""), r.get("url"))}</span>'
        f'<span class="ex muted">{r.get("date", "")}</span></div>'
        for r in (items or []))
    if not rows:
        rows = f'<p class="muted">{empty}</p>'
    return f'<div class="pm-block"><h4>{title}</h4>{rows}</div>'


def _pm_holder_block(holder):
    if not holder:
        return '<div class="pm-block"><h4>增减持（股东）</h4><p class="muted">数据未获取</p></div>'
    rows = ""
    for r in (holder.get("add") or []) + (holder.get("cut") or []):
        dcls = "up" if "增持" in (r.get("dir") or "") else "down"
        numv = r.get("num")
        num_txt = f"{numv:,.2f} 万股" if isinstance(numv, (int, float)) else "—"
        rate = r.get("rate")
        rate_txt = f"{abs(rate):.2f}%" if isinstance(rate, (int, float)) else "—"
        nm = r.get("name", "")
        if (r.get("holders") or 1) > 1:
            nm += f' <span class="muted">×{r.get("holders")}</span>'
        rows += (f'<tr><td>{nm}</td>'
                 f'<td class="{dcls}"><b>{r.get("dir", "")}</b></td>'
                 f'<td class="num">{num_txt}</td><td class="num">{rate_txt}</td>'
                 f'<td class="muted">{r.get("date", "")}</td></tr>')
    if not rows:
        rows = '<tr><td colspan="5" class="muted">近3日无股东增减持公告</td></tr>'
    head = f'增减持（股东） <span class="muted">增持 {holder.get("n_add", 0)} / 减持 {holder.get("n_cut", 0)}</span>'
    return ('<div class="pm-block"><h4>' + head + '</h4>'
            '<div class="twrap"><table style="min-width:420px">'
            '<tr><th>公司</th><th>方向</th><th>变动数量</th><th>变动比例</th><th>公告日</th></tr>'
            + rows + '</table></div></div>')


def _pm_global_html(groups):
    if not groups:
        return '<p class="muted">外盘数据待补充。</p>'
    blocks = []
    for g in groups:
        chips = ""
        for x in g.get("items") or []:
            chips += (f'<span class="tag">{x.get("name", "")} '
                      f'<b class="{cls(x.get("pct"))}">{fpct(x.get("pct"))}</b> '
                      f'<span class="muted">{f2(x.get("price"))}</span></span>')
        blocks.append(f'<div class="pm-block"><h4>{g.get("group", "")}</h4>'
                      f'<div class="pm-chips">{chips}</div></div>')
    return '<div class="pm-grid">' + "".join(blocks) + '</div>'


def _pm_ladder_html(lad):
    if not lad:
        return '<p class="muted">涨停池数据未获取（非交易日或接口失败）。</p>'
    n_zb = lad.get("n_zb")
    zb_txt = f'{n_zb} 家' if isinstance(n_zb, int) else "—"
    rate = lad.get("zb_rate")
    rate_txt = f"（炸板率 {rate}%）" if isinstance(rate, (int, float)) else ""
    sum_amt = lad.get("sum_amt_yi") or 0
    amt_chip = f'<span class="tag">涨停成交 {sum_amt} 亿</span>' if sum_amt else ""
    src = lad.get("source") or "东财"
    src_note = f'<p class="muted">涨停/炸板/跌停数据源：{src}。</p>' if src != "东财" else ""
    chips = (f'<div class="pm-chips">'
             f'<span class="tag">涨停 <b class="up">{lad.get("n_zt", 0)}</b> 家</span>'
             f'<span class="tag">炸板 <b>{zb_txt}</b>{rate_txt}</span>'
             f'<span class="tag">跌停 <b class="down">{lad.get("n_dt", 0)}</b> 家</span>'
             f'<span class="tag">最高 <b class="up">{lad.get("max_lb", 0)}</b> 板</span>'
             f'{amt_chip}</div>')
    tiers = ""
    for t in lad.get("tiers") or []:
        items = ""
        for s in t.get("stocks") or []:
            meta_parts = [s.get("ind") or ""]
            if s.get("fund"):
                meta_parts.append(f'封单 {s.get("fund") / 1e8:.1f}亿')
            meta_parts.append(f'首封 {s.get("fbt")}')
            if s.get("zt_days"):
                meta_parts.append(f'{s.get("zt_days")}日{s.get("zt_ct")}板')
            meta = " · ".join([m for m in meta_parts if m])
            items += (f'<span class="ladder-chip"><b>{s.get("name", "")} {s.get("code", "")}</b>'
                      f'<span>{meta}</span></span>')
        tiers += (f'<div class="tier"><div class="tier-lb">{t.get("lb")}板</div>'
                  f'<div class="tier-list">{items}</div></div>')
    tiers_html = ('<div class="pm-block"><h4>连板梯队</h4>' + tiers + '</div>'
                  if tiers else
                  '<div class="pm-block"><h4>连板梯队</h4><p class="muted">无 2 板及以上个股。</p></div>')
    first = lad.get("first_top") or []
    first_chips = "".join(
        f'<span class="tag">{s.get("name", "")} <span class="muted">{s.get("ind", "")}</span></span>'
        for s in first)
    first_html = (f'<div class="pm-block"><h4>首板 {lad.get("first_n", 0)} 家（封单前列）</h4>'
                  f'<div class="pm-chips">{first_chips}</div></div>') if first else ""

    def bars(rows):
        mx = max([r.get("n") or 0 for r in rows] or [0]) or 1
        out = ""
        for r in rows or []:
            w = (r.get("n") or 0) / mx * 100
            out += (f'<div class="bar-row"><span class="bar-name">{r.get("label", "")}</span>'
                    f'<span class="bar-track"><span class="bar-fill" style="width:{w:.1f}%"></span></span>'
                    f'<span class="bar-n">{r.get("n", 0)} 家</span></div>')
        return out or '<p class="muted">无</p>'

    dist = ('<div class="pm-grid">'
            f'<div class="pm-block"><h4>涨停分布 · 行业 Top10</h4>{bars(lad.get("dist_ind"))}</div>'
            f'<div class="pm-block"><h4>涨停分布 · 板数</h4>{bars(lad.get("dist_lb"))}</div>'
            '</div>')
    return src_note + chips + '<div class="pm-grid">' + tiers_html + first_html + '</div>' + dist


def _pm_lhb_html(lhb):
    if not lhb:
        return '<p class="muted">龙虎榜数据未获取（非交易日或接口失败）。</p>'

    def stock_tbl(title, rows):
        body = ""
        for r in rows or []:
            body += (f'<tr><td>{r.get("name") or r.get("code") or ""}</td>'
                     f'<td class="num {cls(r.get("net"))}"><b>{_amt_cn(r.get("net"))}</b></td></tr>')
        if not body:
            body = '<tr><td colspan="2" class="muted">无</td></tr>'
        return (f'<div class="pm-block"><h4>{title}</h4>'
                f'<div class="twrap"><table style="min-width:320px">'
                f'<tr><th>个股</th><th>净额</th></tr>{body}</table></div></div>')

    def seat_tbl(title, rows):
        body = ""
        for r in rows or []:
            alias = f' <span class="tag">{r.get("alias")}</span>' if r.get("alias") else ""
            body += (f'<tr><td>{r.get("seat") or ""}{alias}</td>'
                     f'<td class="num {cls(r.get("net"))}"><b>{_amt_cn(r.get("net"))}</b></td></tr>')
        if not body:
            body = '<tr><td colspan="2" class="muted">无</td></tr>'
        return (f'<div class="pm-block"><h4>{title}</h4>'
                f'<div class="twrap"><table style="min-width:360px">'
                f'<tr><th>营业部席位</th><th>净额</th></tr>{body}</table></div></div>')

    stock_chips = "".join(
        f'<span class="tag">{r.get("name", "")} <b class="{cls(r.get("net"))}">{_amt_cn(r.get("net"))}</b></span>'
        for r in (lhb.get("stock_buy") or []))
    stock_html = ('<div class="pm-block"><h4>龙虎榜个股 · 净买入 Top6</h4>'
                  f'<div class="pm-chips">{stock_chips}</div></div>') if stock_chips else ""
    return ('<p class="muted">数据日期：' + str(lhb.get("date", "")) +
            '（盘前可见的最近披露日）· 机构=“机构专用”席位；席位别名为市场俗称，仅供参考。</p>'
            '<div class="pm-grid">'
            + stock_tbl("机构席位 · 净买入 Top5", lhb.get("inst_buy"))
            + stock_tbl("机构席位 · 净卖出 Top5", lhb.get("inst_sell"))
            + seat_tbl("游资/营业部 · 净买入 Top5", lhb.get("seat_buy"))
            + seat_tbl("游资/营业部 · 净卖出 Top5", lhb.get("seat_sell"))
            + '</div>' + stock_html)


def _pm_high_html(nh):
    if not nh or not nh.get("rows"):
        return '<p class="muted">强势股池未返回新高标的。</p>'
    rows = ""
    for i, r in enumerate(nh.get("rows") or []):
        zt = f'{r.get("zt_days")}日{r.get("zt_ct")}板' if r.get("zt_days") else "—"
        rows += (f'<tr><td class="num">{i + 1}</td>'
                 f'<td><b>{r.get("name", "")}</b> <span class="muted">{r.get("code", "")}</span></td>'
                 f'<td>{r.get("ind", "")}</td><td class="num {cls(r.get("pct"))}">{fpct(r.get("pct"))}</td>'
                 f'<td class="num">{r.get("turn", "—")}%</td><td class="muted">{zt}</td></tr>')
    return ('<div class="twrap"><table style="min-width:560px">'
            '<tr><th>#</th><th>股票</th><th>行业</th><th>涨跌幅</th><th>换手</th><th>涨停统计</th></tr>'
            + rows + '</table></div>'
            f'<p class="muted">口径：东财强势股池（近60日有涨停记录、当日标记新高的活跃股），'
            f'含盘中创高后回落，非全市场新高扫描；数据日期 {nh.get("date", "")}。</p>')


def _pm_rank_html(hr):
    if not hr:
        return '<p class="muted">热榜数据未获取。</p>'

    def block(title, rows, chg_key):
        body = ""
        for r in rows or []:
            chg = r.get(chg_key)
            arrow = ""
            if isinstance(chg, (int, float)) and chg:
                ac = "up" if chg > 0 else "down"
                glyph = "↑" if chg > 0 else "↓"
                arrow = f'<span class="{ac}">{glyph}{abs(int(chg))}</span>'
            body += (f'<div class="pm-item"><span class="no">{r.get("rank", "")}</span>'
                     f'<span class="nm">{r.get("name", "")}</span>'
                     f'<span class="{cls(r.get("pct"))}">{fpct(r.get("pct"))}</span>'
                     f'<span class="ex">{arrow}</span></div>')
        if not body:
            body = '<p class="muted">无</p>'
        return f'<div class="pm-block"><h4>{title}</h4>{body}</div>'

    hits = hr.get("holdings_hits") or []
    hit_line = f'<p class="muted">持仓上榜：{"、".join(hits)}</p>' if hits else ""
    return ('<div class="pm-grid">'
            + block("东方财富人气榜 Top10（右侧为近7日热度变化）", hr.get("em"), "chg")
            + block("同花顺热榜 Top10（右侧为排名变化）", hr.get("ths"), "rank_chg")
            + '</div>' + hit_line)


def render_pm_digest(d):
    pg = d.get("pm_digest") or {}
    if not pg:
        return ('<div class="card" id="pm"><h2>二、盘前消息汇总</h2>'
                '<p class="muted">本页未生成盘前消息汇总（历史报告或接口失败）。'
                '运行 /holdings guide --refresh 重新生成。</p></div>')
    ann = pg.get("announcements") or {}
    data_date = pg.get("data_date") or d.get("date", "")
    generated = pg.get("generated_at", "")
    news_html = _pm_news_html(pg.get("hot_events"))
    ann_abnormal = _pm_notice_block("异常波动", ann.get("abnormal"), "无异常波动公告")
    ann_halt = _pm_notice_block("停复牌", ann.get("halt"), "无停复牌公告")
    ann_unusual = _pm_notice_block("交易异动", ann.get("unusual"), "无异动公告")
    ann_holder = _pm_holder_block(ann.get("holder"))
    global_html = _pm_global_html(pg.get("global"))
    ladder_html = _pm_ladder_html(pg.get("ladder"))
    lhb_html = _pm_lhb_html(pg.get("lhb"))
    high_html = _pm_high_html(pg.get("new_highs"))
    rank_html = _pm_rank_html(pg.get("hot_rank"))
    return f"""
  <div class="card" id="pm">
    <h2>二、盘前消息汇总 <span class="muted">（市场数据日期 {data_date} · 生成于 {generated}）</span></h2>
    <h3>1️⃣ 盘前热点事件</h3>
    {news_html}
    <h3>2️⃣ 公告精选 <span class="muted">（异常 · 停复牌 · 增减持 · 异动）</span></h3>
    <div class="pm-grid">
      {ann_abnormal}
      {ann_halt}
      {ann_unusual}
      {ann_holder}
    </div>
    <h3>3️⃣ 全球市场</h3>
    {global_html}
    <h3>4️⃣ 连板梯队与涨停分布</h3>
    {ladder_html}
    <h3>5️⃣ 机构席位与游资动向</h3>
    {lhb_html}
    <h3>6️⃣ 股价新高</h3>
    {high_html}
    <h3>7️⃣ 人气热榜</h3>
    {rank_html}
  </div>"""


def render_guide(d):
    d = attach_costs(d)
    date = d["date"]
    stocks = d.get("stocks", [])
    m = d.get("market", {})
    indices = m.get("indices", [])
    overnight = m.get("overnight", [])
    stats = d.get("stats", {})
    cnt = stats.get("count", {})
    avg = stats.get("avg_chg", 0)
    n = len(stocks)
    ix = indices[0] if indices else None

    def _alink(label, url):
        u = str(url or "")
        if not u.startswith("http"):
            return label
        safe = u.replace('"', "%22").replace("<", "%3C").replace(">", "%3E")
        return f'<a href="{safe}" target="_blank" rel="noopener">{label}</a>'

    def act_of(s):
        return s.get("ov_action") or s.get("action") or "hold"

    # 以最终动作（含人工覆写）重新统计，避免 KPI 与表格不一致
    cnt = {k: sum(1 for s in stocks if act_of(s) == k) for k in ACTION_META}

    # 事件聚合 + 个股最强催化（company_events 公告 + catalysts 非公告事件）
    company_events = d.get("company_events") or []
    catalysts = d.get("catalysts") or []
    events_all, _seen_ev = [], set()
    for e in list(company_events) + list(catalysts):
        e2 = _ev_cls(e)
        k = (str(e2.get("code", "")), _norm_title(e2.get("text", "")))
        if k in _seen_ev:
            continue
        _seen_ev.add(k)
        events_all.append(e2)
    events_all.sort(key=lambda e: (e.get("date", ""), _strength_rank(e.get("strength"))), reverse=True)
    cat_by = {}
    for e in events_all:
        nm = e.get("name") or e.get("code") or ""
        if not nm or e.get("category") == "其他":
            continue
        cur = cat_by.get(nm)
        if cur is None or _strength_rank(e.get("strength")) > _strength_rank(cur.get("strength")):
            cat_by[nm] = e

    def cat_badge(s):
        e = cat_by.get(s.get("name"))
        if not e:
            return ""
        return (f'<div class="m">⚡催化：{e.get("category","")}/{e.get("dir","")}'
                f'（{e.get("strength","")}·{e.get("window","")}）</div>')

    rows = []
    for s in stocks:
        act = act_of(s)
        label, tagcls = ACTION_META.get(act, ("持有", "tag hold"))
        reason = s.get("note") or s.get("reason", "")
        exec_txt = s.get("ov_exec") or s.get("exec", "")
        kdj = s.get("kdj") or []
        kdj_txt = "/".join(str(int(x)) for x in kdj) if kdj else "—"
        rows.append(f"""<tr>
<td><span class="{tagcls}">{label}</span></td>
<td><b>{s['name']}</b><br><span class="muted">{s['code']} · {s.get('sector','')}</span></td>
<td class="num">{f2(s.get('price'))}<br><span class="{cls(s.get('chg'))}">{fpct(s.get('chg'))}</span></td>
<td class="num">{f2(s.get('cost'))}<br><span class="{cls(s.get('pnl_pct'))}">{fpct(s.get('pnl_pct'))}</span></td>
<td class="num">{f2(s.get('pe'))} / {f2(s.get('pb'))}</td>
<td class="num">{f2(s.get('ma20'))} / {f2(s.get('ma60'))}</td>
<td class="num">{fpct(s.get('r20'))} / {fpct(s.get('r60'))}</td>
<td class="num">{f2(s.get('rsi'))} / {kdj_txt}</td>
<td class="num">{f2(s.get('support'))} / {f2(s.get('pressure'))}</td>
<td>{exec_txt}<br><span class="muted">{reason}</span></td>
</tr>""")

    action_rows = []
    for key in ("reduce", "trim", "hold", "watch"):
        names = "、".join(s["name"] for s in stocks if act_of(s) == key) or "—"
        label, tagcls = ACTION_META[key]
        action_rows.append(f'<tr><td><span class="{tagcls}">{label}</span></td><td>{names}</td></tr>')

    # 重点：弱势减仓 5 + 强势持有 3
    weak = [s for s in stocks if act_of(s) in ("reduce", "trim")]
    strong = [s for s in stocks if act_of(s) in ("hold", "watch")]
    weak_sorted = sorted(weak, key=lambda s: s.get("r20") if s.get("r20") is not None else 0)[:5]
    strong_sorted = sorted(strong, key=lambda s: s.get("r20") if s.get("r20") is not None else 0, reverse=True)[:3]
    cards = []
    for s in weak_sorted:
        act = act_of(s)
        css = "jz" if act == "reduce" else "ob"
        label = ACTION_META[act][0]
        cards.append(f"""<div class="stock {css}">
<h4>{s['name']} <span class="muted">{s['code']}</span></h4>
<div class="p {cls(s.get('chg'))}">{f2(s.get('price'))} / {fpct(s.get('chg'))}</div>
<div class="m">PE {f2(s.get('pe'))} · PB {f2(s.get('pb'))} · 市值 {f2(s.get('mcap'))} 亿{(' · 成本 ' + f2(s.get('cost')) + ' · 浮盈 ' + fpct(s.get('pnl_pct'))) if s.get('pnl_pct') is not None else ''}</div>{cat_badge(s)}
<p><b>动作：{label}。</b>{s.get('note') or s.get('reason','')}。{s.get('ov_exec') or s.get('exec','')}</p></div>""")
    for s in strong_sorted:
        act = act_of(s)
        css = "wt" if act == "watch" else "hd"
        label = ACTION_META[act][0]
        cards.append(f"""<div class="stock {css}">
<h4>{s['name']} <span class="muted">{s['code']}</span></h4>
<div class="p {cls(s.get('chg'))}">{f2(s.get('price'))} / {fpct(s.get('chg'))}</div>
<div class="m">PE {f2(s.get('pe'))} · PB {f2(s.get('pb'))} · 市值 {f2(s.get('mcap'))} 亿{(' · 成本 ' + f2(s.get('cost')) + ' · 浮盈 ' + fpct(s.get('pnl_pct'))) if s.get('pnl_pct') is not None else ''}</div>{cat_badge(s)}
<p><b>动作：{label}。</b>{s.get('note') or s.get('reason','')}。{s.get('ov_exec') or s.get('exec','')}</p></div>""")

    news = d.get("news") or []
    news_html = "".join(f'<div class="news"><span class="t">{x.get("tag","消息")}</span><div>{_alink(x.get("text",""), x.get("url"))}</div></div>' for x in news)
    if not news_html:
        news_html = '<p class="muted">尚未写入隔夜消息。运行 /holdings 后由 Claude 检索并写入 news 字段，再重渲染本页。</p>'

    ce_rows = "".join(
        f'<tr><td><b>{e.get("name","")}</b>{(" <span class=\'muted\'>" + str(e.get("code")) + "</span>") if e.get("code") else ""}</td>'
        f'<td><span class="tag">{e.get("category","其他")}</span></td>'
        f'<td class="{_dir_cls(e.get("dir"))}"><b>{e.get("dir","中性")}</b>/{e.get("strength","弱")}</td>'
        f'<td>{_alink(e.get("text",""), e.get("url"))}</td>'
        f'<td class="muted">{e.get("date","")}{(" · " + e.get("source","")) if e.get("source") else ""}</td></tr>'
        for e in events_all)
    if ce_rows:
        ce_html = ('<h3>公司公告与消息 <span class="muted">（近3个交易日实质事项，自动分类·含方向/强度）</span></h3>'
                   '<div class="twrap"><table style="min-width:820px">'
                   '<tr><th>公司</th><th>类型</th><th>方向/强度</th><th>内容</th><th>日期/来源</th></tr>' + ce_rows + '</table></div>')
    else:
        ce_html = ('<h3>公司公告与消息</h3><p class="muted">尚未写入。运行 /holdings 时须逐只核对近3日公告，'
                   '写入 company_events（无公告的公司不列）；新产品/管理层/收购等非公告事件写入 catalysts。</p>')

    if cat_by:
        cat_rows = "".join(
            f'<tr><td><b>{e.get("name","")}</b></td>'
            f'<td><span class="tag">{e.get("category","其他")}</span></td>'
            f'<td class="{_dir_cls(e.get("dir"))}"><b>{e.get("dir","中性")}</b></td>'
            f'<td>{e.get("strength","弱")}</td><td>{e.get("window","当日")}</td>'
            f'<td class="muted">{e.get("logic","")}</td></tr>'
            for e in sorted(cat_by.values(), key=lambda x: _strength_rank(x.get("strength")), reverse=True))
        cat_html = ('<h3>🎯 个股短期催化 <span class="muted">（每只持仓取最强事件：方向·强度·窗口·逻辑）</span></h3>'
                    '<div class="twrap"><table style="min-width:820px">'
                    '<tr><th>持仓</th><th>事件类型</th><th>方向</th><th>强度</th><th>窗口</th><th>短期催化逻辑</th></tr>'
                    + cat_rows + '</table></div>')
    else:
        cat_html = ('<h3>🎯 个股短期催化</h3><p class="muted">近期无重大事件；新产品/管理层/收购等非公告催化可由 Claude 检索后写入 catalysts。</p>')

    sector_events = d.get("sector_events") or []
    se_rows = "".join(
        f'<tr><td><b>{e.get("sector","")}</b></td><td>{_alink(e.get("text",""), e.get("url"))}</td>'
        f'<td class="muted">{e.get("date","")}{(" · " + e.get("source","")) if e.get("source") else ""}</td></tr>'
        for e in sector_events)
    if se_rows:
        se_html = ('<h3>行业政策与消息 <span class="muted">（按持仓行业分组）</span></h3>'
                   '<div class="twrap"><table style="min-width:720px">'
                   '<tr><th>行业</th><th>内容</th><th>日期/来源</th></tr>' + se_rows + '</table></div>')
    else:
        se_html = ('<h3>行业政策与消息</h3><p class="muted">尚未写入。按持仓行业分组核对当日政策/消息，'
                   '写入 sector_events（无重大亦须注明）。</p>')

    risks = list(d.get("risks_auto") or []) + list(d.get("risks_extra") or [])
    risks_html = "".join(f"<li>{r}</li>" for r in risks)

    ov_html = "".join(
        f'<span class="tag">{g["name"]} <b class="{cls(g.get("pct"))}">{g["pct"]:+.2f}%</b></span>'
        for g in overnight[:8]) or '<span class="muted">隔夜数据待补充</span>'

    summary = d.get("summary", "")
    summary = re.sub(
        r"组合 \d+ 只：\d+ 减仓、\d+ 反弹减、\d+ 持有、\d+ 观察",
        f"组合 {n} 只：{cnt['reduce']} 减仓、{cnt['trim']} 反弹减、{cnt['hold']} 持有、{cnt['watch']} 观察",
        summary, count=1)
    note = d.get("summary_note", "")
    cs = d.get("cost_stats") or {}
    cost_txt = ""
    if cs.get("a_value"):
        miss = "、".join(cs.get("missing") or [])
        cost_txt = (f" 已录成本：A股市值 {cs['a_value'] / 1e4:,.1f} 万元，"
                    f"加权浮盈 {cs['a_pnl']:+.2f}%；"
                    + (f"未录成本：{miss}（不计算浮盈）。" if miss else ""))
    ix_line = ""
    if ix:
        ix_line = (f"上证 {f2(ix.get('close'))}（{fpct(ix.get('chg'))}），"
                   f"MA20 {f2(ix.get('ma20'))}、支撑 {f2(ix.get('support'))}、压力 {f2(ix.get('pressure'))}；"
                   f"沪深成交 {m.get('total_amount_yi', 0):,.0f} 亿。")

    issues = guide_gate_issues(d)
    try:
        days_old = (datetime.now().date() - datetime.strptime(date, "%Y-%m-%d").date()).days
    except ValueError:
        days_old = 99
    gate_html = ""
    if issues and abs(days_old) <= 7:
        gate_html = ('<div class="callout red" id="datagate"><b>⚠️ 数据不完整（自动检查未通过）：</b>'
                     + "；".join(issues) + f'。请补写 data/guide_{date}.json 后重跑本脚本；'
                     '补全前不要据此操作。</div>')

    # ---- 盘前外盘与传导（合并自原 /premarket）----
    pm = d.get("premarket") or {}
    gap = pm.get("gap") or {}
    chips = []
    for a in (pm.get("asset_impact") or [])[:10]:
        chips.append(f'<span class="tag">{a.get("asset","")} <b>{a.get("move","")}</b></span>')
    if not chips:
        chips = [f'<span class="tag">{g["name"]} <b class="{cls(g.get("pct"))}">{g["pct"]:+.2f}%</b></span>'
                 for g in (overnight or [])[:10]]
    chips_html = "".join(chips) or '<span class="muted">外盘数据待补充</span>'
    gap_html = ""
    if gap:
        gap_html = (f'<div class="callout blue"><b>开盘情景：</b>外盘{gap.get("tone","分化")}'
                    f'（bias {gap.get("bias")}，预估缺口 {gap.get("gap"):+.2f}%）；'
                    f'高开 {gap.get("up")}% / 平开 {gap.get("flat")}% / 低开 {gap.get("down")}%。'
                    f'{gap.get("note","")}</div>')
    summ = pm.get("global_summary") or ""
    summ_html = f'<div class="callout green"><b>隔夜综述：</b>{summ}</div>' if summ else ""
    imp_rows = ""
    for s in stocks:
        imp = s.get("ov_impact") or ""
        if not imp:
            continue
        label = ACTION_META.get(act_of(s), ("持有", ""))[0]
        imp_rows += (f'<tr><td><b>{s["name"]}</b><br><span class="muted">{s.get("sector","")}</span></td>'
                     f'<td>{imp}</td><td>{label}</td></tr>')
    imp_html = ('<h3>持仓隔夜影响 <span class="muted">（外盘→持仓传导）</span></h3>'
                '<div class="twrap"><table style="min-width:640px">'
                '<tr><th>持仓</th><th>隔夜影响</th><th>盘前动作</th></tr>' + imp_rows + '</table></div>') if imp_rows else ""
    cal = pm.get("calendar") or []
    cal = [c for c in cal if str(c.get("date", "")) >= date] or cal
    cal_rows = "".join(
        f'<tr><td class="muted">{c.get("date","")}</td><td><span class="tag">{c.get("importance","")}</span></td>'
        f'<td>{c.get("event","")}</td><td class="muted">{c.get("market_effect","")}</td></tr>'
        for c in cal[:8])
    cal_html = ('<h3>事件日历 <span class="muted">（今日及近期，高优先级）</span></h3>'
                '<div class="twrap"><table style="min-width:760px">'
                '<tr><th>日期</th><th>级别</th><th>事件</th><th>市场影响</th></tr>' + cal_rows + '</table></div>') if cal_rows else ""
    rk = pm.get("risks") or []
    rk_html = ('<h3>隔夜与事件风险</h3><ul>' + "".join(f"<li>{r}</li>" for r in rk[:5]) + '</ul>') if rk else ""
    deep_summ = pm.get("deep_summary") or ""
    amap = pm.get("a_share_map") or []
    am_rows = "".join(
        f'<tr><td><b>{a.get("sector","")}</b></td><td>{a.get("direction","")}</td>'
        f'<td>{a.get("logic","")}</td><td class="muted">{a.get("key_stocks","")}</td></tr>' for a in amap)
    pol = pm.get("policy") or []
    pol_html = "".join(f'<li><b>{(p.get("title") or "")[:60]}</b> — {p.get("effect","")}</li>' for p in pol) if pol else ""
    geo = pm.get("geopolitics") or []
    geo_html = "".join(f'<li><b>{(g.get("title") or "")[:50]}</b> — {g.get("impact","")}</li>' for g in geo) if geo else ""
    deep_html = ""
    if deep_summ or am_rows or pol_html or geo_html:
        am_html = ('<div class="twrap"><table style="min-width:780px">'
                   '<tr><th>板块</th><th>方向</th><th>传导逻辑</th><th>相关个股</th></tr>'
                   + am_rows + '</table></div>') if am_rows else ""
        deep_html = ('<details style="margin-top:10px"><summary><b>深度传导（美债/美联储/官员/科技领袖/地缘政策）</b></summary>'
                     + (f'<p>{deep_summ}</p>' if deep_summ else "")
                     + (f'<h3>政策要点</h3><ul>{pol_html}</ul>' if pol_html else "")
                     + (f'<h3>地缘</h3><ul>{geo_html}</ul>' if geo_html else "")
                     + am_html + '</details>')
    note_pm = ""
    if not pm.get("ov_available"):
        note_pm = ('<div class="callout red"><b>提示：</b>今日暂无 overnight 深度数据，事件日历/政策地缘/深度传导留空；'
                   f'运行 /holdings 时由 Claude 写入 <code>data/overnight_{date}.json</code>'
                   f'（或沿用旧 A股盘前观察/overnight/{date}.json）。</div>')
    premarket_html = (f'<div class="callout"><b>外盘速览：</b>{chips_html}</div>'
                      + gap_html + summ_html + imp_html + cal_html + rk_html + deep_html + note_pm)

    pm_html = render_pm_digest(d)
    body = topbar("持仓操作指引", f"{date} · 盘前", "guide", date) + f"""
<div class="wrap">
  {gate_html}
  <div class="hero">
    <h1>持仓操作指引 <span class="code">{date} · {n} 只</span></h1>
    <div class="meta">数据截至 {m.get('data_note') or d.get('generated_at','')} · 生成于 {d.get('generated_at','')} · holdings_guide.py</div>
    <div class="badges">
      <span class="badge main">{m.get('bias','')}</span>
      <span class="badge ghost">减仓/反弹减 {cnt.get('reduce',0)+cnt.get('trim',0)} 只</span>
      <span class="badge ghost">隔夜：{ov_html}</span>
    </div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="v">{n} 只</div><div class="l">持仓数量</div></div>
    <div class="kpi"><div class="v {cls(avg)}">{fpct(avg)}</div><div class="l">最近交易日均值</div></div>
    <div class="kpi"><div class="v">{cnt.get('reduce',0)} / {cnt.get('trim',0)} / {cnt.get('hold',0)} / {cnt.get('watch',0)}</div><div class="l">减仓/反弹减/持有/观察</div></div>
    <div class="kpi"><div class="v">{f2(ix.get('close') if ix else None)}</div><div class="l">上证指数</div></div>
    <div class="kpi"><div class="v">{f2(ix.get('ma20') if ix else None)}</div><div class="l">上证 MA20</div></div>
    <div class="kpi"><div class="v">{m.get('total_amount_yi', 0):,.0f} 亿</div><div class="l">沪深成交额</div></div>
  </div>

  <div class="card" id="summary">
    <h2>一、今日总基调</h2>
    <div class="grid2">
      <div>
        <div class="callout blue"><b>大盘：</b>{ix_line} {m.get('bias','')}。</div>
        <div class="callout red"><b>组合结构：</b>{summary} {note}{cost_txt}</div>
      </div>
      <div>
        <h3>今日动作分布</h3>
        <div class="twrap"><table style="min-width:420px">
          <tr><th>动作</th><th>持仓</th></tr>{''.join(action_rows)}
        </table></div>
      </div>
    </div>
    <div class="callout green"><b>一句话：</b>高开不追，先处理超买/弱势（减仓名单），强势股回踩支撑再考虑低吸；成交不足或指数失守 MA20 时，减仓优先于加仓。</div>
  </div>

  {pm_html}

  <div class="card">
    <h2>三、盘前外盘、隔夜与公司公告 <span class="muted">（含原盘前观察要点）</span></h2>
    {premarket_html}
    <h3>隔夜与宏观</h3>
    {news_html}
    {ce_html}
    {cat_html}
    {se_html}
  </div>

  <div class="card" id="table">
    <h2>四、逐股操作指引（{n} 只）</h2>
    <p class="muted">价格为最近交易日收盘/最新价；支撑=最近下方均线或20日低点，压力=最近上方均线或20日高点；止损=支撑下方约1.5%。成本/股数来自 holdings.json 手工录入，未录入成本的不计算浮盈；不构成投资建议。</p>
    <div class="twrap"><table>
      <tr><th>动作</th><th>名称/代码</th><th>现价/涨跌</th><th>成本/浮盈</th><th>PE/PB</th><th>MA20/MA60</th><th>20日/60日</th><th>RSI/KDJ</th><th>支撑/压力</th><th>执行</th></tr>
      {''.join(rows)}
    </table></div>
  </div>

  <div class="card">
    <h2>五、重点个股</h2>
    <div class="grid3">{''.join(cards)}</div>
  </div>

  <div class="card" id="exec">
    <h2>六、今日执行清单</h2>
    <div class="timeline">
      <div class="titem"><b>9:15–9:25 集合竞价</b><p>高开 &gt;3% 的持仓可先减 1/3（重点看超买名单）；高开 &lt;0.5% 观望，不追。</p></div>
      <div class="titem"><b>9:30–9:45 不交易</b><p>让高开情绪释放；弱势股低开不抄底，强势股高开不追。</p></div>
      <div class="titem"><b>9:45–10:00 确认方向</b><p>上证站稳 MA20（{f2(ix.get('ma20') if ix else None)}）且量能放大：持有强势、回踩支撑低吸；失守支撑（{f2(ix.get('support') if ix else None)}）：按减仓名单执行。</p></div>
      <div class="titem"><b>10:30 看情绪</b><p>涨停家数少、炸板率高 → 不追题材；高 beta（算力/锂电）不加大仓位。</p></div>
      <div class="titem"><b>14:30–15:00 尾盘执行</b><p>按支撑/止损执行；不把减仓拖到次日；有重大事件（CPI/议息）前留部分现金。</p></div>
    </div>
    <div class="callout green"><b>仓位原则：</b>以"减弱势、留强势、等回踩"为主；单笔止损约 -7%，A股 T+1，买入前想好次日应对。</div>
  </div>

  <div class="card">
    <h2>七、风险提示</h2>
    <div class="grid2">
      <div><h3>技术/组合风险</h3><ul>{risks_html}</ul></div>
      <div><h3>事件风险</h3><ul><li>关注今日国内政策、海外数据与地缘事件（由 Claude 检索后补入 news）。</li><li>超买股高开止盈、弱势股反弹减仓，均以支撑/止损为前提。</li></ul></div>
    </div>
  </div>

  <div class="card">
    <h2>八、报告导航</h2>
    {related_nav("guide", date)}
    <p class="muted">同一天的操作指引与验证复盘并排归档；收盘后点「🎯 当日复盘」查看触发与评分，或从索引页按日期/月份检索。</p>
  </div>

  <div class="foot">
    数据：腾讯财经（{m.get('data_note') or ''}，前复权）· 持仓清单：holdings.json · 护栏数据：data/guide_{date}.json<br>
    本报告为操作情景推演，不构成投资建议。输出目录：{BASE}
  </div>
</div>"""
    return page(f"持仓操作指引 · {date}", body, build_sidebar("guide", date),
                task_widget({"task": "holdings_guide", "date": date, "refresh": True,
                             "auto_date": True, "title": "持仓操作指引"}))


# ---------------------------------------------------------------- build verify
def find_row(rows, target):
    for i, r in enumerate(rows):
        if r["date"] == target:
            return i
    return None


def judge_verify(s, a):
    act = s.get("ov_action") or s.get("action") or "hold"
    trim = s.get("trim")
    stop = s.get("stop")
    sup = s.get("support")
    chg, high, low, close = a.get("chg") or 0, a["high"], a["low"], a["close"]

    if act in ("reduce", "trim") and trim:
        if high >= trim:
            edge = (trim / close - 1) * 100
            if edge >= 0.3:
                v = f"✅ 触发且有效：减仓价 {trim:.2f} 高于收盘 {edge:.1f}%"
            elif edge >= -0.5:
                v = f"✅ 触发，基本持平（收盘 {chg:+.2f}%）"
            else:
                v = f"⚠ 触发，但收盘更高（{edge:+.1f}%），减仓偏早"
        elif chg <= 0:
            v = f"方向正确，但卖点未到（最高 {high:.2f} < {trim:.2f}），未成交"
        else:
            v = "强势上行，未触发卖点，无损失"
    elif act == "hold":
        if sup and close < sup:
            v = f"⚠ 收盘跌破支撑 {sup:.2f}，持有条件失效，应转减仓复核"
        elif chg > 0.3:
            v = f"✅ 持有正确（{chg:+.2f}%）"
        elif chg >= -0.5:
            v = f"持有，基本持平（{chg:+.2f}%）"
        else:
            v = f"持有，回撤 {chg:+.2f}%"
    else:
        if sup and close < sup:
            v = f"⚠ 跌破支撑 {sup:.2f}，观察转弱"
        elif chg > 0:
            v = f"观察未动，{chg:+.2f}%"
        else:
            v = f"观察未动（{chg:+.2f}%）"
    if act in ("hold", "watch") and trim and high >= trim and close < trim:
        v += f"；盘中触及压力 {trim:.2f}，可减 1/3"
    if stop and low <= stop:
        v += f"；⛔ 盘中跌破止损 {stop:.2f}"
    return v


def build_verify(target, refresh=False):
    fp = DATA / f"verify_{target}.json"
    if fp.exists() and not refresh:
        print(f"[holdings] 已存在 {fp.name}，直接渲染（--refresh 可重新验证）")
        return jload(fp)

    gfp = DATA / f"guide_{target}.json"
    g = jload(gfp)
    if not g:
        raise SystemExit(f"[holdings] 缺少 {gfp}\n请先运行：py holdings_guide.py guide {target}（或导入当日护栏 JSON）")

    q_now = fetch_quotes([sym(s["code"]) for s in g.get("stocks", [])])
    stocks = []
    for s in g.get("stocks", []):
        rows = fetch_kline_symbol(sym(s["code"]), 40)
        idx = find_row(rows, target)
        q = parse_quote(q_now.get(sym(s["code"]))) if q_now.get(sym(s["code"])) else None
        if idx is None:
            if q and target == datetime.now().date().isoformat() and q.get("price"):
                prev = q.get("prev_close") or s.get("price")
                a = {"open": q.get("open"), "high": q.get("high"), "low": q.get("low"),
                     "close": q.get("price"), "prev_close": prev}
            else:
                print(f"[WARN] {s['name']} 无 {target} 行情，跳过")
                continue
        else:
            r = rows[idx]
            prev = rows[idx - 1]["close"] if idx > 0 else (s.get("price") or r["open"])
            a = {"open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"], "prev_close": prev}
        a["chg"] = round((a["close"] / a["prev_close"] - 1) * 100, 2) if a["prev_close"] else None
        a["gap"] = round((a["open"] / a["prev_close"] - 1) * 100, 2) if a.get("open") and a["prev_close"] else None
        a["o2c"] = round((a["close"] / a["open"] - 1) * 100, 2) if a.get("open") else None

        trig = {
            "trim_hit": bool(s.get("trim") and a["high"] >= s["trim"]),
            "stop_hit": bool(s.get("stop") and a["low"] <= s["stop"]),
            "support_broken": bool(s.get("support") and a["close"] < s["support"]),
            "add_hit": bool(s.get("support") and a["low"] <= s["support"] * 1.005),
        }
        stocks.append({
            "code": s["code"], "name": s["name"], "sector": s.get("sector", ""),
            "action": s.get("ov_action") or s.get("action"),
            "trim": s.get("trim"), "support": s.get("support"), "stop": s.get("stop"),
            "actual": a, "trigger": trig, "verdict": judge_verify(s, a),
            "note": "",
        })
        time.sleep(0.05)

    # 指数验证
    market_actual = []
    for gi in g.get("market", {}).get("indices", []):
        rows = fetch_kline_symbol(gi["sym"], 60)
        idx = find_row(rows, target)
        if idx is None:
            continue
        r = rows[idx]
        prev = rows[idx - 1]["close"] if idx > 0 else r["open"]
        a = {"open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"],
             "chg": round((r["close"] / prev - 1) * 100, 2),
             "o2c": round((r["close"] / r["open"] - 1) * 100, 2)}
        ma20 = gi.get("ma20")
        if ma20 and a["close"] < ma20 and a["high"] < ma20:
            verdict = "未触及/未收复 MA20，弱势判断应验"
        elif ma20 and a["close"] >= ma20:
            verdict = "站上 MA20，强于指引预期"
        elif ma20:
            verdict = "盘中触及但未站稳 MA20"
        else:
            verdict = "未记录 MA20"
        market_actual.append({**gi, "actual": a, "verdict": verdict})

    # 分组
    def group_avg(keys):
        vals = [s["actual"]["chg"] for s in stocks if s["action"] in keys and s["actual"].get("chg") is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    groups = [
        {"label": "减仓", "avg": group_avg(["reduce"])},
        {"label": "反弹减", "avg": group_avg(["trim"])},
        {"label": "持有", "avg": group_avg(["hold"])},
        {"label": "观察", "avg": group_avg(["watch"])},
        {"label": "组合合计", "avg": group_avg(["reduce", "trim", "hold", "watch"])},
    ]

    chgs = [s["actual"]["chg"] for s in stocks if s["actual"].get("chg") is not None]
    avg_all = round(sum(chgs) / len(chgs), 2) if chgs else 0
    below_open = sum(1 for s in stocks if s["actual"].get("o2c") is not None and s["actual"]["o2c"] < 0)
    trims = [s for s in stocks if s["action"] in ("reduce", "trim") and s.get("trim")]
    trim_hits = sum(1 for s in trims if s["trigger"]["trim_hit"])
    stops_hit = sum(1 for s in stocks if s["trigger"]["stop_hit"])
    hold_breaks = [s["name"] for s in stocks if s["action"] in ("hold", "watch") and s["trigger"]["support_broken"]]
    avg_o2c = round(sum(s["actual"]["o2c"] for s in stocks if s["actual"].get("o2c") is not None) / max(1, len(stocks)), 2)

    # 评分
    primary = market_actual[0] if market_actual else None
    if primary:
        pa = primary["actual"]
        if primary.get("ma20") and pa["close"] < primary["ma20"] and pa["o2c"] < 0:
            market_score = 9.0
        elif primary.get("ma20") and pa["close"] < primary["ma20"]:
            market_score = 8.0
        elif pa["o2c"] < -0.3:
            market_score = 8.0
        elif primary.get("ma20") and pa["close"] >= primary["ma20"] and pa["o2c"] > 0:
            market_score = 9.0
        else:
            market_score = 7.0
    else:
        market_score = 8.0

    weak_avg = group_avg(["reduce", "trim"])
    strong_avg = group_avg(["hold", "watch"])
    if weak_avg is not None and strong_avg is not None:
        diff = strong_avg - weak_avg
        group_score = 8.5 if diff >= 0.5 else (8.0 if diff >= 0 else (7.0 if diff >= -0.5 else 6.0))
    else:
        group_score = 7.5

    hit_rate = trim_hits / len(trims) if trims else 0
    trigger_score = round(4 + 6 * hit_rate, 1) if trims else 7.0

    risk_score = min(10.0, max(3.0, 9.0 - 2.0 * stops_hit - 0.5 * len(hold_breaks)))
    total = round(0.30 * market_score + 0.30 * group_score + 0.25 * trigger_score + 0.15 * risk_score, 1)

    summary = (f"组合 {len(stocks)} 只当日均值 {avg_all:+.2f}%；{below_open}/{len(stocks)} 只收盘低于开盘"
               f"（自开盘均值 {avg_o2c:+.2f}%）；减仓类触发 {trim_hits}/{len(trims)}；止损击穿 {stops_hit} 只。")
    if avg_o2c < -0.3:
        summary += " 高开低走，指引的『不追高开』应验。"
    elif avg_all > 0.3:
        summary += " 组合走强，弱化减仓是对的但节奏偏保守。"
    else:
        summary += " 组合分化，按个股支撑/压力执行。"

    imps = []
    if hold_breaks:
        imps.append(f"『{'、'.join(hold_breaks)}』收盘跌破支撑但指引未附止损动作——持有档应统一附『破位减半仓复核』条件。")
    if trims and hit_rate < 0.5:
        imps.append(f"减仓触发率 {trim_hits}/{len(trims)}：弱势股卖点偏高，建议增加『9:35 前不创新高则开盘价附近减半』的应急规则。")
    if avg_o2c < -0.5:
        imps.append(f"若 9:30 追买组合，平均 {avg_o2c:+.2f}%——高开窗口应以减仓为主，不应追。")
    imps.append("超卖≠见底：J/RSI 超卖信号需等价格止跌企稳后使用，单用超卖抄底失败率高。")

    d = {
        "date": target, "mode": "verify",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "guide_file": gfp.name,
        "market": {"guide_bias": g.get("market", {}).get("bias", ""), "indices": market_actual},
        "stocks": stocks,
        "groups": groups,
        "stats": {"avg": avg_all, "avg_o2c": avg_o2c, "below_open": below_open,
                  "trim_total": len(trims), "trim_hit": trim_hits,
                  "stops_hit": stops_hit, "hold_breaks": hold_breaks},
        "score": {"market": market_score, "group": group_score, "trigger": trigger_score,
                  "risk": risk_score, "total": total},
        "score_override": None,
        "summary": summary,
        "summary_note": "",
        "improvements": imps,
        "improvements_extra": [],
    }

    # 刷新时保留人工批注
    old = jload(fp) if fp.exists() else None
    if old:
        om = {s.get("code"): s for s in old.get("stocks", [])}
        for s in stocks:
            note = om.get(s["code"], {}).get("note")
            if note:
                s["note"] = note
        for k in ("summary_note", "improvements_extra"):
            if old.get(k):
                d[k] = old[k]
        if old.get("score_override") is not None:
            d["score_override"] = old["score_override"]

    jsave(fp, d)
    print(f"[holdings] 已生成验证数据 {fp}")
    return d


# ---------------------------------------------------------------- render verify
def render_verify(d):
    date = d["date"]
    stocks = d.get("stocks", [])
    st = d.get("stats", {})
    score = d.get("score", {})
    total = d.get("score_override") or score.get("total", "—")
    summary = d.get("summary", "")
    note = d.get("summary_note", "")

    rows = []
    for s in stocks:
        a = s["actual"]
        trig = s["trigger"]
        label, tagcls = ACTION_META.get(s["action"], ("持有", "tag hold"))
        flags = []
        if trig.get("trim_hit"):
            flags.append("✅触及减仓")
        if trig.get("stop_hit"):
            flags.append("⛔破止损")
        if trig.get("support_broken"):
            flags.append("⚠破支撑")
        flag_txt = " · ".join(flags) if flags else "未触发"
        rows.append(f"""<tr>
<td><span class="{tagcls}">{label}</span></td>
<td><b>{s['name']}</b><br><span class="muted">{s['code']}</span></td>
<td class="num">{f2(a.get('open'))} → {f2(a.get('close'))}</td>
<td class="num {cls(a.get('chg'))}">{fpct(a.get('chg'))}</td>
<td class="num">{f2(a.get('high'))} / {f2(a.get('low'))}</td>
<td class="num">{fpct(a.get('gap'))}</td>
<td>{flag_txt}</td>
<td>{s.get('verdict','')}{('<br><span class="muted">' + s['note'] + '</span>') if s.get('note') else ''}</td>
</tr>""")

    mrows = []
    for mi in d.get("market", {}).get("indices", []):
        a = mi["actual"]
        mrows.append(f"""<tr>
<td><b>{mi['name']}</b></td>
<td class="num">{f2(mi.get('close'))} · MA20 {f2(mi.get('ma20'))}</td>
<td class="num">{f2(a.get('open'))} → {f2(a.get('close'))}</td>
<td class="num {cls(a.get('chg'))}">{fpct(a.get('chg'))}</td>
<td class="num">{fpct(a.get('o2c'))}（自开盘）</td>
<td>{mi.get('verdict','')}</td>
</tr>""")
    if not mrows:
        mrows.append('<tr><td colspan="6" class="muted">当日指引未记录大盘护栏（历史导入），本项按中性计分。</td></tr>')

    grows = []
    for gg in d.get("groups", []):
        grows.append(f'<tr><td>{gg["label"]}</td><td class="num {cls(gg.get("avg"))}">{fpct(gg.get("avg"))}</td></tr>')

    score_rows = [
        ("大盘/量能判断", "30%", score.get("market"), "高开低走、指数相对 MA20 的方向是否应验"),
        ("个股分组方向", "30%", score.get("group"), "减仓组是否跑输持有组（差值越大越好）"),
        ("触发价可执行性", "25%", score.get("trigger"), "减仓价是否在当日波动内触达并优于收盘"),
        ("风控/止损", "15%", score.get("risk"), "止损击穿数、持有股破支撑数"),
    ]
    score_html = "".join(
        f'<tr><td>{n}</td><td class="num">{w}</td><td class="num"><b>{v if v is not None else "—"}</b></td><td>{desc}</td></tr>'
        for n, w, v, desc in score_rows)

    imps = list(d.get("improvements") or []) + list(d.get("improvements_extra") or [])
    imps_html = "".join(f"<li>{x}</li>" for x in imps)

    body = topbar("持仓验证复盘", f"{date} · 盘后", "verify", date) + f"""
<div class="wrap">
  <div class="hero">
    <h1>持仓验证复盘 <span class="code">{date}</span></h1>
    <div class="meta">生成于 {d.get('generated_at','')} · 对照 {d.get('guide_file','')} · holdings_guide.py</div>
    <div class="badges">
      <span class="badge score">综合评分 {total} / 10</span>
      <span class="badge ghost">组合均值 {fpct(st.get('avg'))}</span>
      <span class="badge ghost">减仓触发 {st.get('trim_hit',0)}/{st.get('trim_total',0)}</span>
      <span class="badge ghost">止损击穿 {st.get('stops_hit',0)}</span>
    </div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="v {cls(st.get('avg'))}">{fpct(st.get('avg'))}</div><div class="l">组合当日均值</div></div>
    <div class="kpi"><div class="v">{st.get('below_open',0)} / {len(stocks)}</div><div class="l">收盘低于开盘</div></div>
    <div class="kpi"><div class="v">{fpct(st.get('avg_o2c'))}</div><div class="l">自开盘平均</div></div>
    <div class="kpi"><div class="v">{st.get('trim_hit',0)} / {st.get('trim_total',0)}</div><div class="l">减仓触发</div></div>
    <div class="kpi"><div class="v">{st.get('stops_hit',0)}</div><div class="l">止损击穿</div></div>
    <div class="kpi"><div class="v">{total}</div><div class="l">综合评分</div></div>
  </div>

  <div class="card">
    <h2>一、结论</h2>
    <div class="callout blue"><b>{summary}</b> {note}</div>
    <div class="callout"><b>是否跑赢"不操作"：</b>组合当日均值 {fpct(st.get('avg'))}；如果 9:30 追买开盘，平均 {fpct(st.get('avg_o2c'))}——两者之差就是"不追高开"规则的价值。</div>
  </div>

  <div class="card">
    <h2>二、大盘验证</h2>
    <div class="twrap"><table style="min-width:900px">
      <tr><th>指数</th><th>指引收盘/MA20</th><th>今日开→收</th><th>涨跌</th><th>开盘以来</th><th>验证</th></tr>
      {''.join(mrows)}
    </table></div>
  </div>

  <div class="card" id="table">
    <h2>三、逐股验证（{len(stocks)} 只）</h2>
    <div class="twrap"><table>
      <tr><th>指引动作</th><th>名称</th><th>开→收</th><th>涨跌</th><th>最高/最低</th><th>缺口</th><th>触发</th><th>验证结论</th></tr>
      {''.join(rows)}
    </table></div>
  </div>

  <div class="card">
    <h2>四、分组表现</h2>
    <div class="twrap"><table style="min-width:520px">
      <tr><th>分组</th><th>当日均值</th></tr>{''.join(grows)}
    </table></div>
    <p class="muted">判读：减仓/反弹减组跑输持有/观察组，说明"减弱势"分组正确；反之则说明减错了。</p>
  </div>

  <div class="card">
    <h2>五、评分卡</h2>
    <div class="twrap"><table style="min-width:760px">
      <tr><th>维度</th><th>权重</th><th>得分</th><th>说明</th></tr>{score_html}
    </table></div>
    <p class="muted">总分 = 0.30×大盘 + 0.30×分组 + 0.25×触发 + 0.15×风控；可在 verify_{date}.json 的 score_override 手动覆盖。</p>
  </div>

  <div class="card" id="exec">
    <h2>六、改进建议</h2>
    <ul>{imps_html}</ul>
  </div>

  <div class="card">
    <h2>七、报告导航</h2>
    {related_nav("verify", date)}
    <p class="muted">回看当日早间指引的原始动作与触发价，或从索引页按日期/月份检索全部历史。</p>
  </div>

  <div class="foot">
    数据：腾讯财经（前复权日K/实时快照）· 指引护栏：data/guide_{date}.json · 验证结果：data/verify_{date}.json<br>
    本报告为复盘推演，不构成投资建议。输出目录：{BASE}
  </div>
</div>"""
    return page(f"持仓验证复盘 · {date}", body, build_sidebar("verify", date),
                task_widget({"task": "holdings_verify", "date": date, "refresh": True,
                             "auto_date": True, "title": "持仓验证复盘"}))


# ---------------------------------------------------------------- index
def _guide_summary(g):
    stocks = g.get("stocks") or []

    def act_of(s):
        return s.get("ov_action") or s.get("action") or "hold"

    acts = {}
    for s in stocks:
        a = act_of(s)
        acts[a] = acts.get(a, 0) + 1
    key = []
    for s in stocks:
        a = act_of(s)
        if a in ("reduce", "trim", "add", "watch"):
            key.append({"name": s.get("name"), "code": s.get("code"), "action": a,
                        "trim": s.get("trim"), "support": s.get("support"), "stop": s.get("stop")})
    pm = g.get("pm_digest") or {}
    lad = pm.get("ladder") or {}
    lhb = pm.get("lhb") or {}
    inst = lhb.get("inst_buy") or []
    inst_net = sum((x.get("net") or 0) for x in inst) if isinstance(inst, list) else None
    rank = pm.get("hot_rank") or {}
    em = rank.get("em") or []
    hot = pm.get("hot_events") or []
    return {
        "generated_at": g.get("generated_at") or "",
        "n": len(stocks), "actions": acts, "key_stocks": key[:12],
        "news": [str(x.get("text") or "")[:80] for x in hot[:3] if x.get("text")],
        "zt": lad.get("n_zt"), "zt_date": lad.get("date"), "max_lb": lad.get("max_lb"),
        "inst_net_yi": round(inst_net / 1e8, 2) if inst_net else None,
        "inst_top": [x.get("name") for x in inst[:3] if x.get("name")],
        "hot_rank": [x.get("name") for x in em[:5] if x.get("name")],
        "summary_note": (g.get("summary_note") or g.get("summary") or "")[:200],
    }


def _verify_summary(v):
    sc = v.get("score") or {}
    st = v.get("stats") or {}
    imps = v.get("improvements_extra") or v.get("improvements") or []
    return {
        "generated_at": v.get("generated_at") or "",
        "total": v.get("score_override") if v.get("score_override") is not None else sc.get("total"),
        "market": sc.get("market"), "group": sc.get("group"),
        "trigger": sc.get("trigger"), "risk": sc.get("risk"),
        "avg": st.get("avg"), "below_open": st.get("below_open"),
        "trim_total": st.get("trim_total"), "trim_hit": st.get("trim_hit"),
        "stops_hit": st.get("stops_hit"), "hold_breaks": st.get("hold_breaks") or [],
        "summary": (v.get("summary_note") or v.get("summary") or "")[:200],
        "improvements": [str(x)[:100] for x in imps[:5]],
    }


def journal_rebuild_all():
    """从 data/guide_*.json 与 verify_*.json 重建日志（自动回填历史）。"""
    dates = set()
    for pat in ("guide_*.json", "verify_*.json"):
        for fp in DATA.glob(pat):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", fp.name)
            if m:
                dates.add(m.group(1))
    entries = []
    for date in sorted(dates):
        g = jload(DATA / f"guide_{date}.json") or {}
        v = jload(DATA / f"verify_{date}.json") or {}
        e = {"date": date, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
        if g:
            e["guide"] = _guide_summary(g)
        if v:
            e["verify"] = _verify_summary(v)
        JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
        (JOURNAL_DIR / f"{date}.json").write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
        entries.append(e)
    _journal_write_md(entries)
    return entries


def _journal_write_md(entries):
    try:
        if not entries:
            return
        ng = len([1 for e in entries if e.get("guide")])
        nv = len([1 for e in entries if e.get("verify")])
        scores = [e["verify"].get("total") for e in entries
                  if (e.get("verify") or {}).get("total") is not None]
        avg = round(sum(scores) / len(scores), 1) if scores else None
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        lines = ["# 持仓操作投资日志", "",
                 "> 自动记录每日早间操作指引与晚间验证复盘，用于积累经验、优化动作规则。",
                 f"> 更新：{datetime.now().strftime('%Y-%m-%d %H:%M')} · 共 {len(entries)} 个交易日 · 指引 {ng} 份 · 复盘 {nv} 份"
                 + (f" · 平均评分 {avg}/10" if avg is not None else ""),
                 "> 数据：data/guide_YYYY-MM-DD.json / verify_YYYY-MM-DD.json · 页面：持仓操作指引.html / 持仓验证复盘.html（单页常驻）", ""]
        amap = {k: v[0] for k, v in ACTION_META.items()}
        for e in reversed(entries):
            d = e.get("date") or ""
            try:
                wd = weekdays[datetime.strptime(d, "%Y-%m-%d").weekday()]
            except Exception:
                wd = ""
            lines.append(f"## {d} {wd}")
            g = e.get("guide")
            if g:
                acts = g.get("actions") or {}
                act_txt = " / ".join(f"{amap.get(k, k)}×{v}" for k, v in acts.items())
                lines.append(f"- **指引**：{g.get('n', '—')}只 · {act_txt or '—'}")
                key = "；".join(
                    f'{x.get("name")} {amap.get(x.get("action"), x.get("action") or "")}'
                    f'（触发{x.get("trim") or "—"}/止损{x.get("stop") or "—"}）'
                    for x in (g.get("key_stocks") or [])[:8])
                if key:
                    lines.append(f"- **重点动作**：{key}")
                if g.get("news"):
                    lines.append("- **盘前热点**：" + "；".join(g["news"]))
                extra = []
                if g.get("zt") is not None:
                    extra.append(f"涨停 {g['zt']} · 最高 {g.get('max_lb')}板")
                if g.get("inst_net_yi") is not None:
                    extra.append(f"机构龙虎榜净买 {g['inst_net_yi']}亿"
                                 + (f"（{'、'.join(g.get('inst_top') or [])}）" if g.get("inst_top") else ""))
                if g.get("hot_rank"):
                    extra.append("人气榜 " + "、".join(g["hot_rank"]))
                if extra:
                    lines.append("- **盘面**：" + "；".join(extra))
            v = e.get("verify")
            if v:
                lines.append(f"- **验证**：评分 {v.get('total')}/10 · 组合当日均值 {v.get('avg')}% · "
                             f"减仓触发 {v.get('trim_hit')}/{v.get('trim_total')} · 止损击穿 {v.get('stops_hit')}")
                if v.get("summary"):
                    lines.append(f"- **复盘**：{v['summary']}")
                for x in v.get("improvements") or []:
                    lines.append(f"  - 改进：{x}")
            else:
                lines.append("- **验证**：待晚间复盘")
            lines.append("")
        (BASE / "投资日志.md").write_text("\n".join(lines), encoding="utf-8")
    except Exception as e:
        print("[journal] md fail", e)


def render_index():
    entries = journal_rebuild_all()
    dates = [e["date"] for e in entries]
    dates_desc = sorted(dates, reverse=True)
    by_date = {e["date"]: e for e in entries}
    weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    def wd_of(date):
        try:
            return weekdays[datetime.strptime(date, "%Y-%m-%d").weekday()]
        except Exception:
            return ""

    amap = {k: v[0] for k, v in ACTION_META.items()}

    def acts_txt(e):
        g = e.get("guide") or {}
        acts = g.get("actions") or {}
        return " / ".join(f"{amap.get(k, k)}×{v}" for k, v in acts.items()) or "—"

    quick_rows = []
    for date in dates_desc[:8]:
        e = by_date[date]
        g = e.get("guide")
        v = e.get("verify")
        sc = (v or {}).get("total")
        sccell = f"<b>{sc}</b>" if sc is not None else '<span class="muted">—</span>'
        latest = ' <span class="tag">最新</span>' if date == dates_desc[0] else ''
        quick_rows.append(f"<tr><td><b>{date}</b> <span class='muted'>{wd_of(date)}</span>{latest}</td>"
                          f"<td>{acts_txt(e) if g else '—'}</td><td>{sc if sc is not None else '待复盘'}</td>"
                          f"<td><a href='#d-{date}'>📓 查看日志</a></td></tr>")
    if not quick_rows:
        quick_rows.append('<tr><td colspan="4" class="muted">暂无记录，先运行 /holdings。</td></tr>')

    months = {}
    for d in dates_desc:
        months.setdefault(d[:7], []).append(d)
    month_nav = "".join(f'<a href="#m-{m}">{m}</a>' for m in sorted(months, reverse=True))

    sections = []
    for m in sorted(months, reverse=True):
        cards = []
        for date in months[m]:
            e = by_date[date]
            g = e.get("guide") or {}
            v = e.get("verify") or {}
            sc = v.get("total")
            latest = ('<span class="tag" style="background:rgba(192,57,43,.12);'
                      'border-color:rgba(192,57,43,.4);color:var(--red)">最新</span>'
                      if date == dates_desc[0] else "")
            key = "；".join(f'{x.get("name")} {amap.get(x.get("action"), x.get("action") or "")}'
                            for x in (g.get("key_stocks") or [])[:5])
            summary = (v.get("summary") or g.get("summary_note") or "")[:110]
            cards.append(f"""<div class="icard" id="d-{date}">
<div class="d">{date} <span class="muted">{wd_of(date)}</span> {latest}</div>
<div class="w">{('📋 指引 ' + str(g.get('n', '—')) + ' 只 · ' + acts_txt(e)) if g else '无指引'}
{' · <span class="tag">评分 ' + str(sc) + '</span>' if sc is not None else ' · 待晚间复盘'}</div>
<div class="muted">{key}</div>
<div class="muted">{summary}</div>
</div>""")
        sections.append(f'<div class="card" id="m-{m}"><h2>{m} <span class="muted">（{len(months[m])} 个交易日）</span></h2>'
                        f'<div class="index-grid">{"".join(cards)}</div></div>')

    latest = dates_desc[0] if dates_desc else ""
    latest_g = (f'<a class="btn pri" href="{GUIDE_HTML.name}">📋 最新操作指引</a>'
                if GUIDE_HTML.exists() else "")
    latest_v = (f'<a class="btn pri" href="{VERIFY_HTML.name}">🔍 最新验证复盘</a>'
                if VERIFY_HTML.exists() else "")
    num_scores = [v.get("total") for e in entries for v in [e.get("verify") or {}]
                  if isinstance(v.get("total"), (int, float))]
    avg_score = round(sum(num_scores) / len(num_scores), 1) if num_scores else "—"
    latest_score = next(((e.get("verify") or {}).get("total") for e in reversed(entries)
                         if (e.get("verify") or {}).get("total") is not None), "—")

    body = f"""
<div class="topbar"><div class="topbar-in">
  <div class="logo">持仓操作日志<span>单页常驻 · 每日记录滚动积累</span></div>
  <div class="nav"><a class="btn" href="index.html">📚 日志</a>
  <button class="theme-btn" id="themeBtn" onclick="toggleTheme()">🌙 夜间</button></div>
</div></div>
<div class="wrap">
  <div class="hero">
    <h1>持仓操作日志 <span class="code">早间指引 · 晚间验证 · 经验沉淀</span></h1>
    <div class="meta">{len(dates)} 个交易日 · 指引 {len([1 for e in entries if e.get('guide')])} 份 · 复盘 {len([1 for e in entries if e.get('verify')])} 份 · 平均评分 {avg_score} / 10</div>
    <div class="badges">
      <span class="badge main">早上 /holdings → 操作指引</span>
      <span class="badge ghost">晚上 /holdings verify → 验证复盘</span>
      <span class="badge ghost">常驻页面原地更新 · 历史只留日志</span>
    </div>
  </div>
  <div class="kpis">
    <div class="kpi"><div class="v">{len(dates)}</div><div class="l">记录交易日</div></div>
    <div class="kpi"><div class="v">{len([1 for e in entries if e.get('guide')])}</div><div class="l">操作指引</div></div>
    <div class="kpi"><div class="v">{len([1 for e in entries if e.get('verify')])}</div><div class="l">验证复盘</div></div>
    <div class="kpi"><div class="v">{avg_score}</div><div class="l">平均评分</div></div>
    <div class="kpi"><div class="v">{len([1 for e in entries if e.get('guide') and not e.get('verify')])}</div><div class="l">待复盘天数</div></div>
    <div class="kpi"><div class="v">{latest_score}</div><div class="l">最新评分</div></div>
  </div>

  <div class="card">
    <h2>一、最新报告与快速跳转</h2>
    <div class="links" style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px">{latest_g}{latest_v}</div>
    <div class="twrap"><table style="min-width:620px">
      <tr><th>日期</th><th>指引动作</th><th>验证评分</th><th>日志</th></tr>
      {''.join(quick_rows)}
    </table></div>
    <p class="muted">操作指引 / 验证复盘已改为固定文件名（持仓操作指引.html / 持仓验证复盘.html），每次运行原地覆盖更新；历史内容沉淀在本页日志与 投资日志.md。</p>
  </div>

  <div class="card">
    <h2>二、按月份归档</h2>
    <div class="month-links">{month_nav}</div>
  </div>

  {''.join(sections) if sections else '<div class="card"><p class="muted">暂无记录，先运行 /holdings。</p></div>'}

  <div class="foot">输出目录：{BASE} · 持仓清单：holdings.json · 数据：data/guide_YYYY-MM-DD.json · 日志：journal/YYYY-MM-DD.json + 投资日志.md</div>
</div>"""
    out = BASE / "index.html"
    out.write_text(page("持仓操作日志", body, build_sidebar()), encoding="utf-8")
    print(f"[holdings] 已更新日志索引 {out}")
    return out


# ---------------------------------------------------------------- main
def sync_report_links():
    """回填历史报告页的导航链接（后一日 / 当日复盘 等）。

    报告页在生成当天渲染，此时后续交易日尚不存在，「后一日」会被固化为
    禁用态；之后新增报告也不会回填旧页面。这里用已保存的 JSON 重渲染
    全部既有报告页（纯本地、无网络请求），让前后日导航与复盘入口随报告
    集合变化自动更新。
    """
    fixed = 0
    jobs = [("guide", GUIDE_PREFIX, render_guide),
            ("verify", VERIFY_PREFIX, render_verify)]
    for kind, prefix, renderer in jobs:
        for jfp in sorted(DATA.glob(f"{kind}_*.json")):
            m = re.search(r"(\d{4}-\d{2}-\d{2})", jfp.name)
            if not m:
                continue
            target = m.group(1)
            out = BASE / f"{prefix}{target}.html"
            if not out.exists():
                continue  # 只回填已生成过 HTML 的日期，不凭空补页面
            data = jload(jfp)
            if not data:
                continue
            try:
                new_html = renderer(data)
                old_html = out.read_text(encoding="utf-8")
            except Exception:
                continue
            if new_html != old_html:
                out.write_text(new_html, encoding="utf-8")
                fixed += 1
    if fixed:
        print(f"[holdings] 已刷新 {fixed} 份历史报告导航")
    return fixed


def main():
    args = sys.argv[1:]
    mode = args[0] if args else "guide"
    flags = [a for a in args[1:] if a.startswith("--")]
    dates = [a for a in args[1:] if not a.startswith("--")]
    refresh = "--refresh" in flags

    if mode == "index":
        render_index()
        return

    if mode not in ("guide", "verify"):
        print(__doc__)
        raise SystemExit(1)

    target = dates[0] if dates else (default_guide_date().isoformat() if mode == "guide"
                                     else default_verify_date().isoformat())
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", target):
        raise SystemExit(f"日期格式错误：{target}，应为 YYYY-MM-DD")

    if mode == "guide":
        d = build_guide(target, refresh=refresh)
        out = GUIDE_HTML  # 单页常驻：每次原地更新，不再生成每日 HTML
        out.write_text(render_guide(d), encoding="utf-8")
        print(f"[holdings] 已更新操作指引（常驻） {out}")
        render_index()
        ok = print_guide_gate(d, target)
        if not ok and "--strict" in flags:
            raise SystemExit(2)
    else:
        d = build_verify(target, refresh=refresh)
        out = VERIFY_HTML
        out.write_text(render_verify(d), encoding="utf-8")
        print(f"[holdings] 已更新验证复盘（常驻） {out}")
        render_index()


if __name__ == "__main__":
    main()
