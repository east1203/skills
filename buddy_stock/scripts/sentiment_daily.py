#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A股资金情绪日报（七类资金 + 散户社交热度）

用法:
  py sentiment_daily.py                 # 生成最新交易日情绪日报
  py sentiment_daily.py --dry           # 只抓数据并打印 JSON（不写 HTML）
  py sentiment_daily.py --no-cache      # 忽略本地缓存重抓
  py sentiment_daily.py index           # 只重建索引

七类资金与代理指标:
  散户      : 小单净流入(东财全A资金流) / 两融融资买入占比 / 涨停·连板·炸板 / 社交热榜
  证券机构  : 卖方研报评级分布(近30日) + 券商板块动量
  保险资金  : 中证红利动量 + 红利/沪深300相对强弱 + 最新季报险资仓位
  量化资金  : 交易拥挤度 + 小盘成交占比(中证1000/国证2000) + 换手分位
  外资      : 恒生科技动量 + 沪深300/恒科相对强弱（北向净买入自2024-08停更）
  产业资本  : 股东净增持家数 + 回购金额 − 定增融资
  政府/国家队: 宽基ETF净申购（今日/5日/20日）+ 政策基调

数据源:
  东财 资金流(中证全指 1.000985) / 两融GGMX / 涨停池·炸板池 / 研报reportapi / 人气榜 emappdata
  腾讯 newfqkline(指数/恒科) · 同花顺热股 · 雪球热股 · 微博热搜
  本地: A股拥挤度 latest/cache、ETF资金流 latest、资本动作 latest、持仓快照

输出:
  ai_agent/stock_platform/报告/A股情绪/情绪日报_YYYY-MM-DD.html
  ai_agent/stock_platform/报告/A股情绪/index.html
  ai_agent/stock_platform/报告/A股情绪/data/latest.json
"""
import argparse
import html
import json
import math
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股情绪")
DATA = BASE / "data"
CACHE_PATH = DATA / "sentiment_cache.json"
LATEST_PATH = DATA / "latest.json"

CROWD_DIR = BASE.parent / "A股拥挤度"
CROWD_CACHE = CROWD_DIR / "data" / "crowding_cache.json"
CROWD_LATEST = CROWD_DIR / "data" / "latest.json"
ETF_LATEST = BASE.parent / "ETF资金流" / "data" / "latest.json"
CAP_LATEST = BASE.parent / "资本动作" / "data" / "latest.json"
CAP_DIR = BASE.parent / "资本动作" / "data"
HOLD_SNAP = BASE.parent / "持仓追踪" / "持仓快照_latest.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
SESSION = requests.Session()
SESSION.trust_env = False
SESSION.headers.update({"User-Agent": UA})

FIN_WORDS = ("A股", "沪指", "深成指", "创业板", "科创板", "上证", "涨停", "跌停", "股市", "股票",
             "基金", "券商", "证券", "银行", "保险", "央行", "美联储", "降息", "加息", "证监会",
             "IPO", "北向", "汇率", "人民币", "黄金", "楼市", "地产", "经济", "GDP", "CPI", "关税",
             "半导体", "芯片", "算力", "AI", "机器人", "新能源", "锂", "光伏", "白酒", "军工",
             "消费", "牛市", "熊市", "大跌", "大涨", "反弹", "印花税", "量化", "监管", "融资")

TIERS = [(85, "过热", "#d4756b"), (70, "亢奋", "#e08a4a"), (55, "偏暖", "#6b9e6b"),
         (45, "中性", "#8a8578"), (30, "偏冷", "#5e9aa8"), (0, "冰点", "#5a7bb5")]


# ----------------------------- utils -----------------------------
def n0(x):
    try:
        return int(round(float(x)))
    except Exception:  # noqa: BLE001
        return None


def n1(x):
    try:
        return round(float(x), 1)
    except Exception:  # noqa: BLE001
        return None


def n2(x):
    try:
        return round(float(x), 2)
    except Exception:  # noqa: BLE001
        return None


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, float(v)))


def lin(x, x0, x1, y0=0.0, y1=100.0):
    """线性映射并截断。"""
    try:
        x = float(x)
    except Exception:  # noqa: BLE001
        return (y0 + y1) / 2
    if x1 == x0:
        return (y0 + y1) / 2
    return clamp(y0 + (x - x0) * (y1 - y0) / (x1 - x0), min(y0, y1), max(y0, y1))


def wavg(parts):
    """parts: [(value, weight)]，忽略 None。"""
    num = sum(v * w for v, w in parts if v is not None)
    den = sum(w for v, w in parts if v is not None)
    return round(num / den, 1) if den else None


def tier_of(score):
    if score is None:
        return ("—", "#8a8578")
    for th, name, color in TIERS:
        if score >= th:
            return (name, color)
    return ("冰点", "#5a7bb5")


def http_get(url, params=None, headers=None, tries=3, timeout=20):
    last = None
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers=headers or {}, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(0.5 * (i + 1))
    raise last


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def load_cache():
    c = read_json(CACHE_PATH, {})
    c.setdefault("flows", {})
    c.setdefault("margin", {})
    c.setdefault("social", {})
    return c


def save_cache(c):
    DATA.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(c, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ----------------------------- 行情 -----------------------------
INDEXES = [
    ("sh000985", "中证全指", "全A"),
    ("sh000001", "上证指数", "沪市"),
    ("sz399001", "深证成指", "深市"),
    ("sz399006", "创业板指", "成长"),
    ("sh000688", "科创50", "科创"),
    ("sh000300", "沪深300", "大盘"),
    ("sh000852", "中证1000", "小盘"),
    ("sz399303", "国证2000", "微盘"),
    ("sh000922", "中证红利", "红利"),
]


def tx_hist(sym, count=60):
    r = http_get("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get",
                 {"param": f"{sym},day,,,{count},qfq"}, timeout=20)
    node = ((r.json().get("data") or {}).get(sym)) or {}
    rows = node.get("day") or node.get("qfqday") or []
    out = []
    prev = None
    for row in rows:
        try:
            close = float(row[2])
            amt_yi = None
            if len(row) > 8 and row[8] not in (None, "", {}):
                amt_yi = round(float(row[8]) / 1e4, 2)  # 万元 -> 亿元
            pct = round((close / prev - 1) * 100, 2) if prev else None
            out.append({"ymd": str(row[0]).replace("-", ""), "iso": str(row[0]),
                        "close": close, "pct": pct, "amount_yi": amt_yi})
            prev = close
        except Exception:  # noqa: BLE001
            continue
    return out


def pct_rank(series, i, win=750):
    """当前值在最近 win 个样本中的分位（0-100，越高越极端）。"""
    v = series[i] if 0 <= i < len(series) else None
    if v is None:
        return None
    lo = max(0, i - win + 1)
    xs = [x for x in series[lo:i + 1] if x is not None]
    if len(xs) < 20:
        return None
    return 100.0 * sum(1 for x in xs if x <= v) / len(xs)


def build_heat_series():
    """近2年情绪热度（量价代理，可回溯）:
    成交额分位35% + 微盘成交占比20% + 活跃度(成交额/60日均)15% + 5日动量20% + 20日动量10%
    """
    try:
        aa = tx_hist("sh000985", 800)
        bb = tx_hist("sz399303", 800)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] heat history {e}", file=sys.stderr)
        return None
    extra = {}
    for sym, key in (("sh000001", "sh"), ("sz399006", "cyb"), ("sh000688", "kc50")):
        try:
            extra[key] = {x["iso"]: x["close"] for x in tx_hist(sym, 800)}
        except Exception as e:  # noqa: BLE001
            print(f"[warn] heat index {sym} {e}", file=sys.stderr)
            extra[key] = {}
    bd = {x["iso"]: x for x in bb}
    rows = []
    for x in aa:
        y = bd.get(x["iso"])
        if not y or not x.get("amount_yi") or not y.get("amount_yi") or not x.get("close"):
            continue
        if not y.get("close"):
            continue
        rows.append({"iso": x["iso"], "amt": x["amount_yi"], "small": y["amount_yi"],
                     "close": x["close"]})
    if len(rows) < 120:
        return None
    amt = [r["amt"] for r in rows]
    close = [r["close"] for r in rows]
    share = [r["small"] / r["amt"] * 100 if r["amt"] else None for r in rows]
    mom = [None] * len(rows)
    mom20 = [None] * len(rows)
    act = [None] * len(rows)
    for i in range(len(rows)):
        if i >= 5 and close[i - 5]:
            mom[i] = close[i] / close[i - 5] - 1
        if i >= 20 and close[i - 20]:
            mom20[i] = close[i] / close[i - 20] - 1
        if i >= 60:
            base = sum(amt[i - 60:i]) / 60
            act[i] = amt[i] / base if base else None
    heat = [None] * len(rows)
    for i in range(len(rows)):
        if i < 80:
            continue
        parts = [(pct_rank(amt, i), 0.35), (pct_rank(share, i), 0.20),
                 (pct_rank(act, i), 0.15), (pct_rank(mom, i), 0.20),
                 (pct_rank(mom20, i), 0.10)]
        num = sum(v * w for v, w in parts if v is not None)
        den = sum(w for v, w in parts if v is not None)
        if den:
            heat[i] = round(num / den, 1)
    idxs = [i for i, h in enumerate(heat) if h is not None][-520:]
    if len(idxs) < 60:
        return None
    def pick(key):
        d = extra.get(key) or {}
        return [d.get(rows[i]["iso"]) for i in idxs]

    return {"dates": [rows[i]["iso"] for i in idxs],
            "heat": [heat[i] for i in idxs],
            "amt": [round(amt[i], 0) for i in idxs],
            "share": [round(share[i] or 0, 2) for i in idxs],
            "sh": pick("sh"), "cyb": pick("cyb"), "kc50": pick("kc50"),
            "now": heat[idxs[-1]], "now_date": rows[idxs[-1]]["iso"]}


def collect_indices():
    res = {}
    for sym, name, tag in INDEXES:
        try:
            h = tx_hist(sym, 60)
            if not h:
                continue
            last = h[-1]
            def chg(n):
                if len(h) > n and h[-1 - n]["close"]:
                    return round((last["close"] / h[-1 - n]["close"] - 1) * 100, 2)
                return None
            res[sym] = {"name": name, "tag": tag, "close": last["close"],
                        "pct": last["pct"], "amount_yi": last["amount_yi"],
                        "pct5": chg(5), "pct20": chg(20), "hist": h[-30:]}
        except Exception as e:  # noqa: BLE001
            print(f"[warn] index {sym} {e}", file=sys.stderr)
        time.sleep(0.03)
    return res


# ----------------------------- 资金流 / 两融 -----------------------------
def fetch_fflow(secid="1.000985"):
    r = http_get("https://push2.eastmoney.com/api/qt/stock/fflow/kline/get",
                 {"lmt": "0", "klt": "101", "secid": secid,
                  "fields1": "f1,f2,f3,f7", "fields2": "f51,f52,f53,f54,f55,f56,f57,f58"}, timeout=15)
    kl = ((r.json().get("data") or {}).get("klines")) or []
    if not kl:
        return None
    p = kl[-1].split(",")
    def yi(v):
        try:
            return round(float(v) / 1e8, 2)
        except Exception:  # noqa: BLE001
            return None
    return {"date": p[0], "main": yi(p[1]), "small": yi(p[2]), "mid": yi(p[3]),
            "large": yi(p[4]), "xl": yi(p[5])}


def fetch_margin_day(iso):
    tot = {"rzrqye": 0.0, "rzye": 0.0, "rqye": 0.0, "rzmre": 0.0, "n": 0}
    page = 1
    while True:
        p = {"reportName": "RPTA_WEB_RZRQ_GGMX", "columns": "DATE,RZRQYE,RZYE,RQYE,RZMRE",
             "filter": f"(DATE='{iso}')", "pageNumber": str(page), "pageSize": "500",
             "sortColumns": "RZRQYE", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
        d = http_get("https://datacenter-web.eastmoney.com/api/data/v1/get", p, timeout=30).json()
        res = d.get("result") or {}
        rows = res.get("data") or []
        for x in rows:
            for k in ("rzrqye", "rzye", "rqye", "rzmre"):
                tot[k] += float(x.get(k.upper()) or 0)
            tot["n"] += 1
        if page >= (res.get("pages") or 0) or not rows:
            break
        page += 1
        time.sleep(0.03)
    if tot["n"] < 3500:
        return None
    for k in ("rzrqye", "rzye", "rqye", "rzmre"):
        tot[k] = round(tot[k] / 1e4, 2)  # 万元 -> 亿元
    return tot


def fetch_zt(iso):
    ymd = iso.replace("-", "")
    base = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
            "Pageindex": "0", "pagesize": "600", "sort": "fbt:asc"}
    out = {"n_zt": 0, "max_lbc": 0, "sum_amt": 0.0, "n_zb": 0, "zb_rate": 0.0, "by_hybk": {}}
    try:
        d = http_get("https://push2ex.eastmoney.com/getTopicZTPool", dict(base, date=ymd), timeout=20).json()
        pool = ((d.get("data") or {}).get("pool")) or []
        out["n_zt"] = len(pool)
        for x in pool:
            out["max_lbc"] = max(out["max_lbc"], int(x.get("lbc") or 1))
            out["sum_amt"] += float(x.get("amount") or 0)
            hb = x.get("hybk") or "其他"
            out["by_hybk"][hb] = out["by_hybk"].get(hb, 0) + 1
    except Exception as e:  # noqa: BLE001
        print(f"[warn] zt {e}", file=sys.stderr)
    out["sum_amt"] = round(out["sum_amt"] / 1e8, 2)
    try:
        d = http_get("https://push2ex.eastmoney.com/getTopicZBPool", dict(base, date=ymd), timeout=20).json()
        out["n_zb"] = len(((d.get("data") or {}).get("pool")) or [])
    except Exception:  # noqa: BLE001
        out["n_zb"] = 0
    den = out["n_zt"] + out["n_zb"]
    out["zb_rate"] = round(out["n_zb"] / den * 100, 1) if den else 0.0
    return out


# ----------------------------- 社交热榜 -----------------------------
def em_rank():
    r = SESSION.post("https://emappdata.eastmoney.com/stockrank/getAllCurrentList",
                     json={"appId": "appId01", "globalId": "786e4c21-70dc-435a-93bb-38",
                           "marketType": "", "pageNo": 1, "pageSize": 30},
                     headers={**SESSION.headers, "Referer": "https://emappdata.eastmoney.com/stockrankhtml"},
                     timeout=12)
    rows = (r.json().get("data") or [])
    out = []
    for i, x in enumerate(rows):
        sc = str(x.get("sc") or "")
        m = re.match(r"^(SH|SZ|BJ)(\d{5,6})$", sc.upper())
        if not m:
            continue
        out.append({"rank": i + 1, "sym": (m.group(1) + m.group(2)).lower(),
                    "code": m.group(2), "name": ""})
    # 批量补名称
    if out:
        syms = ",".join(x["sym"] for x in out)
        try:
            r2 = http_get("https://qt.gtimg.cn/q=" + syms, timeout=12)
            r2.encoding = "gbk"
            mp = {}
            for line in r2.text.split(";"):
                m = re.search(r'v_(\w+)="(.*)"', line)
                if not m:
                    continue
                parts = m.group(2).split("~")
                if len(parts) > 3:
                    mp[m.group(1)] = {"name": parts[1], "pct": n2(parts[32]) if len(parts) > 32 else None}
            for x in out:
                info = mp.get(x["sym"]) or {}
                x["name"] = info.get("name") or x["code"]
                x["pct"] = info.get("pct")
        except Exception as e:  # noqa: BLE001
            print(f"[warn] rank names {e}", file=sys.stderr)
    return out[:20]


def ths_hot():
    r = http_get("https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock",
                 {"stock_type": "a", "type": "hour", "list_type": "normal"},
                 headers={"Referer": "https://eq.10jqka.com.cn/"}, timeout=12)
    lst = ((r.json().get("data") or {}).get("stock_list")) or []
    out = []
    for i, x in enumerate(lst[:30]):
        tag = x.get("tag") or {}
        out.append({"rank": i + 1, "name": x.get("name"), "code": x.get("code"),
                    "pct": n2(x.get("rise_and_fall")),
                    "rank_chg": x.get("hot_rank_chg"),
                    "concepts": (tag.get("concept_tag") or [])[:3],
                    "pop": tag.get("popularity_tag")})
    return out


def xueqiu_hot():
    s = requests.Session()
    s.trust_env = False
    s.headers.update({"User-Agent": UA})
    try:
        s.get("https://xueqiu.com/", timeout=10)
    except Exception:  # noqa: BLE001
        pass
    r = s.get("https://stock.xueqiu.com/v5/stock/hot_stock/list.json",
              params={"size": "20", "_type": "12", "type": "12"},
              headers={"Referer": "https://xueqiu.com/"}, timeout=12)
    items = ((r.json().get("data") or {}).get("items")) or []
    return [{"rank": i + 1, "name": x.get("name"), "pct": n2(x.get("percent")),
             "code": x.get("code")} for i, x in enumerate(items[:20])]


def weibo_hot():
    r = http_get("https://weibo.com/ajax/side/hotSearch",
                 headers={"Referer": "https://weibo.com/"}, timeout=12)
    r.encoding = "utf-8"
    rt = ((r.json().get("data") or {}).get("realtime")) or []
    allrows = [{"word": x.get("word"), "num": x.get("num"), "label": x.get("label_name")}
               for x in rt if x.get("word")]
    fin = [x for x in allrows if any(w in x["word"] for w in FIN_WORDS)]
    return {"all": allrows[:10], "finance": fin[:12], "n_finance": len(fin)}


# ----------------------------- 研报评级 -----------------------------
def report_ratings(days=30):
    from datetime import date as _d, timedelta as _td
    end = datetime.now().strftime("%Y-%m-%d")
    begin = (datetime.now() - _td(days=days)).strftime("%Y-%m-%d")
    cnt = {}
    tot = 0
    for pn in range(1, 12):
        p = {"industryCode": "*", "pageSize": "200", "industry": "*", "rating": "*",
             "ratingChange": "*", "beginTime": begin, "endTime": end,
             "pageNo": str(pn), "qType": "0"}
        try:
            d = http_get("https://reportapi.eastmoney.com/report/list", p, timeout=20).json()
        except Exception:  # noqa: BLE001
            break
        rows = d.get("data") or []
        if not rows:
            break
        for x in rows:
            k = x.get("emRatingName") or "未评级"
            cnt[k] = cnt.get(k, 0) + 1
        tot += len(rows)
        if tot >= (d.get("hits") or 0):
            break
        time.sleep(0.05)
    def g(*names):
        return sum(cnt.get(n, 0) for n in names)
    buy = g("买入", "强烈推荐", "推荐")
    add = g("增持", "谨慎推荐", "优于大市", "跑赢行业")
    neu = g("中性", "持有", "同步大市")
    sell = g("减持", "卖出", "弱于大市", "回避")
    rated = buy + add + neu + sell
    return {"total": tot, "buy": buy, "add": add, "neutral": neu, "sell": sell,
            "rated": rated, "pos_ratio": round((buy + add) / rated * 100, 1) if rated else None,
            "buy_ratio": round(buy / rated * 100, 1) if rated else None,
            "raw": sorted(cnt.items(), key=lambda kv: -kv[1])[:8]}


# ----------------------------- 本地数据 -----------------------------
def load_etf():
    d = read_json(ETF_LATEST, {})
    return d or {}


def load_capital(iso):
    d = read_json(CAP_DIR / f"{iso}.json", {})
    if not d:
        d = read_json(CAP_LATEST, {})
    out = {"date": d.get("date"), "inc": {}, "buyback": {}, "seo": {}}
    inc = d.get("inc") or {}
    dirs = inc.get("dir") or {}
    up = next((v for k, v in dirs.items() if "增" in k), None)
    dn = next((v for k, v in dirs.items() if "减" in k), None)
    out["inc"] = {"n": inc.get("n"), "up": up, "down": dn,
                  "net": (up - dn) if isinstance(up, int) and isinstance(dn, int) else None}
    bb = d.get("buyback") or {}
    out["buyback"] = {"n": bb.get("n"), "amt": n1(bb.get("total_amt_yi"))}
    seo = d.get("seo") or {}
    out["seo"] = {"n": seo.get("n"), "amt": n1(seo.get("total_amt_yi"))}
    return out


def load_crowding():
    latest = read_json(CROWD_LATEST, {})
    cache = read_json(CROWD_CACHE, {})
    return {"latest": latest, "margin_hist": (cache.get("margin") or {}),
            "zt_hist": (cache.get("zt") or {})}


def load_holdings():
    d = read_json(HOLD_SNAP, {})
    if not d.get("holdings"):
        return {}
    return {"generated_at": d.get("generated_at"), "count": d.get("count"),
            "mv": d.get("total_mv_cny"), "today": d.get("today_chg_w"),
            "themes": d.get("themes") or []}


# ----------------------------- 评分 -----------------------------
def score_all(ctx):
    idx = ctx["indices"]
    total_tv = ctx["market"].get("total_tv")
    fl = ctx["flows"] or {}
    mg = ctx["margin"] or {}
    zt = ctx["market"].get("n_zt") or 0
    lbc = ctx["market"].get("max_lbc") or 0

    # 散户
    rz_ratio = (mg.get("rzmre") / total_tv * 100) if (mg.get("rzmre") and total_tv) else None
    small_ratio = (fl.get("small") / total_tv * 100) if (fl.get("small") is not None and total_tv) else None
    c_rz = lin(rz_ratio, 4, 13, 25, 88) if rz_ratio is not None else None
    c_small = lin(small_ratio, -5, 5, 20, 80) if small_ratio is not None else None
    c_zt = lin(zt, 0, 450, 10, 95)
    c_lbc = lin(lbc, 2, 8, 30, 95)
    c_soc = lin(ctx["social"]["n_finance"], 0, 12, 40, 92)
    retail = wavg([(c_rz, 30), (c_small, 20), (c_zt, 25), (c_lbc, 15), (c_soc, 10)])

    # 证券机构
    br = ctx["ratings"].get("buy_ratio")
    c_rate = lin(br, 35, 80, 35, 85) if br is not None else None
    broker = idx.get("sz399975") or {}
    c_broker = lin(broker.get("pct5"), -5, 5, 25, 75) if broker.get("pct5") is not None else None
    inst = wavg([(c_rate, 60), (c_broker, 40)])

    # 保险
    div = idx.get("sh000922") or {}
    hs = idx.get("sh000300") or {}
    c_divm = lin(div.get("pct20"), -5, 5, 28, 72) if div.get("pct20") is not None else None
    rel = (div.get("pct5") - hs.get("pct5")) if (div.get("pct5") is not None and hs.get("pct5") is not None) else None
    c_rel = lin(rel, -3, 3, 35, 70) if rel is not None else None
    ins = wavg([(c_divm, 45), (c_rel, 30), (65, 25)])

    # 量化
    cr = ctx["crowd"].get("score")
    c_crowd = lin(cr, 20, 90, 25, 90) if cr is not None else None
    a2000 = (idx.get("sz399303") or {}).get("amount_yi")
    small_share = (a2000 or 0) / total_tv * 100 if (total_tv and a2000) else None
    c_share = lin(small_share, 8, 30, 35, 82) if small_share is not None else None
    c_turn = lin(ctx["market"].get("turn_pct3"), 10, 95, 25, 90)
    quant = wavg([(c_crowd, 40), (c_share, 30), (c_turn, 30)])

    # 外资
    hk = idx.get("hkHSTECH") or {}
    c_hk5 = lin(hk.get("pct5"), -8, 8, 20, 80) if hk.get("pct5") is not None else None
    c_hk20 = lin(hk.get("pct20"), -15, 15, 22, 78) if hk.get("pct20") is not None else None
    rel2 = (hs.get("pct20") - hk.get("pct20")) if (hs.get("pct20") is not None and hk.get("pct20") is not None) else None
    c_rel2 = lin(rel2, -8, 8, 35, 68) if rel2 is not None else None
    foreign = wavg([(c_hk5, 45), (c_hk20, 30), (c_rel2, 25)])

    # 产业资本
    inc = ctx["capital"].get("inc") or {}
    bb = ctx["capital"].get("buyback") or {}
    seo = ctx["capital"].get("seo") or {}
    c_net = lin(inc.get("net"), -150, 150, 22, 80) if inc.get("net") is not None else None
    c_bb = lin(bb.get("amt"), 0, 150, 40, 82) if bb.get("amt") is not None else None
    c_seo = lin(seo.get("amt"), 0, 100, 60, 35) if seo.get("amt") is not None else None
    industrial = wavg([(c_net, 45), (c_bb, 35), (c_seo, 20)])

    # 政府 / 国家队
    etf = ctx["etf"] or {}
    c_e0 = lin(etf.get("net"), -200, 200, 15, 82) if etf.get("net") is not None else None
    c_e5 = lin(etf.get("d5"), -1000, 2000, 18, 82) if etf.get("d5") is not None else None
    c_e20 = lin(etf.get("d20"), -2000, 5000, 22, 80) if etf.get("d20") is not None else None
    gov = wavg([(c_e0, 40), (c_e5, 25), (c_e20, 20), (60, 15)])

    scores = {
        "retail": {"name": "散户", "score": retail, "icon": "🧑‍💼"},
        "inst": {"name": "证券机构", "score": inst, "icon": "🏛️"},
        "ins": {"name": "保险资金", "score": ins, "icon": "🛡️"},
        "quant": {"name": "量化资金", "score": quant, "icon": "⚙️"},
        "foreign": {"name": "外资", "score": foreign, "icon": "🌏"},
        "industrial": {"name": "产业资本", "score": industrial, "icon": "🏭"},
        "gov": {"name": "政府/国家队", "score": gov, "icon": "🏦"},
    }
    weights = {"retail": 25, "inst": 15, "ins": 10, "quant": 15,
               "foreign": 10, "industrial": 13, "gov": 12}
    overall = wavg([(s["score"], weights[k]) for k, s in scores.items()])
    for k, s in scores.items():
        s["tier"], s["color"] = tier_of(s["score"])
        s["weight"] = weights[k]
    return scores, overall, {
        "rz_ratio": n2(rz_ratio), "small_ratio": n2(small_ratio),
        "pos_ratio": ctx["ratings"].get("pos_ratio"), "small_share": n2(small_share),
        "div_rel": n2(rel), "hk_rel": n2(rel2),
    }


# ----------------------------- 判断 -----------------------------
def judge(ctx, scores):
    m = ctx["market"]
    f = ctx["flows"] or {}
    s = scores
    out = {}

    r = s["retail"]["score"]
    bits = []
    if (f.get("main") or 0) > 0 and (f.get("small") or 0) < 0:
        bits.append("主力净流入而小单净流出，呈「机构吸筹/散户离场」结构")
    elif (f.get("main") or 0) < 0 and (f.get("small") or 0) > 0:
        bits.append("主力净流出而小单净流入，散户在接盘")
    elif (f.get("small") or 0) > 0:
        bits.append("小单与主力同向净流入")
    if (m.get("n_zt") or 0) >= 250:
        bits.append(f"涨停{m['n_zt']}家、最高{m.get('max_lbc')}连板，赚钱效应强")
    elif (m.get("n_zt") or 0) <= 50:
        bits.append(f"涨停仅{m.get('n_zt')}家，赚钱效应弱")
    if r >= 70:
        head = "散户情绪亢奋，追涨与杠杆意愿偏高"
    elif r >= 55:
        head = "散户情绪偏暖，参与度回升"
    elif r >= 45:
        head = "散户情绪中性，观望为主"
    elif r >= 30:
        head = "散户情绪偏冷，成交与杠杆收缩"
    else:
        head = "散户情绪冰点，恐慌/离场特征"
    out["retail"] = head + ("；" + "；".join(bits) if bits else "") + "。"

    out["inst"] = (
        f"近30日卖方评级「买入」占比{ctx['ratings'].get('buy_ratio')}%（买入+增持合计{ctx['ratings'].get('pos_ratio')}%），"
        f"券商板块5日{fmt_pct((ctx['indices'].get('sz399975') or {}).get('pct5'))}。"
        "卖方评级天然右偏（几乎无卖出），需结合仓位与成交验证。")

    out["ins"] = (
        f"中证红利20日{fmt_pct((ctx['indices'].get('sh000922') or {}).get('pct20'))}，"
        f"相对沪深300的5日超额{fmt_pct(ctx['derived'].get('div_rel'))}。"
        "险资偏好高股息与长久期，红利走强通常对应其配置意愿提升或避险。")

    q = ctx["crowd"]
    out["quant"] = (
        f"交易拥挤度{q.get('score')}（{q.get('tier')}），全A换手{q.get('turn')}%、3年分位{q.get('turn_pct3')}%，"
        f"微盘(国证2000)成交占比{ctx['derived'].get('small_share')}%。"
        "量化活跃度高，但拥挤度偏高时反转/踩踏风险同步上升。")

    hk = ctx["indices"].get("hkHSTECH") or {}
    out["foreign"] = (
        f"恒生科技5日{fmt_pct(hk.get('pct5'))}、20日{fmt_pct(hk.get('pct20'))}。"
        "北向资金每日净买入自2024-08起停止披露，外资仅能以港股/汇率/机构观点作代理，方向置信度低于其他资金。")

    cap = ctx["capital"]
    out["industrial"] = (
        f"近一月股东增持{(cap.get('inc') or {}).get('up')}家/减持{(cap.get('inc') or {}).get('down')}家"
        f"（净{(cap.get('inc') or {}).get('net')}），回购{(cap.get('buyback') or {}).get('amt')}亿，"
        f"定增融资{(cap.get('seo') or {}).get('amt')}亿。产业资本往往是最领先的逆向信号。")

    etf = ctx["etf"]
    out["gov"] = (
        f"宽基ETF最新（{etf.get('date')}）净申购{etf.get('net')}亿，5日{etf.get('d5')}亿、20日{etf.get('d20')}亿。"
        "国家队/汇金通过宽基ETF托底，净申购转正或放大通常对应政策呵护。")
    return out


def fmt_pct(v):
    if v is None:
        return "—"
    return ("+" if float(v) > 0 else "") + f"{float(v):.2f}%"


# ----------------------------- SVG -----------------------------
def svg_gauge(score, color):
    score = 0 if score is None else max(0, min(100, score))
    ang = math.pi * (1 - score / 100)
    cx, cy, r = 110, 104, 82
    x, y = cx + r * math.cos(ang), cy - r * math.sin(ang)
    return f'''<svg viewBox="0 0 220 132" class="gauge" role="img" aria-label="综合情绪{score:.0f}">
<path d="M28 104 A82 82 0 0 1 192 104" fill="none" stroke="var(--track)" stroke-width="14" stroke-linecap="round"/>
<path d="M28 104 A82 82 0 0 1 {x:.1f} {y:.1f}" fill="none" stroke="{color}" stroke-width="14" stroke-linecap="round"/>
<text x="110" y="96" text-anchor="middle" class="gauge-num">{score:.0f}</text>
<text x="110" y="118" text-anchor="middle" class="gauge-sub">综合情绪</text></svg>'''


def svg_bar(labels, vals, color="var(--accent)", height=170, unit=""):
    vals = [0 if v is None else float(v) for v in vals]
    n = len(vals)
    if n == 0:
        return '<div class="empty">暂无数据</div>'
    W, H = 760, height
    pad_l, pad_b, pad_t = 18, 22, 12
    maxv = max(vals + [0.001])
    minv = min(vals + [0.0])
    span = (maxv - minv) or 1
    bw = (W - pad_l * 2) / n * 0.62
    step = (W - pad_l * 2) / n
    zero_y = pad_t + (maxv / span) * (H - pad_t - pad_b)
    parts = [f'<svg viewBox="0 0 {W} {H}" class="chart" preserveAspectRatio="none">',
             f'<line x1="{pad_l}" y1="{zero_y:.1f}" x2="{W-pad_l}" y2="{zero_y:.1f}" stroke="var(--line2)" stroke-width="1"/>']
    for i, v in enumerate(vals):
        x = pad_l + step * i + (step - bw) / 2
        y = pad_t + (maxv - v) / span * (H - pad_t - pad_b)
        h = abs(zero_y - y)
        c = color if v >= 0 else "var(--down)"
        parts.append(f'<rect x="{x:.1f}" y="{min(y,zero_y):.1f}" width="{bw:.1f}" height="{max(h,1):.1f}" rx="2" fill="{c}" opacity=".85"/>')
        if i in (0, n // 2, n - 1) or n <= 8:
            lx = x + bw / 2
            parts.append(f'<text x="{lx:.1f}" y="{H-6}" text-anchor="middle" class="ax">{esc(labels[i])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_line(labels, vals, color="var(--accent)", height=170):
    vals = [None if v is None else float(v) for v in vals]
    pts = [(i, v) for i, v in enumerate(vals) if v is not None]
    if len(pts) < 2:
        return '<div class="empty">数据积累中（本页启用后逐日累积）</div>'
    W, H = 760, height
    pad_l, pad_r, pad_t, pad_b = 36, 36, 14, 22
    vmin = min(v for _, v in pts)
    vmax = max(v for _, v in pts)
    span = (vmax - vmin) or 1
    n = len(vals)
    def X(i):
        return pad_l + i / max(1, n - 1) * (W - pad_l - pad_r)
    def Y(v):
        return pad_t + (vmax - v) / span * (H - pad_t - pad_b)
    d = "M" + " L".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in pts)
    area = d + f" L{X(pts[-1][0]):.1f},{H-pad_b:.1f} L{X(pts[0][0]):.1f},{H-pad_b:.1f} Z"
    out = [f'<svg viewBox="0 0 {W} {H}" class="chart" preserveAspectRatio="none">',
           f'<path d="{area}" fill="{color}" opacity=".10"/>',
           f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>']
    for i in (0, pts[len(pts) // 2][0], pts[-1][0]):
        out.append(f'<text x="{X(i):.1f}" y="{H-6}" text-anchor="middle" class="ax">{esc(labels[i])}</text>')
    out.append(f'<text x="{X(pts[-1][0]):.1f}" y="{Y(pts[-1][1])-5:.1f}" text-anchor="end" class="ax">{pts[-1][1]:.1f}</text>')
    out.append("</svg>")
    return "".join(out)


def esc(s):
    return html.escape(str(s if s is not None else ""))


# ----------------------------- 页面 -----------------------------
def build_page(ctx):
    d = ctx["date"]
    scores = ctx["scores"]
    overall = ctx["overall"]
    jd = ctx["judge"]
    etf = ctx["etf"]
    cap = ctx["capital"]
    m = ctx["market"]
    fl = ctx["flows"] or {}
    mg = ctx["margin"] or {}
    soc = ctx["social"]
    der = ctx["derived"]

    otier, ocolor = tier_of(overall)
    idx = ctx["indices"]
    heat = ctx.get("heat") or {}
    heat_json = json.dumps(heat, ensure_ascii=False, separators=(",", ":"))
    heat_now = heat.get("now")
    heat_tier = tier_of(heat_now)[0] if heat_now is not None else "—"

    # 七类卡片
    cards = []
    for k in ("retail", "inst", "ins", "quant", "foreign", "industrial", "gov"):
        s = scores[k]
        sc = s["score"] if s["score"] is not None else 0
        cards.append(f'''<div class="ccard" style="--c:{s['color']}">
  <div class="cc-top"><span class="cc-ic">{s['icon']}</span><span class="cc-name">{esc(s['name'])}</span>
    <span class="cc-tier">{esc(s['tier'])}</span></div>
  <div class="cc-score">{sc:.0f}<small>/100</small></div>
  <div class="cc-bar"><i style="width:{sc:.0f}%"></i></div>
  <div class="cc-w">权重 {s['weight']}%</div>
</div>''')

    # 散户分项
    rz = der.get("rz_ratio")
    small_ratio = der.get("small_ratio")
    retail_metrics = [
        ("融资买入占成交", f"{rz}%" if rz is not None else "—", f"融资买入额/成交额 · 两融截至{ctx.get('margin_date') or '—'}", lin(rz, 4, 13, 25, 88) if rz is not None else None),
        ("小单净流入占比", f"{small_ratio}%" if small_ratio is not None else "—", f"小单净流入 {fl.get('small')} 亿", lin(small_ratio, -5, 5, 20, 80) if small_ratio is not None else None),
        ("涨停家数", f"{m.get('n_zt')}", f"最高 {m.get('max_lbc')} 连板 · 炸板率 {m.get('zb_rate')}%", lin(m.get("n_zt"), 0, 450, 10, 95)),
        ("连板高度", f"{m.get('max_lbc')} 板", "空间板决定短线风险偏好", lin(m.get("max_lbc"), 2, 8, 30, 95)),
        ("社媒财经热度", f"{soc.get('n_finance')} 条", "微博热搜财经相关词条", lin(soc.get("n_finance"), 0, 12, 40, 92)),
    ]
    rm_rows = "".join(f'''<tr><td>{esc(a)}</td><td class="num">{esc(b)}</td><td class="mut">{esc(c)}</td>
      <td><div class="mini"><i style="width:{max(0,min(100,(e or 0))):.0f}%"></i></div></td></tr>''' for a, b, c, e in retail_metrics)

    # 社交平台
    def soc_list(items, kind):
        rows = []
        for x in items[:10]:
            if kind == "ths":
                extra = " ".join(f"<em>{esc(c)}</em>" for c in (x.get("concepts") or []))
                rows.append(f'<li><b>{x["rank"]}</b><span class="nm">{esc(x.get("name"))}</span>'
                            f'<span class="pc {"up" if (x.get("pct") or 0) >= 0 else "down"}">{fmt_pct(x.get("pct"))}</span>'
                            f'<span class="tags">{extra}</span></li>')
            elif kind == "xq":
                rows.append(f'<li><b>{x["rank"]}</b><span class="nm">{esc(x.get("name"))}</span>'
                            f'<span class="pc {"up" if (x.get("pct") or 0) >= 0 else "down"}">{fmt_pct(x.get("pct"))}</span></li>')
            elif kind == "rank":
                rows.append(f'<li><b>{x["rank"]}</b><span class="nm">{esc(x.get("name"))}</span>'
                            f'<span class="pc {"up" if (x.get("pct") or 0) >= 0 else "down"}">{fmt_pct(x.get("pct"))}</span></li>')
        return "".join(rows) or '<li class="empty">暂无</li>'

    weibo_rows = "".join(f'<li><span class="num2">{i+1}</span><span class="nm">{esc(x["word"])}</span>'
                         f'<span class="heat">{(x.get("num") or 0)//10000}万</span></li>'
                         for i, x in enumerate((soc["weibo"].get("finance") or soc["weibo"]["all"])[:10]))

    concepts = soc.get("concepts") or []
    concept_html = "".join(f'<span class="chip">{esc(c["name"])}<i>{c["n"]}</i></span>' for c in concepts[:10]) or '<span class="mut">暂无</span>'
    zt_main = sorted((m.get("by_hybk") or {}).items(), key=lambda kv: -kv[1])[:8]
    zt_html = "".join(f'<span class="chip zt">{esc(k)}<i>{v}</i></span>' for k, v in zt_main) or '<span class="mut">暂无</span>'

    # 散户图表
    fl_hist = ctx["flows_hist"]
    fl_labels = [h["date"][5:] for h in fl_hist]
    fl_vals = [h.get("small") for h in fl_hist]
    small_chart = svg_bar(fl_labels, fl_vals, color="var(--accent)") if len(fl_hist) > 1 else '<div class="empty">小单资金流历史从本页启用后逐日累积（今日 %s 亿）</div>' % ((fl or {}).get("small"))

    mh = ctx["margin_hist"]
    mh_items = sorted(mh.items())[-25:]
    mg_labels = [k[5:] for k, _ in mh_items]
    mg_vals = [v.get("rzrqye") for _, v in mh_items]
    margin_chart = svg_line(mg_labels, mg_vals, color="#5e9aa8")

    zh = ctx["zt_hist"]
    zh_items = sorted((k, v) for k, v in zh.items() if (v.get("n_zt") or 0) > 0)[-25:]
    zt_labels = [k[5:] for k, _ in zh_items]
    zt_vals = [v.get("n_zt") for _, v in zh_items]
    zt_chart = svg_bar(zt_labels, zt_vals, color="#e08a4a")

    # 资金明细卡
    def detail(key, metrics, note, color):
        rows = "".join(f'<div class="kv"><span>{esc(a)}</span><b>{esc(b)}</b></div>' for a, b in metrics)
        scv = 0 if scores[key]["score"] is None else scores[key]["score"]
        return f'''<div class="dcard" style="--c:{color}">
  <div class="dc-h"><span class="dc-name">{scores[key]['icon']} {esc(scores[key]['name'])}</span>
    <span class="dc-score" style="color:{color}">{scv:.0f}</span></div>
  <div class="kv-grid">{rows}</div>
  <p class="dc-note">{esc(note)}</p></div>'''

    broker = idx.get("sz399975") or {}
    div = idx.get("sh000922") or {}
    hs = idx.get("sh000300") or {}
    hk = idx.get("hkHSTECH") or {}
    detail_html = "".join([
        detail("inst", [("近30日研报数", ctx["ratings"].get("total")),
                        ("买入占比", f"{ctx['ratings'].get('buy_ratio')}%（买入+增持 {ctx['ratings'].get('pos_ratio')}%）"),
                        ("券商板块5日", fmt_pct(broker.get("pct5")))], jd["inst"], scores["inst"]["color"]),
        detail("ins", [("中证红利20日", fmt_pct(div.get("pct20"))),
                       ("红利/沪深300 5日超额", fmt_pct(der.get("div_rel"))),
                       ("最新季报险资持仓", "17,148亿（26Q3，+8.8% QoQ）")], jd["ins"], scores["ins"]["color"]),
        detail("quant", [("交易拥挤度", f"{ctx['crowd'].get('score')}（{ctx['crowd'].get('tier')}）"),
                         ("全A换手/3年分位", f"{ctx['crowd'].get('turn')}% / {ctx['crowd'].get('turn_pct3')}%"),
                         ("微盘成交占比(国证2000)", f"{der.get('small_share')}%")], jd["quant"], scores["quant"]["color"]),
        detail("foreign", [("恒生科技5日", fmt_pct(hk.get("pct5"))),
                           ("恒生科技20日", fmt_pct(hk.get("pct20"))),
                           ("北向净买入", "已停更（2024-08起）")], jd["foreign"], scores["foreign"]["color"]),
        detail("industrial", [("增持/减持家数", f"{(cap.get('inc') or {}).get('up')} / {(cap.get('inc') or {}).get('down')}"),
                              ("回购金额", f"{(cap.get('buyback') or {}).get('amt')} 亿"),
                              ("定增融资", f"{(cap.get('seo') or {}).get('amt')} 亿")], jd["industrial"], scores["industrial"]["color"]),
        detail("gov", [("ETF今日净申购", f"{etf.get('net')} 亿（{etf.get('date')}）"),
                       ("ETF 5日/20日", f"{etf.get('d5')} / {etf.get('d20')} 亿"),
                       ("累计（10/13起）", f"{etf.get('cum')} 亿")], jd["gov"], scores["gov"]["color"]),
    ])

    # 分歧矩阵
    rows = []
    for k in ("retail", "inst", "ins", "quant", "foreign", "industrial", "gov"):
        s = scores[k]
        sc = s["score"] or 50
        direction = "偏多" if sc >= 55 else ("偏空" if sc < 45 else "中性")
        strength = "强" if abs(sc - 50) >= 20 else ("中" if abs(sc - 50) >= 8 else "弱")
        rows.append(f'<tr><td>{s["icon"]} {esc(s["name"])}</td><td class="num" style="color:{s["color"]}">{sc:.0f}</td>'
                    f'<td>{direction}</td><td>{strength}</td><td>{esc(s["tier"])}</td></tr>')
    matrix = "".join(rows)

    # 持仓影响
    hold = ctx.get("holdings") or {}
    hold_html = ""
    if hold.get("themes"):
        trs = "".join(
            f'<tr><td>{esc(t.get("theme"))}</td><td class="num">{t.get("n")}</td>'
            f'<td class="num">{t.get("weight")}%</td>'
            f'<td class="num {"up" if (t.get("chg_w") or 0) >= 0 else "down"}">{fmt_pct(t.get("chg_w"))}</td>'
            f'<td class="num {"up" if (t.get("pnl_pct") or 0) >= 0 else "down"}">{fmt_pct(t.get("pnl_pct"))}</td>'
            f'<td class="mut">{esc("、".join((t.get("members") or [])[:4]))}</td></tr>'
            for t in sorted(hold["themes"], key=lambda x: -(x.get("weight") or 0)))
        hold_html = f'''<div class="card">
  <h2>📌 持仓影响</h2>
  <div class="muted sm">快照 {esc(hold.get("generated_at"))} · {hold.get("count")} 只 · 合计 {round((hold.get("mv") or 0)/10000,1)} 万元 · 当日盈亏 {(hold.get("today") or 0):.2f} 万元</div>
  <div class="table-wrap"><table class="tbl"><thead><tr><th>主题</th><th>只数</th><th>权重</th><th>当日</th><th>浮盈</th><th>成分</th></tr></thead><tbody>{trs}</tbody></table></div>
  <p class="note">{esc(ctx["hold_note"])}</p></div>'''

    # 结论
    concl = []
    if overall >= 65:
        concl.append("七类资金情绪整体偏热，赚钱效应集中在题材/小盘，但拥挤度同步抬升，追高性价比下降。")
    elif overall >= 55:
        concl.append("资金情绪温和回暖，结构性机会为主，尚未进入全面亢奋。")
    elif overall >= 45:
        concl.append("资金分歧较大，情绪中性，等待增量信号。")
    else:
        concl.append("资金情绪偏冷，防守优先，等待缩量企稳与政策/国家队信号。")
    if (fl.get("main") or 0) > 0 and (fl.get("small") or 0) < 0:
        concl.append("结构上主力吸筹、散户离场，短线利于机构主导的趋势品种，不利于情绪小票。")
    elif (fl.get("small") or 0) > 0 and (fl.get("main") or 0) < 0:
        concl.append("结构上散户接盘、主力派发，需警惕高位股补跌。")
    if (m.get("max_lbc") or 0) >= 5:
        concl.append(f"空间板已到 {m.get('max_lbc')} 板，短线情绪进入高位，注意监管与分歧转一致风险。")
    if (etf.get("net") or 0) > 0:
        concl.append(f"国家队宽基ETF净申购 {etf.get('net')} 亿，托底力量仍在。")
    concl_html = "".join(f"<li>{esc(x)}</li>" for x in concl)

    idx_rows = "".join(
        f'<div class="idx"><span>{esc(v["name"])}</span><b class="{"up" if (v.get("pct") or 0) >= 0 else "down"}">{fmt_pct(v.get("pct"))}</b>'
        f'<em>{v.get("close")}</em></div>'
        for v in idx.values() if v.get("name") in ("上证指数", "深证成指", "创业板指", "科创50", "沪深300", "中证1000"))

    css = CSS
    html_doc = f'''<!DOCTYPE html><html lang="zh-CN" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>A股资金情绪日报 {d}</title>
<style>{css}</style></head><body>
<div class="wrap">
<header class="head">
  <div>
    <div class="eyebrow">BUDDY STOCK · 资金情绪</div>
    <h1>A股资金情绪日报 <span class="date">{d}</span></h1>
    <p class="sub">七类资金情绪拆解 · 散户社交热度 · 分歧与共振</p>
  </div>
  <button class="themebtn" id="themeBtn" onclick="toggleTheme()">🌙 夜间</button>
</header>

<section class="hero">
  <div class="hero-gauge">{svg_gauge(overall, ocolor)}</div>
  <div class="hero-main">
    <div class="hero-tier" style="color:{ocolor}">{esc(otier)}</div>
    <h2>综合情绪 {overall:.0f} / 100</h2>
    <p class="hero-sub">综合分越高 = 各路资金越积极看多、参与度越高；≠ 越高越安全。</p>
    <div class="idxrow">{idx_rows}</div>
  </div>
  <div class="hero-side">
    <div class="hs"><span>全A成交额</span><b>{m.get("total_tv")} 亿</b></div>
    <div class="hs"><span>换手率</span><b>{m.get("turn")}%</b></div>
    <div class="hs"><span>涨停 / 连板</span><b>{m.get("n_zt")} / {m.get("max_lbc")}</b></div>
    <div class="hs"><span>炸板率</span><b>{m.get("zb_rate")}%</b></div>
  </div>
</section>

<section class="card concl">
  <h2>📌 今日结论</h2>
  <ul class="concl-list">{concl_html}</ul>
</section>

<section class="card heatcard">
  <div class="sec-h"><h2>📈 情绪热度走势（近2年）</h2>
    <span class="badge heatbadge">今日 {heat_now if heat_now is not None else '—'} · {heat_tier}</span></div>
  <p class="muted sm">量价代理合成：成交额分位 35% + 微盘成交占比 20% + 活跃度 15% + 5日动量 20% + 20日动量 10%。叠加 <b>上证 / 创业板 / 科创50</b>（窗口起点=0%，右轴，细线）作参照。拖动下方区间框平移/缩放，或点预设按钮；悬停主图看单日明细。</p>
  <div class="heat-presets" id="heatPresets">
    <button data-span="all" class="active">近2年</button>
    <button data-span="250">近1年</button>
    <button data-span="120">近半年</button>
    <button data-span="60">近3月</button>
  </div>
  <div class="heat-main-wrap">
    <svg id="heatMain" viewBox="0 0 1040 300" preserveAspectRatio="none" role="img" aria-label="情绪热度走势"></svg>
    <div class="heat-tip" id="heatTip"></div>
  </div>
  <svg id="heatMini" viewBox="0 0 1040 78" preserveAspectRatio="none" role="img" aria-label="时间窗口选择"></svg>
  <div class="heat-idxlegend" id="heatIdxLegend"></div>
  <div class="heat-legend" id="heatLegend">拖动下方浅色区间框选择时间窗口</div>
  <script id="heatData" type="application/json">{heat_json}</script>
</section>

<section class="card">
  <h2>七类资金情绪总览</h2>
  <p class="muted sm">评分口径：0–100，50 为中性；仅代表「看多/活跃」强度，不构成买卖建议。</p>
  <div class="ccards">{"".join(cards)}</div>
</section>

<section class="card retail">
  <div class="sec-h"><h2>🔥 散户情绪（重点）</h2><span class="badge" style="--c:{scores['retail']['color']}">{esc(scores['retail']['tier'])} {scores['retail']['score']:.0f}</span></div>
  <p class="lead">{esc(jd["retail"])}</p>
  <div class="two">
    <div>
      <h3>行为证据</h3>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>指标</th><th>读数</th><th>说明</th><th>分项</th></tr></thead><tbody>{rm_rows}</tbody></table></div>
    </div>
    <div>
      <h3>小单净流入（亿元）</h3>
      {small_chart}
      <h3 class="mt">两融余额（亿元 · 截至 {ctx.get('margin_date') or '—'}）</h3>
      {margin_chart}
    </div>
  </div>
  <h3 class="mt">散户在聊什么 · 平台热榜</h3>
  <div class="soc-grid">
    <div class="soc"><div class="soc-h"><i>同花顺</i>热股榜</div><ol>{soc_list(soc["ths"], "ths")}</ol></div>
    <div class="soc"><div class="soc-h"><i>雪球</i>热股榜</div><ol>{soc_list(soc["xueqiu"], "xq")}</ol></div>
    <div class="soc"><div class="soc-h"><i>东财</i>人气榜</div><ol>{soc_list(soc["rank"], "rank")}</ol></div>
    <div class="soc"><div class="soc-h"><i>微博</i>财经热搜</div><ol class="weibo">{weibo_rows}</ol></div>
  </div>
  <div class="two mt">
    <div><h3>概念热度聚合（同花顺热股）</h3><div class="chips">{concept_html}</div></div>
    <div><h3>涨停主线（按行业）</h3><div class="chips">{zt_html}</div></div>
  </div>
  <h3 class="mt">涨停家数趋势</h3>
  {zt_chart}
  <p class="note">平台口径：同花顺/雪球/东财为「热股榜/人气榜」（注意力代理），微博为「财经热搜词条」（话题代理）。抖音、小红书无公开接口且需登录风控，本页暂不抓取；如需补充，可人工把截图/关键词录入，不伪造发言。</p>
</section>

<section class="card">
  <h2>其他六类资金明细</h2>
  <div class="dcards">{detail_html}</div>
</section>

<section class="card">
  <h2>分歧与共振矩阵</h2>
  <div class="table-wrap"><table class="tbl"><thead><tr><th>资金</th><th>情绪分</th><th>方向</th><th>强度</th><th>温度</th></tr></thead><tbody>{matrix}</tbody></table></div>
  <p class="note">当散户与机构/国家队同向偏多时，趋势更顺；当散户亢奋而主力/产业资本转弱时，多为阶段性高点特征。</p>
</section>

<section class="card">
  <h2>对市场的判断</h2>
  <div class="judge">
    <p><b>短线（1–3日）：</b>{esc(ctx["outlook_short"])}</p>
    <p><b>结构（1–2周）：</b>{esc(ctx["outlook_mid"])}</p>
    <p><b>风险：</b>{esc(ctx["outlook_risk"])}</p>
  </div>
</section>

{hold_html}

<section class="card meta">
  <h2>口径与数据源</h2>
  <ul class="srclist">
    <li><b>散户：</b>东财全A资金流（中证全指小单/主力）、两融GGMX、涨停/炸板池、同花顺&雪球&东财热榜、微博热搜。</li>
    <li><b>证券机构：</b>东财研报评级（近30日买入/增持/中性/减持分布）+ 券商板块动量。</li>
    <li><b>保险：</b>中证红利动量 + 红利/沪深300相对强弱 + 最新季报险资重仓（季度更新）。</li>
    <li><b>量化：</b>交易拥挤度、换手率3年分位、微盘成交占比（国证2000 / 全A）。</li>
    <li><b>外资：</b>恒生科技动量 + 沪深300/恒科相对强弱。北向每日净买入自 2024-08 停止披露，故置信度较低。</li>
    <li><b>产业资本：</b>近一月股东增持/减持家数、回购金额、定增融资（东财公告）。</li>
    <li><b>政府/国家队：</b>宽基ETF净申购（今日/5日/20日/累计）+ 政策基调。</li>
    <li><b>情绪热度走势：</b>近2年逐日量价分位合成（成交额/微盘占比/活跃度/5日与20日动量），窗口可拖动缩放。</li>
  </ul>
  <p class="note">生成时间 {esc(ctx["generated"])} · 脚本 sentiment_daily.py · 所有评分为代理指标合成，仅供研究参考。</p>
</section>

<footer>Buddy Stock · 资金情绪日报 · 数据仅供研究，不构成投资建议</footer>
</div>
<script>
(function(){{
  var t = localStorage.getItem('bs_theme') || 'light';
  document.documentElement.dataset.theme = t;
  var b = document.getElementById('themeBtn');
  if(b) b.textContent = t === 'dark' ? '☀️ 白天' : '🌙 夜间';
}})();
function toggleTheme(){{
  var cur = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = cur;
  localStorage.setItem('bs_theme', cur);
  document.getElementById('themeBtn').textContent = cur === 'dark' ? '☀️ 白天' : '🌙 夜间';
}}
</script>
<script>{HEAT_JS}</script>
</body></html>'''
    return html_doc


CSS = r'''
:root{--bg:#f5f4ef;--panel:#fff;--panel2:#faf9f5;--line:#e5e1d7;--line2:#ece8de;--ink:#25231d;--mut:#7c786c;
--accent:#0f766e;--accent2:#0d9488;--up:#c0392b;--down:#1f8a5b;--track:#e9e5da;--warn:#b7791f;--chip:#f0ede4}
html[data-theme="dark"]{--bg:#0f0f0d;--panel:#171712;--panel2:#1c1c17;--line:#2b2b24;--line2:#33332b;--ink:#d8d3c7;
--mut:#94907f;--accent:#5eaaa0;--accent2:#6bbdb1;--up:#e0786d;--down:#6fae7f;--track:#2a2a24;--warn:#d4a853;--chip:#23231d}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",Segoe UI,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:26px 20px 60px}
.head{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:18px}
.eyebrow{font-size:11px;letter-spacing:2px;color:var(--mut);font-weight:700}
h1{font-size:25px;margin:4px 0 2px;letter-spacing:.5px}
h1 .date{color:var(--accent);font-weight:600}
.sub{margin:0;color:var(--mut);font-size:12.5px}
.themebtn{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:10px;padding:8px 12px;cursor:pointer;font-size:13px;white-space:nowrap}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin-bottom:16px;box-shadow:0 1px 2px rgba(0,0,0,.03)}
.card h2{font-size:16.5px;margin:0 0 12px}
.card h3{font-size:13.5px;margin:4px 0 8px;color:var(--mut);font-weight:700;letter-spacing:.4px}
.muted,.mut{color:var(--mut)}.sm{font-size:12px}.mt{margin-top:18px}
.hero{display:grid;grid-template-columns:190px 1fr 210px;gap:18px;background:linear-gradient(135deg,var(--panel),var(--panel2));border:1px solid var(--line);border-radius:18px;padding:18px 22px;margin-bottom:16px;align-items:center}
.gauge{width:100%;max-width:190px;height:auto}
.gauge-num{font-size:40px;font-weight:800;fill:var(--ink)}
.gauge-sub{font-size:11px;fill:var(--mut);letter-spacing:1px}
.hero-tier{font-size:13px;font-weight:800;letter-spacing:2px}
.hero-main h2{margin:2px 0 4px;font-size:22px}
.hero-sub{margin:0 0 10px;color:var(--mut);font-size:12px}
.idxrow{display:flex;flex-wrap:wrap;gap:8px 16px}
.idx{display:flex;gap:6px;align-items:baseline;font-size:12px;color:var(--mut)}
.idx b{font-size:12.5px}.idx em{font-style:normal;color:var(--mut);opacity:.8}
.hero-side{display:grid;gap:7px;border-left:1px solid var(--line);padding-left:16px}
.hs{display:flex;justify-content:space-between;font-size:12px;color:var(--mut)}
.hs b{color:var(--ink);font-size:13px}
.concl-list{margin:0;padding-left:20px}
.concl-list li{margin:5px 0}
.ccards{display:grid;grid-template-columns:repeat(7,1fr);gap:10px}
.ccard{border:1px solid var(--line);border-radius:13px;padding:11px 12px;background:var(--panel2);border-top:3px solid var(--c)}
.cc-top{display:flex;align-items:center;gap:6px;font-size:12px}
.cc-ic{font-size:15px}.cc-name{font-weight:700}.cc-tier{margin-left:auto;font-size:11px;color:var(--c);font-weight:700}
.cc-score{font-size:25px;font-weight:800;margin:4px 0 6px}
.cc-score small{font-size:11px;color:var(--mut);font-weight:500}
.cc-bar{height:5px;background:var(--track);border-radius:4px;overflow:hidden}
.cc-bar i{display:block;height:100%;background:var(--c);border-radius:4px}
.cc-w{font-size:10.5px;color:var(--mut);margin-top:5px}
.sec-h{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}
.badge{background:var(--c);color:#fff;border-radius:20px;padding:3px 11px;font-size:12px;font-weight:700}
.lead{font-size:14px;margin:2px 0 16px;color:var(--ink)}
.two{display:grid;grid-template-columns:1.1fr 1fr;gap:22px}
table.tbl{width:100%;border-collapse:collapse;font-size:12.5px}
.tbl th{text-align:left;color:var(--mut);font-weight:600;font-size:11.5px;padding:6px 8px;border-bottom:1px solid var(--line)}
.tbl td{padding:7px 8px;border-bottom:1px solid var(--line2)}
.tbl td.num{text-align:right;font-variant-numeric:tabular-nums}
.table-wrap{overflow-x:auto}
.up{color:var(--up)}.down{color:var(--down)}
.mini{width:78px;height:5px;background:var(--track);border-radius:4px;overflow:hidden}
.mini i{display:block;height:100%;background:var(--accent)}
.chart{width:100%;height:auto;min-height:150px}
.ax{font-size:9.5px;fill:var(--mut)}
.heatcard .sec-h{align-items:flex-start}
.heatbadge{background:var(--accent);color:#fff}
.heat-presets{display:flex;gap:7px;margin:10px 0 4px;flex-wrap:wrap}
.heat-presets button{border:1px solid var(--line);background:var(--panel2);color:var(--mut);
 border-radius:8px;padding:4px 12px;font-size:12px;cursor:pointer;transition:.15s}
.heat-presets button:hover{border-color:var(--accent);color:var(--accent)}
.heat-presets button.active{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:700}
.heat-main-wrap{position:relative}
#heatMain{width:100%;height:auto;display:block}
#heatMini{width:100%;height:auto;display:block;cursor:crosshair;touch-action:none;user-select:none;margin-top:4px}
.heat-tip{position:absolute;top:8px;left:56px;pointer-events:none;background:var(--panel);border:1px solid var(--line);
 border-radius:9px;padding:6px 10px;font-size:11.5px;line-height:1.5;color:var(--ink);box-shadow:0 4px 14px rgba(0,0,0,.08);opacity:0;transition:opacity .12s}
.heat-tip.on{opacity:1}
.heat-tip b{color:var(--accent)}
.heat-legend{font-size:11.5px;color:var(--mut);margin-top:2px;display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}
.heat-idxlegend{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:7px 0 1px}
.ixl-h{font-size:11px;color:var(--mut)}
.idxchip{border:1px solid var(--line);background:var(--panel2);color:var(--mut);border-radius:20px;
 padding:3px 10px;font-size:11.5px;cursor:pointer;display:inline-flex;align-items:center;gap:5px;transition:.15s}
.idxchip i{width:7px;height:7px;border-radius:50%;display:inline-block;opacity:.3;transition:.15s}
.idxchip.on{color:var(--ink);border-color:var(--line2)}
.idxchip.on i{opacity:1}
.idxchip.heat{cursor:default;color:var(--accent);border-color:var(--accent)}
.idxchip.heat i{opacity:1}
.heat-handle{cursor:ew-resize}
.heat-brush{cursor:grab}
.heat-brush:active{cursor:grabbing}
.soc-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.soc{border:1px solid var(--line);border-radius:12px;background:var(--panel2);padding:10px 12px}
.soc-h{font-size:12px;font-weight:700;margin-bottom:6px;padding-bottom:6px;border-bottom:1px solid var(--line)}
.soc-h i{font-style:normal;color:var(--accent);margin-right:4px}
.soc ol{list-style:none;margin:0;padding:0}
.soc li{display:flex;align-items:baseline;gap:6px;padding:3.5px 0;font-size:12px;border-bottom:1px dashed var(--line2)}
.soc li:last-child{border-bottom:0}
.soc li b{color:var(--mut);font-weight:600;min-width:14px;font-size:11px}
.soc .nm{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.soc .pc{font-variant-numeric:tabular-nums;font-size:11.5px}
.soc .tags{display:none}
.soc .heat{color:var(--mut);font-size:10.5px}
.soc .num2{color:var(--mut);font-size:11px;min-width:12px}
.chips{display:flex;flex-wrap:wrap;gap:7px}
.chip{background:var(--chip);border:1px solid var(--line);border-radius:20px;padding:4px 11px;font-size:12px;display:inline-flex;gap:6px;align-items:center}
.chip i{font-style:normal;background:var(--accent);color:#fff;border-radius:10px;padding:0 6px;font-size:10.5px}
.chip.zt i{background:var(--up)}
.dcards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.dcard{border:1px solid var(--line);border-radius:13px;padding:14px;background:var(--panel2);border-left:3px solid var(--c)}
.dc-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:9px}
.dc-name{font-weight:700;font-size:13px}
.dc-score{font-size:22px;font-weight:800}
.kv{display:flex;justify-content:space-between;gap:8px;font-size:12px;padding:2.5px 0}
.kv span{color:var(--mut)}.kv b{font-weight:600;text-align:right}
.dc-note{font-size:12px;color:var(--mut);margin:10px 0 0;line-height:1.55}
.note{font-size:11.5px;color:var(--mut);margin-top:12px;line-height:1.6}
.judge p{margin:6px 0;font-size:13.5px}
.srclist{margin:0;padding-left:18px;font-size:12.5px;color:var(--mut);line-height:1.8}
footer{text-align:center;color:var(--mut);font-size:11.5px;margin-top:24px}
.empty{color:var(--mut);font-size:12px;padding:14px;text-align:center}
@media(max-width:980px){
 .ccards{grid-template-columns:repeat(4,1fr)}.dcards{grid-template-columns:repeat(2,1fr)}
 .hero{grid-template-columns:1fr 1fr}.hero-side{border-left:0;padding-left:0;grid-column:1/-1}
 .soc-grid{grid-template-columns:repeat(2,1fr)}.two{grid-template-columns:1fr}
}
@media(max-width:600px){
 .ccards{grid-template-columns:repeat(2,1fr)}.dcards{grid-template-columns:1fr}
 .hero{grid-template-columns:1fr}.soc-grid{grid-template-columns:1fr}
 h1{font-size:20px}
}
'''


HEAT_JS = r'''
(function(){
  var el = document.getElementById('heatData'); if(!el) return;
  var D; try{ D = JSON.parse(el.textContent); }catch(e){ return; }
  if(!D || !D.dates || D.dates.length < 10) return;
  var n = D.dates.length, H = D.heat;
  var main = document.getElementById('heatMain'), mini = document.getElementById('heatMini');
  var legend = document.getElementById('heatLegend'), tip = document.getElementById('heatTip');
  var WB = 1040, HM = 300, ML = 48, MR = 56, MT = 16, MB = 26;
  var HB = 78, MNL = 48, MNR = 16, MNT = 10, MNB = 10;
  var a = 0, b = n - 1, drag = null;
  var IDX = [
    {key:'sh', name:'上证', color:'#b7791f', on:true},
    {key:'cyb', name:'创业板', color:'#8b5cf6', on:true},
    {key:'kc50', name:'科创50', color:'#0ea5e9', on:true}
  ];
  function clamp(v, lo, hi){ return Math.max(lo, Math.min(hi, v)); }
  function fd(s){ return s ? s.slice(2, 7).replace('-', '/') : ''; }
  function colorOf(v){ return v >= 70 ? '#e2483a' : v >= 55 ? '#12a06a' : v >= 45 ? '#8a8578' : '#3b82f6'; }
  function tierOf(v){ return v >= 70 ? '过热' : v >= 55 ? '偏暖' : v >= 45 ? '中性' : '偏冷'; }
  function mainX(i){ return ML + (i - a) / Math.max(1, b - a) * (WB - ML - MR); }
  function mainY(v){ return MT + (100 - (v == null ? 50 : v)) / 100 * (HM - MT - MB); }
  function miniX(i){ return MNL + i / Math.max(1, n - 1) * (WB - MNL - MNR); }
  function miniY(v){ return MNT + (100 - v) / 100 * (HB - MNT - MNB); }
  function pathFor(from, to, xf, yf){
    var d = '', started = false;
    for(var i = from; i <= to; i++){
      var v = H[i]; if(v == null) continue;
      d += (started ? ' L' : 'M') + xf(i).toFixed(1) + ',' + yf(v).toFixed(1);
      started = true;
    }
    return d;
  }
  function idxBase(ix){
    var arr = D[ix.key] || [];
    for(var i = a; i <= b; i++){ if(arr[i] != null) return {arr: arr, base: arr[i]}; }
    return null;
  }
  function idxSeries(){
    var out = [];
    IDX.forEach(function(ix){
      if(!ix.on) return;
      var b0 = idxBase(ix);
      if(b0) out.push({ix: ix, arr: b0.arr, base: b0.base});
    });
    return out;
  }
  function idxDomain(series){
    var mn = 0, mx = 0;
    series.forEach(function(s){
      for(var i = a; i <= b; i++){
        var v = s.arr[i]; if(v == null) continue;
        var p = (v / s.base - 1) * 100;
        if(p < mn) mn = p;
        if(p > mx) mx = p;
      }
    });
    if(mx - mn < 1) mx = mn + 1;
    var pad = (mx - mn) * 0.12;
    return [mn - pad, mx + pad];
  }
  function renderMain(){
    var out = [];
    out.push('<rect x="0" y="0" width="'+WB+'" height="'+HM+'" fill="transparent"/>');
    [0,25,50,75,100].forEach(function(g){
      var y = mainY(g);
      out.push('<line x1="'+ML+'" y1="'+y.toFixed(1)+'" x2="'+(WB-MR)+'" y2="'+y.toFixed(1)+'" stroke="var(--line2)" stroke-width="1"/>');
      out.push('<text x="'+(ML-8)+'" y="'+(y+3.5).toFixed(1)+'" text-anchor="end" class="ax">'+g+'</text>');
    });
    out.push('<line x1="'+ML+'" y1="'+mainY(70).toFixed(1)+'" x2="'+(WB-MR)+'" y2="'+mainY(70).toFixed(1)+'" stroke="#e2483a" stroke-width="1" stroke-dasharray="4 4" opacity=".45"/>');
    out.push('<line x1="'+ML+'" y1="'+mainY(30).toFixed(1)+'" x2="'+(WB-MR)+'" y2="'+mainY(30).toFixed(1)+'" stroke="#3b82f6" stroke-width="1" stroke-dasharray="4 4" opacity=".45"/>');
    var d = pathFor(a, b, mainX, mainY);
    if(d){
      var last = H[b] != null ? H[b] : H.slice(0, b + 1).filter(function(x){ return x != null; }).pop();
      var col = colorOf(last == null ? 50 : last);
      var area = d + ' L'+mainX(b).toFixed(1)+','+(HM-MB)+' L'+mainX(a).toFixed(1)+','+(HM-MB)+' Z';
      out.push('<path d="'+area+'" fill="'+col+'" opacity=".10"/>');
      out.push('<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="2.4" stroke-linejoin="round"/>');
    }
    var series = idxSeries();
    var dom = idxDomain(series);
    function idxY(v){ return MT + (dom[1] - v) / (dom[1] - dom[0]) * (HM - MT - MB); }
    series.forEach(function(s){
      var dd = '', st = false;
      for(var i = a; i <= b; i++){
        var v = s.arr[i]; if(v == null) continue;
        dd += (st ? ' L' : 'M') + mainX(i).toFixed(1) + ',' + idxY((v / s.base - 1) * 100).toFixed(1);
        st = true;
      }
      if(dd) out.push('<path d="'+dd+'" fill="none" stroke="'+s.ix.color+'" stroke-width="1.1" opacity=".9" stroke-linejoin="round"/>');
    });
    if(series.length){
      for(var tk = 0; tk < 4; tk++){
        var dv = dom[0] + (dom[1] - dom[0]) * tk / 3, yy = idxY(dv);
        out.push('<text x="'+(WB-MR+8)+'" y="'+(yy+3.5).toFixed(1)+'" text-anchor="start" class="ax">'+(dv>0?'+':'')+dv.toFixed(0)+'%</text>');
      }
    }
    var span = b - a;
    for(var t = 0; t < 6; t++){
      var i = clamp(Math.round(a + span * t / 5), 0, n - 1);
      var anc = t === 0 ? 'start' : (t === 5 ? 'end' : 'middle');
      out.push('<text x="'+mainX(i).toFixed(1)+'" y="'+(HM-6)+'" text-anchor="'+anc+'" class="ax">'+fd(D.dates[i])+'</text>');
    }
    out.push('<g id="heatCursor" style="display:none"><line id="heatVLine" y1="'+MT+'" y2="'+(HM-MB)+'" stroke="var(--mut)" stroke-width="1" stroke-dasharray="3 3"/><circle id="heatDot" r="4.5" fill="var(--accent)" stroke="var(--panel)" stroke-width="2"/></g>');
    main.innerHTML = out.join('');
  }
  function renderMini(){
    var out = [];
    out.push('<rect x="0" y="0" width="'+WB+'" height="'+HB+'" fill="var(--panel2)" rx="6"/>');
    var d = pathFor(0, n - 1, miniX, miniY);
    if(d){
      var area = d + ' L'+miniX(n-1).toFixed(1)+','+(HB-MNB)+' L'+miniX(0).toFixed(1)+','+(HB-MNB)+' Z';
      out.push('<path d="'+area+'" fill="var(--accent)" opacity=".13"/>');
      out.push('<path d="'+d+'" fill="none" stroke="var(--accent)" stroke-width="1.4" opacity=".85"/>');
    }
    var x1 = miniX(a), x2 = miniX(b);
    out.push('<rect class="heat-mask" x="'+MNL+'" y="'+MNT+'" width="'+(WB-MNL-MNR)+'" height="'+(HB-MNT-MNB)+'" fill="var(--ink)" opacity=".05"/>');
    out.push('<rect id="heatBrush" class="heat-brush" x="'+x1.toFixed(1)+'" y="'+MNT+'" width="'+Math.max(2, x2-x1).toFixed(1)+'" height="'+(HB-MNT-MNB)+'" fill="var(--accent)" opacity=".18" stroke="var(--accent)" stroke-width="1.5"/>');
    out.push('<rect class="heat-handle" data-h="l" x="'+(x1-7).toFixed(1)+'" y="'+MNT+'" width="14" height="'+(HB-MNT-MNB)+'" fill="transparent"/>');
    out.push('<rect class="heat-handle" data-h="r" x="'+(x2-7).toFixed(1)+'" y="'+MNT+'" width="14" height="'+(HB-MNT-MNB)+'" fill="transparent"/>');
    out.push('<line x1="'+x1.toFixed(1)+'" y1="'+MNT+'" x2="'+x1.toFixed(1)+'" y2="'+(HB-MNB)+'" stroke="var(--accent)" stroke-width="2"/>');
    out.push('<line x1="'+x2.toFixed(1)+'" y1="'+MNT+'" x2="'+x2.toFixed(1)+'" y2="'+(HB-MNB)+'" stroke="var(--accent)" stroke-width="2"/>');
    mini.innerHTML = out.join('');
  }
  function renderLegend(){
    var vals = H.slice(a, b + 1).filter(function(x){ return x != null; });
    if(!vals.length){ legend.textContent = '暂无数据'; return; }
    var avg = vals.reduce(function(s, v){ return s + v; }, 0) / vals.length;
    var mx = Math.max.apply(null, vals), mn = Math.min.apply(null, vals);
    var seg = H.slice(a, b + 1);
    var mxDate = D.dates[a + seg.indexOf(mx)], mnDate = D.dates[a + seg.indexOf(mn)];
    legend.innerHTML = '<span>区间 <b>'+D.dates[a]+'</b> ~ <b>'+D.dates[b]+'</b>（'+vals.length+'个交易日）</span>' +
      '<span>均值 '+avg.toFixed(1)+' · 最高 '+mx.toFixed(1)+'（'+mxDate.slice(2)+'） · 最低 '+mn.toFixed(1)+'（'+mnDate.slice(2)+'）</span>';
  }
  function renderIdxLegend(){
    var box = document.getElementById('heatIdxLegend');
    if(!box) return;
    var html = '<span class="ixl-h">右轴：指数区间涨跌</span>' +
      '<span class="idxchip heat"><i style="background:var(--accent)"></i>情绪热度(左轴)</span>';
    IDX.forEach(function(ix){
      html += '<button class="idxchip'+(ix.on?' on':'')+'" data-k="'+ix.key+'"><i style="background:'+ix.color+'"></i>'+ix.name+'</button>';
    });
    box.innerHTML = html;
    Array.prototype.forEach.call(box.querySelectorAll('button.idxchip'), function(btn){
      btn.addEventListener('click', function(){
        var k = btn.getAttribute('data-k');
        IDX.forEach(function(ix){ if(ix.key === k) ix.on = !ix.on; });
        renderAll();
      });
    });
  }
  function renderAll(){ renderMain(); renderMini(); renderIdxLegend(); renderLegend(); }
  function idxFromMini(e){
    var r = mini.getBoundingClientRect();
    var px = (e.clientX - r.left) / Math.max(1, r.width) * WB;
    return clamp(Math.round((px - MNL) / Math.max(1, WB - MNL - MNR) * (n - 1)), 0, n - 1);
  }
  mini.addEventListener('pointerdown', function(e){
    var i = idxFromMini(e), x = miniX(i);
    var dL = Math.abs(x - miniX(a)), dR = Math.abs(x - miniX(b));
    if((dL <= 10 || dR <= 10) && (b - a) > 20){
      drag = {mode: dL <= dR ? 'l' : 'r'};
    } else if(i > a && i < b){
      drag = {mode:'pan', i0:i, a0:a, b0:b};
    } else {
      var wdt = Math.max(20, b - a);
      var na = clamp(Math.round(i - wdt / 2), 0, n - 1 - wdt);
      a = na; b = na + wdt;
      drag = {mode:'pan', i0:i, a0:a, b0:b};
      renderAll();
    }
    try{ mini.setPointerCapture(e.pointerId); }catch(err){}
    e.preventDefault();
  });
  mini.addEventListener('pointermove', function(e){
    if(!drag){
      var i = idxFromMini(e), x = miniX(i);
      mini.style.cursor = (Math.abs(x - miniX(a)) <= 10 || Math.abs(x - miniX(b)) <= 10) ? 'ew-resize'
        : (i > a && i < b ? 'grab' : 'pointer');
      return;
    }
    var i = idxFromMini(e);
    if(drag.mode === 'l'){ a = clamp(Math.min(i, b - 10), 0, n - 1); }
    else if(drag.mode === 'r'){ b = clamp(Math.max(i, a + 10), 0, n - 1); }
    else {
      var dlt = i - drag.i0, na = drag.a0 + dlt, nb = drag.b0 + dlt;
      if(na < 0){ nb -= na; na = 0; }
      if(nb > n - 1){ na -= nb - (n - 1); nb = n - 1; }
      a = clamp(na, 0, n - 1); b = clamp(nb, 0, n - 1);
    }
    renderAll();
    e.preventDefault();
  });
  function endDrag(){ drag = null; }
  mini.addEventListener('pointerup', endDrag);
  mini.addEventListener('pointercancel', endDrag);
  mini.addEventListener('lostpointercapture', endDrag);
  main.addEventListener('pointermove', function(e){
    var r = main.getBoundingClientRect();
    if(!r.width) return;
    var px = (e.clientX - r.left) / r.width * WB;
    var i = clamp(Math.round(a + (px - ML) / Math.max(1, WB - ML - MR) * (b - a)), a, b);
    var j = i;
    while(j >= a && H[j] == null) j--;
    if(j < a){ j = i; while(j <= b && H[j] == null) j++; }
    if(j < a || j > b || H[j] == null) return;
    var g = document.getElementById('heatCursor'), vl = document.getElementById('heatVLine'), dot = document.getElementById('heatDot');
    if(!g) return;
    var x = mainX(j), y = mainY(H[j]);
    g.style.display = '';
    vl.setAttribute('x1', x); vl.setAttribute('x2', x);
    dot.setAttribute('cx', x); dot.setAttribute('cy', y);
    var ixLines = '';
    IDX.forEach(function(ix){
      if(!ix.on) return;
      var arr = D[ix.key] || [];
      var base = null;
      for(var k = a; k <= b; k++){ if(arr[k] != null){ base = arr[k]; break; } }
      if(base == null || arr[j] == null) return;
      var p = (arr[j] / base - 1) * 100;
      ixLines += '<br><span style="color:'+ix.color+'">●</span> '+ix.name+' '+(p>0?'+':'')+p.toFixed(1)+'%';
    });
    tip.innerHTML = '<b>'+D.dates[j]+'</b><br>情绪热度 <b>'+H[j].toFixed(1)+'</b> · '+tierOf(H[j]) +
      '<br>全A成交 '+Math.round(D.amt[j])+' 亿 · 微盘占比 '+D.share[j]+'%' + ixLines;
    tip.classList.add('on');
    var left = Math.min(r.width - 190, Math.max(6, x / WB * r.width + 14));
    tip.style.left = left + 'px';
  });
  main.addEventListener('pointerleave', function(){
    var g = document.getElementById('heatCursor'); if(g) g.style.display = 'none';
    tip.classList.remove('on');
  });
  var ps = document.querySelectorAll('#heatPresets button');
  Array.prototype.forEach.call(ps, function(btn){
    btn.addEventListener('click', function(){
      Array.prototype.forEach.call(ps, function(x){ x.classList.remove('active'); });
      btn.classList.add('active');
      var sp = btn.getAttribute('data-span');
      if(sp === 'all'){ a = 0; b = n - 1; }
      else { b = n - 1; a = Math.max(0, n - parseInt(sp, 10)); }
      renderAll();
    });
  });
  renderAll();
})();
'''

# ----------------------------- 组装 -----------------------------
def build_ctx(force=False):
    cache = load_cache()
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")

    idx = collect_indices()
    hk_hist = tx_hist("hkHSTECH", 60)
    if hk_hist:
        last = hk_hist[-1]
        def chg(n, h=hk_hist):
            return round((last["close"] / h[-1 - n]["close"] - 1) * 100, 2) if len(h) > n and h[-1 - n]["close"] else None
        idx["hkHSTECH"] = {"name": "恒生科技", "tag": "港股", "close": last["close"], "pct": last["pct"],
                           "amount_yi": last["amount_yi"], "pct5": chg(5), "pct20": chg(20), "hist": hk_hist[-30:]}
    # 券商板块
    try:
        b = tx_hist("sz399975", 60)
        if b:
            last = b[-1]
            idx["sz399975"] = {"name": "证券公司", "tag": "券商", "close": last["close"], "pct": last["pct"],
                               "pct5": round((last["close"] / b[-6]["close"] - 1) * 100, 2) if len(b) > 6 else None,
                               "pct20": round((last["close"] / b[-21]["close"] - 1) * 100, 2) if len(b) > 21 else None,
                               "amount_yi": last["amount_yi"], "hist": b[-30:]}
    except Exception as e:  # noqa: BLE001
        print(f"[warn] broker {e}", file=sys.stderr)

    heat = build_heat_series()

    crowd = load_crowding()
    cl = crowd["latest"] or {}
    total_tv = cl.get("total_tv") or (idx.get("sh000985") or {}).get("amount_yi")
    turn = cl.get("turn")
    turn_pct3 = cl.get("turn_pct3")
    if total_tv is None:
        total_tv = 0

    # 日期：优先用最新交易日（涨停池可得）
    iso = cl.get("date") or today
    try:
        zt = fetch_zt(iso)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] zt {e}", file=sys.stderr)
        zt = {"n_zt": 0, "max_lbc": 0, "sum_amt": 0, "n_zb": 0, "zb_rate": 0, "by_hybk": {}}
    market = {"total_tv": total_tv, "turn": turn, "turn_pct3": turn_pct3,
              "n_zt": zt.get("n_zt"), "max_lbc": zt.get("max_lbc"), "zb_rate": zt.get("zb_rate"),
              "zt_amt": zt.get("sum_amt"), "by_hybk": zt.get("by_hybk")}

    # 资金流（今日，写缓存）
    fl = None
    try:
        fl = fetch_fflow("1.000985")
    except Exception as e:  # noqa: BLE001
        print(f"[warn] fflow {e}", file=sys.stderr)
    if fl:
        cache["flows"][fl["date"]] = fl
        save_cache(cache)
    flows_hist = [cache["flows"][k] for k in sorted(cache["flows"])][-30:]

    # 两融：先读拥挤度缓存，缺今日则补抓；11-27 仅部分披露时回退到最近完整日
    margin_hist = dict(crowd["margin_hist"])
    if iso not in margin_hist or not margin_hist[iso].get("n"):
        try:
            m = fetch_margin_day(iso)
            if m:
                margin_hist[iso] = m
                cache["margin"][iso] = m
                save_cache(cache)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] margin {e}", file=sys.stderr)
    margin_date = iso if margin_hist.get(iso, {}).get("n") else ""
    if not margin_date:
        complete = [k for k, v in margin_hist.items() if (v or {}).get("n")]
        if complete:
            margin_date = max(complete)
    margin = margin_hist.get(margin_date) or {}

    # 社交
    social = {"ths": [], "xueqiu": [], "rank": [], "weibo": {"all": [], "finance": [], "n_finance": 0}, "concepts": []}
    try:
        social["ths"] = ths_hot()
    except Exception as e:  # noqa: BLE001
        print(f"[warn] ths {e}", file=sys.stderr)
    try:
        social["xueqiu"] = xueqiu_hot()
    except Exception as e:  # noqa: BLE001
        print(f"[warn] xueqiu {e}", file=sys.stderr)
    try:
        social["rank"] = em_rank()
    except Exception as e:  # noqa: BLE001
        print(f"[warn] rank {e}", file=sys.stderr)
    try:
        social["weibo"] = weibo_hot()
    except Exception as e:  # noqa: BLE001
        print(f"[warn] weibo {e}", file=sys.stderr)
    social["n_finance"] = (social.get("weibo") or {}).get("n_finance", 0)

    # 概念聚合
    from collections import Counter
    cc = Counter()
    for x in social["ths"]:
        for c in (x.get("concepts") or []):
            if c and len(c) >= 2:
                cc[c] += 1
    social["concepts"] = [{"name": k, "n": v} for k, v in cc.most_common(12)]

    # 研报
    try:
        ratings = report_ratings(30)
    except Exception as e:  # noqa: BLE001
        print(f"[warn] ratings {e}", file=sys.stderr)
        ratings = {"total": 0, "pos_ratio": None}

    etf = load_etf()
    capital = load_capital(iso)
    holdings = load_holdings()

    zt_hist = dict(crowd["zt_hist"])
    if iso not in zt_hist:
        zt_hist[iso] = zt

    ctx = {
        "date": iso, "generated": now.strftime("%Y-%m-%d %H:%M"),
        "indices": idx, "market": market, "flows": fl, "flows_hist": flows_hist,
        "margin": margin, "margin_date": margin_date, "margin_hist": margin_hist, "zt_hist": zt_hist,
        "social": social, "ratings": ratings, "etf": etf, "capital": capital,
        "crowd": {"score": cl.get("score"), "tier": cl.get("tier"), "turn": cl.get("turn"),
                  "turn_pct3": cl.get("turn_pct3"), "total_tv": total_tv,
                  "top_sector": cl.get("top_sector")},
        "holdings": holdings, "heat": heat, "derived": {},
    }
    scores, overall, derived = score_all(ctx)
    ctx["scores"], ctx["overall"], ctx["derived"] = scores, overall, derived
    ctx["judge"] = judge(ctx, scores)
    ctx["outlook_short"] = _outlook_short(ctx)
    ctx["outlook_mid"] = _outlook_mid(ctx)
    ctx["outlook_risk"] = _outlook_risk(ctx)
    ctx["hold_note"] = _hold_note(ctx)
    return ctx


def _outlook_short(ctx):
    m = ctx["market"]
    r = ctx["scores"]["retail"]["score"] or 50
    if (m.get("n_zt") or 0) >= 300 and r >= 65:
        return "情绪高位、赚钱效应强，但次日分歧概率上升；宜持股待涨、不追高位连板，关注炸板率与空间板能否晋级。"
    if (m.get("n_zt") or 0) <= 60 and r < 45:
        return "情绪偏冷、缩量，短线以防守为主；等待跌停收敛、涨停回补与放量阳线确认。"
    return "情绪中性偏暖，适合围绕主线低吸、控制仓位，避免在冲高时追涨。"


def _outlook_mid(ctx):
    der = ctx["derived"]
    etf = ctx["etf"]
    if (etf.get("d5") or 0) > 300 and (etf.get("d20") or 0) > 1000:
        return "国家队宽基ETF持续净申购，指数下行有托底；结构上关注机构主导的景气主线，而非纯情绪小票。"
    if (der.get("small_share") or 0) > 25:
        return "小盘成交占比偏高，量化/游资主导，轮动快、持续性弱；中期仍需大盘/权重放量确认。"
    return "资金面缺乏强驱动，指数震荡为主；以业绩与政策确定性为锚，控制主题仓暴露。"


def _outlook_risk(ctx):
    risks = []
    if (ctx["crowd"].get("score") or 0) >= 75:
        risks.append("交易拥挤度偏高，反转/踩踏风险")
    if (ctx["market"].get("max_lbc") or 0) >= 5:
        risks.append("连板高度偏高，监管与分歧风险")
    if (ctx["flows"] or {}).get("small", 0) and (ctx["flows"] or {}).get("small") > 0 and (ctx["flows"] or {}).get("main", 0) < 0:
        risks.append("散户接盘、主力派发")
    if not risks:
        risks.append("情绪指标为代理合成，存在口径误差；北向停更、抖音/小红书无公开接口，外资与社媒覆盖不完整")
    return "；".join(risks) + "。"


def _hold_note(ctx):
    sc = ctx["overall"]
    hold = ctx.get("holdings") or {}
    themes = hold.get("themes") or []
    tech = sum((t.get("weight") or 0) for t in themes if any(k in (t.get("theme") or "") for k in ("半导体", "算力", "智能硬件", "工业软件", "光模块")))
    if not themes:
        return "未读取到持仓快照。"
    if sc >= 65:
        base = "情绪偏热，主题仓享受贝塔，但拥挤度同步抬升。"
    elif sc >= 50:
        base = "情绪中性偏暖，持仓可持有，等待主升确认。"
    else:
        base = "情绪偏冷，优先控制回撤。"
    return base + f"当前科技类主题权重约 {tech:.1f}%，与散户/量化主导的小盘题材高度相关；若后续出现「散户亢奋+主力流出」，建议优先兑现涨幅大、换手高的品种。"


# ----------------------------- 输出 -----------------------------
def save_outputs(ctx):
    BASE.mkdir(parents=True, exist_ok=True)
    d = ctx["date"]
    page = build_page(ctx)
    out = BASE / f"情绪日报_{d}.html"
    out.write_text(page, encoding="utf-8")

    summary = {
        "date": d,
        "overall": ctx["overall"],
        "tier": tier_of(ctx["overall"])[0],
        "scores": {k: v["score"] for k, v in ctx["scores"].items()},
        "retail": ctx["scores"]["retail"]["score"],
        "heat": (ctx.get("heat") or {}).get("now"),
        "n_zt": ctx["market"].get("n_zt"),
        "max_lbc": ctx["market"].get("max_lbc"),
        "total_tv": ctx["market"].get("total_tv"),
        "turn": ctx["market"].get("turn"),
        "report": str(out),
        "index": str(BASE / "index.html"),
    }
    LATEST_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    build_index()
    return out, summary


def build_index():
    BASE.mkdir(parents=True, exist_ok=True)
    dates = sorted({p.stem.replace("情绪日报_", "") for p in BASE.glob("情绪日报_20*.html")}, reverse=True)
    rows = "".join(f'<tr><td><a href="情绪日报_{d}.html">{d}</a></td></tr>' for d in dates)
    doc = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>A股资金情绪 · 日期索引</title>
<style>body{{font:14px/1.7 -apple-system,"Microsoft YaHei",sans-serif;max-width:680px;margin:40px auto;padding:0 20px;color:#25231d;background:#f5f4ef}}
h1{{font-size:20px}}a{{color:#0f766e;text-decoration:none}}a:hover{{text-decoration:underline}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e5e1d7;border-radius:12px;overflow:hidden}}
td{{padding:11px 16px;border-bottom:1px solid #ece8de}}tr:last-child td{{border-bottom:0}}
p{{color:#7c786c;font-size:12px}}</style></head><body>
<h1>A股资金情绪日报 · 日期索引</h1>
<p>共 {len(dates)} 期</p>
<table>{rows or '<tr><td>暂无</td></tr>'}</table></body></html>'''
    (BASE / "index.html").write_text(doc, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default="")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args()
    if args.date == "index":
        build_index()
        print(json.dumps({"index": str(BASE / "index.html")}, ensure_ascii=False))
        return
    t0 = time.time()
    try:
        ctx = build_ctx(force=args.no_cache)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(1)
    if args.dry:
        slim = {k: v for k, v in ctx.items() if k not in ("indices", "flows_hist", "margin_hist", "zt_hist", "holdings")}
        slim["indices_brief"] = {k: {"name": v.get("name"), "pct": v.get("pct"), "pct5": v.get("pct5"),
                                     "pct20": v.get("pct20"), "amount_yi": v.get("amount_yi")}
                                 for k, v in ctx["indices"].items()}
        print(json.dumps(slim, ensure_ascii=False, indent=1))
        return
    out, summary = save_outputs(ctx)
    print(json.dumps({"ok": True, "report": str(out), "overall": summary["overall"],
                      "tier": summary["tier"], "retail": summary["retail"],
                      "elapsed": round(time.time() - t0, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
