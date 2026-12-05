#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
大盘择时 · 期权期货因子综合评分日报（/timing）

因子（滚动252日分位归一，高分=看多）：
  1. 隐含波动率分位   510300 ETF期权月度ATM隐波（T+0，上交所期权风险指标）      权重 0.5
  2. PCR·沪深300ETF   认沽/认购成交量比（上交所期权每日统计，T+0）              权重 1.0
  3. PCR·上证50ETF    同上                                                      权重 1.0
  4. 期指增仓方向共振 sign(沪深300近5日涨跌) × IF总持仓5日变化                    权重 1.5
  5. 期指成交持仓比   IF总成交/总持仓（1年分位）                                  权重 0.5
  6. IC年化基差分位   中证500股指期货年化基差率（1年分位）                        权重 0.5
  7. 跨市场相对强弱   沪深300 5日 − 外围加权5日（美/日/韩/新兴/恒指，as-of对齐），
                      1年分位取反转方向（A股相对越弱越偏多）                      权重 1.0

验证（2024-06 ~ 2026-12，n≈609）：IC5 = 0.182(沪深300) / 0.161(上证)；
分档仓位策略年化 +10.4% vs 买入持有 +5.2%，最大回撤 -10.7% vs -23.0%。
跨市场：外围绝对动量逐年符号翻转→不入模仅展示；相对强弱为反转因子（IC5≈-0.10）。

用法:
  py deriv_timing.py             # 增量更新数据 + 生成/刷新今日报告
  py deriv_timing.py --refresh   # 强制重采最近5个交易日期权统计/IV（报告页刷新按钮）
  py deriv_timing.py --bootstrap # 首次全量构建缓存（约3-6分钟，之后自动增量化）
  py deriv_timing.py --quiet     # 少打印
  py deriv_timing.py --open      # 完成后打开HTML

输出: ai_agent/stock_platform/报告/大盘择时/
  ├── 大盘择时_YYYY-MM-DD.html   # 当日报告
  ├── 大盘择时日报.html           # 最新一份（固定名）
  └── data/ (index/qvix/contracts/basis/option/iv 缓存 + latest.json + timing_history.csv)
"""
import argparse
import json
import math
import socket
import sys
import threading
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path

socket.setdefaulttimeout(30)
warnings.filterwarnings("ignore", category=Warning)

import numpy as np
import pandas as pd
import requests

# ---------------- 配置 ----------------
PLATFORM = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform")
BASE = PLATFORM / "报告" / "大盘择时"
DATA = BASE / "data"
DATA.mkdir(parents=True, exist_ok=True)
TASK_WIDGET = Path(__file__).resolve().parent.parent / "assets" / "report-task-refresh-widget.html"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
HEAD = {"User-Agent": UA}

INDEXES = {
    "sh000300": "沪深300",
    "sh000001": "上证指数",
    "sh000016": "上证50",
    "sh000905": "中证500",
    "sh000852": "中证1000",
    "sz399006": "创业板指",
}
FUT_INDEX = {"IF": "sh000300", "IH": "sh000016", "IC": "sh000905", "IM": "sh000852"}
PRODUCTS = ["IF", "IH", "IC", "IM"]
CACHE_START = date(2024, 1, 1)

# 模型 v1.2：七因子权重（总和 6.0）
W = {"iv": 0.5, "pcr300": 1.0, "pcr50": 1.0, "oi": 1.5, "vior": 0.5, "basis": 0.5, "rel": 1.0}
W_SUM = sum(W.values())

FACTOR_META = [
    ("iv", "隐含波动率分位", "510300ETF期权月度ATM隐波（看涨/看跌插值均值），1年滚动分位。高分位=期权市场恐慌→反向偏多", W["iv"]),
    ("pcr300", "PCR·沪深300ETF期权", "认沽/认购成交量比（上交所每日统计），1年分位。高分位=看跌需求旺（恐慌）→反向偏多", W["pcr300"]),
    ("pcr50", "PCR·上证50ETF期权", "同上，大盘蓝筹期权情绪交叉验证", W["pcr50"]),
    ("oi", "期指增仓方向共振", "sign(沪深300近5日涨跌) × IF合约总持仓5日变化，1年分位。增仓上涨/减仓下跌=多；增仓下跌=空头进场", W["oi"]),
    ("vior", "期指成交持仓比", "IF总成交量/总持仓量，1年分位。刻画期货市场活跃度与情绪温度", W["vior"]),
    ("basis", "IC年化基差分位", "中证500股指期货年化基差率（主力当月），1年分位。贴水深=对冲拥挤→贴水收敛常伴反弹", W["basis"]),
    ("rel", "跨市场相对强弱（反转）", "沪深300近5日收益 − 外围加权5日收益（标普/纳指/恒指/日经EWJ/韩国EWY/新兴EEM，按A股收盘前可用的最近海外收盘对齐，无前视），1年分位取反转方向：A股相对外围越弱→分位越高（历史5日补涨倾向）。单因子 IC5≈-0.10", W["rel"]),
]

VALIDATION = {
    "sample": "2024-06 ~ 2026-12-03（n≈609，v1.2 含跨市场因子）",
    "ic5": 0.182, "ic5_sh": 0.161, "ic5_2025": 0.121, "ic5_2026": 0.166,
    "ann": 10.4, "ann_bh": 5.2, "dd": -10.7, "dd_bh": -23.0,
    "sharpe": 0.92, "sharpe_bh": 0.36,
}

_lock = threading.Lock()
QUIET = False


def log(msg, force=False):
    if QUIET and not force:
        return
    with _lock:
        print(msg, flush=True)


def get(url, referer=None, timeout=25):
    h = dict(HEAD)
    if referer:
        h["Referer"] = referer
    return requests.get(url, headers=h, proxies=NO_PROXY, timeout=timeout)


def third_friday(y, m):
    import calendar
    c = calendar.monthcalendar(y, m)
    fr = [w[calendar.FRIDAY] for w in c if w[calendar.FRIDAY] != 0]
    return date(y, m, fr[2])


def month_range(y0, m0, y1, m1):
    out = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        out.append((y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


# ================= 数据获取 =================
def fetch_indexes():
    path = DATA / "index_daily.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    rows = {}
    if len(old):
        for _, r in old.iterrows():
            rows[str(r["date"])[:10]] = {k: r[k] for k in INDEXES if k in r and pd.notna(r[k])}
    for code, name in INDEXES.items():
        url = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"
               f"?symbol={code}&scale=240&ma=no&datalen=1023")
        try:
            t = get(url).text
            arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
            for it in arr:
                rows.setdefault(it["day"], {})[code] = float(it["close"])
            log(f"[index] {name} {len(arr)} 条, 至 {arr[-1]['day']}")
        except Exception as e:
            log(f"[index] {name} 失败: {e}")
    df = pd.DataFrame([{"date": d, **v} for d, v in sorted(rows.items())])
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


def fetch_qvix():
    import akshare as ak
    fns = {
        "qvix_50etf": ak.index_option_50etf_qvix,
        "qvix_300etf": ak.index_option_300etf_qvix,
        "qvix_500etf": ak.index_option_500etf_qvix,
    }
    merged = {}
    for name, fn in fns.items():
        try:
            d = fn().dropna(subset=["close"])
            d = d[d["close"] > 0]
            for _, r in d.iterrows():
                merged.setdefault(str(r["date"]), {})[name] = float(r["close"])
        except Exception as e:
            log(f"[qvix] {name} 失败: {e}")
    df = pd.DataFrame([{"date": d, **v} for d, v in sorted(merged.items())])
    df.to_csv(DATA / "qvix_daily.csv", index=False, encoding="utf-8-sig")
    return df


def fetch_global(idx_df):
    """外围市场日线（美/日/韩/新兴/恒指）→ 以 A 股交易日为索引的 as-of 对齐收益。

    对齐原则（无前视）：只用「A股当日收盘前已经收完」的最近一场海外交易——
      美股/日韩新ETF：海外日K标注日期 < A股当日（美股 t-1 场次在 A股 t 日早晨已收盘）
      恒指：收盘晚于A股 1 小时，同样取严格早于当日的最近一场。
    数据源：新浪（akshare index_us_stock_sina / stock_hk_index_daily_sina / stock_us_daily）。
    日本/韩国用 EWJ/EWY（美股上市 ETF）代理；新兴用 EEM。
    失败时回退本地缓存 global_daily.csv。
    """
    cache = DATA / "global_daily.csv"
    import akshare as ak
    srcs = [
        ("spx", "标普500", lambda: ak.index_us_stock_sina(symbol=".INX")),
        ("ndx", "纳斯达克", lambda: ak.index_us_stock_sina(symbol=".IXIC")),
        ("dji", "道琼斯", lambda: ak.index_us_stock_sina(symbol=".DJI")),
        ("hsi", "恒生指数", lambda: ak.stock_hk_index_daily_sina(symbol="HSI")),
        ("ewj", "日经EWJ", lambda: ak.stock_us_daily(symbol="EWJ")),
        ("ewy", "韩国EWY", lambda: ak.stock_us_daily(symbol="EWY")),
        ("eem", "新兴EEM", lambda: ak.stock_us_daily(symbol="EEM")),
    ]
    series = {}
    for key, name, fn in srcs:
        try:
            d = fn().copy()
            d["d"] = pd.to_datetime(d["date"])
            d = d[["d", "close"]].dropna().sort_values("d").reset_index(drop=True)
            for h in (1, 3, 5, 20):
                d[f"{key}_r{h}"] = d["close"] / d["close"].shift(h) - 1
            series[key] = d[["d"] + [f"{key}_r{h}" for h in (1, 3, 5, 20)]]
            log(f"[global] {name} 至 {d['d'].iloc[-1].date()}")
        except Exception as e:
            log(f"[global] {name} 失败: {e}")
    if not series:
        if cache.exists():
            log("[global] 全部失败，回退本地缓存")
            g = pd.read_csv(cache)
            return g, "cache"
        return None, "none"
    A = pd.DataFrame({"d": pd.to_datetime(idx_df["date"]).drop_duplicates().sort_values().reset_index(drop=True)})
    for key, d in series.items():
        A = pd.merge_asof(A, d, on="d", direction="backward", allow_exact_matches=False)
    A["glb1"] = A[[f"{k}_r1" for k in series]].mean(axis=1)
    A["glb5"] = A[[f"{k}_r5" for k in series]].mean(axis=1)
    A["glb20"] = A[[f"{k}_r20" for k in series]].mean(axis=1)
    A["date"] = A["d"].dt.strftime("%Y-%m-%d")
    out = A.drop(columns=["d"])
    out.to_csv(cache, index=False, encoding="utf-8-sig")
    return out, f"{len(series)}/{len(srcs)}"


def _contract_months(today=None):
    today = today or date.today()
    end_y, end_m = today.year, today.month + 6
    if end_m > 12:
        end_y, end_m = end_y + 1, end_m - 12
    return month_range(2023, 12, end_y, end_m)


def fetch_contracts(today=None, bootstrap=False):
    """逐合约期货日K（新浪）。增量：只补缺失合约 + 当前在市合约（近10日内到期及以后）。"""
    path = DATA / "contracts_raw.json"
    raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    months = _contract_months(today)
    need = []
    for p in PRODUCTS:
        for (yy, mm) in months:
            sym = f"{p}{yy % 100:02d}{mm:02d}"
            if bootstrap or sym not in raw or third_friday(yy, mm) >= (today or date.today()):
                need.append(sym)
    if not need:
        log(f"[contracts] 缓存完整（{len(raw)} 合约）")
        return raw

    def one(sym):
        url = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php/var%20_"
               f"{sym}=/InnerFuturesNewService.getDailyKLine?symbol={sym}")
        for _ in range(3):
            try:
                t = get(url, referer="https://finance.sina.com.cn/futures/quotes/IF0.shtml").text
                arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
                if not arr:
                    return sym, None
                return sym, [{"d": x["d"], "c": float(x["c"]), "v": float(x["v"]), "p": float(x["p"])} for x in arr]
            except Exception:
                continue
        return sym, None

    new = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(one, s): s for s in need}
        for f in as_completed(futs):
            sym, arr = f.result()
            if arr:
                raw[sym] = arr
                new += 1
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    log(f"[contracts] 更新 {new}/{len(need)} 个合约（共 {len(raw)}）")
    return raw


def rebuild_basis(raw, idx_df):
    idx_df = idx_df.copy()
    idx_df["date"] = pd.to_datetime(idx_df["date"]).dt.date
    idx_close = {r["date"]: r for _, r in idx_df.iterrows()}
    dates = sorted(d for d in idx_close.keys() if d >= CACHE_START)
    months = _contract_months()
    expiry = {(yy, mm): third_friday(yy, mm) for (yy, mm) in months}
    parsed = {}
    for sym, arr in raw.items():
        parsed[sym] = {datetime.strptime(it["d"], "%Y-%m-%d").date(): it for it in arr}

    def front_month(d):
        for (yy, mm) in months:
            if expiry[(yy, mm)] >= d:
                return (yy, mm)
        return None

    out = []
    for d in dates:
        row = {"date": d}
        for p in PRODUCTS:
            fm = front_month(d)
            if not fm:
                continue
            fsym = f"{p}{fm[0] % 100:02d}{fm[1]:02d}"
            row[f"{p.lower()}_symbol"] = fsym
            contr = parsed.get(fsym, {}).get(d)
            idx_px = idx_close[d].get(FUT_INDEX[p])
            if contr and idx_px and pd.notna(idx_px):
                dte = max((expiry[fm] - d).days, 1)
                basis = contr["c"] / idx_px - 1.0
                row[f"{p.lower()}_basis"] = basis * 100
                row[f"{p.lower()}_basis_ann"] = basis * 365.0 / dte * 100
                row[f"{p.lower()}_dte"] = dte
                row[f"{p.lower()}_front_vol"] = contr["v"]
                row[f"{p.lower()}_front_oi"] = contr["p"]
            oi_total, vol_total = 0.0, 0.0
            for (yy, mm) in months:
                it = parsed.get(f"{p}{yy % 100:02d}{mm:02d}", {}).get(d)
                if it:
                    oi_total += it["p"]
                    vol_total += it["v"]
            if oi_total > 0:
                row[f"{p.lower()}_oi_total"] = oi_total
                row[f"{p.lower()}_vol_total"] = vol_total
        out.append(row)
    df = pd.DataFrame(out)
    df.to_csv(DATA / "basis_daily.csv", index=False, encoding="utf-8-sig")
    return df


def update_option_stats(idx_df, bootstrap=False, refresh=False):
    """上交所/深交所期权每日统计（PCR）。增量：补最近缺失交易日；refresh 强制重采最近5日。"""
    import akshare as ak
    path = DATA / "option_daily.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    rows = old.to_dict("records") if len(old) else []
    if len(old) and "sse_ok" in old.columns:
        okmask = (old.get("sse_ok", 0).fillna(0) == 1) | (old.get("szse_ok", 0).fillna(0) == 1)
        done = set(str(x) for x in old.loc[okmask, "date"])
        rows = old.loc[okmask].to_dict("records")
    else:
        done = set()
    dates = [d for d in pd.to_datetime(idx_df["date"]).dt.date if d >= CACHE_START]
    if refresh and dates:
        done -= {str(d) for d in dates[-5:]}
    todo = [d for d in dates if str(d) not in done]
    if not bootstrap and len(old) >= 60:
        todo = todo[-15:]  # 增量：仅重试最近缺失的15个交易日（空缓存自动全量回补）
    if not todo:
        log(f"[opt] 期权统计缓存完整（{len(rows)}天）")
        return old
    log(f"[opt] 需补采 {len(todo)} 天期权统计…")

    def one(d):
        ds = d.strftime("%Y%m%d")
        rec = {"date": str(d)}
        try:
            sse = ak.option_daily_stats_sse(date=ds)
            if sse is not None and len(sse):
                for _, r in sse.iterrows():
                    code = str(r["合约标的代码"])
                    for ck, col in (("call_vol", "认购成交量"), ("put_vol", "认沽成交量"),
                                    ("call_oi", "未平仓认购合约数"), ("put_oi", "未平仓认沽合约数")):
                        rec[f"sse_{code}_{ck}"] = float(r[col])
                rec["sse_ok"] = 1
        except Exception:
            pass
        try:
            szse = ak.option_daily_stats_szse(date=ds)
            if szse is not None and len(szse):
                for _, r in szse.iterrows():
                    code = str(r["合约标的代码"])
                    def num(v):
                        return float(str(v).replace(",", ""))
                    rec[f"szse_{code}_call_vol"] = num(r["认购成交量"])
                    rec[f"szse_{code}_put_vol"] = num(r["认沽成交量"])
                    rec[f"szse_{code}_call_oi"] = num(r["未平仓认购合约数"])
                    rec[f"szse_{code}_put_oi"] = num(r["未平仓认沽合约数"])
                rec["szse_ok"] = 1
        except Exception:
            pass
        return rec

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(one, d): d for d in todo}
        cnt = 0
        for f in as_completed(futs):
            rows.append(f.result())
            cnt += 1
            if cnt % 40 == 0:
                log(f"[opt] {cnt}/{len(todo)}")
    df = pd.DataFrame(rows).sort_values("date").drop_duplicates(subset=["date"], keep="last")
    df = df[df["date"].astype(str) >= str(CACHE_START)]
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log(f"[opt] 期权统计共 {len(df)} 天，至 {df['date'].iloc[-1]}")
    return df


def _etf_closes():
    url = ("https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_=/CN_MarketDataService.getKLineData"
           "?symbol=sh510300&scale=240&ma=no&datalen=1023")
    t = get(url).text
    arr = json.loads(t[t.index("(") + 1: t.rindex(")")])
    return {datetime.strptime(it["day"], "%Y-%m-%d").date(): float(it["close"]) for it in arr}


def update_iv(idx_df, bootstrap=False, refresh=False):
    """510300 ATM IV + 25Δ偏度（上交所期权风险指标）。增量：补最近缺失交易日；refresh 强制重采最近5日。"""
    import akshare as ak
    import re
    path = DATA / "iv300_daily.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame()
    rows = old.to_dict("records") if len(old) else []
    if len(old) and "iv_atm" in old.columns:
        okmask = old["iv_atm"].notna()
        done = set(str(x) for x in old.loc[okmask, "date"])
        rows = old.loc[okmask].to_dict("records")
    else:
        done = set()
    dates = [d for d in pd.to_datetime(idx_df["date"]).dt.date if d >= CACHE_START]
    if refresh and dates:
        done -= {str(d) for d in dates[-5:]}
    todo = [d for d in dates if str(d) not in done]
    if not bootstrap and len(old) >= 60:
        todo = todo[-15:]
    if not todo:
        log(f"[iv] ATM IV 缓存完整（{len(rows)}天）")
        return old
    etf = _etf_closes()
    log(f"[iv] 需补采 {len(todo)} 天期权风险指标…")

    def atm_iv(df, d):
        spot = etf.get(d)
        if not spot or df is None or not len(df):
            return None
        df = df.copy()
        df["iv"] = pd.to_numeric(df["IMPLC_VOLATLTY"], errors="coerce")
        df["delta"] = pd.to_numeric(df["DELTA_VALUE"], errors="coerce")
        df = df[(df["iv"] > 0.01) & (df["iv"] < 2.0)]
        df["cp"] = df["CONTRACT_ID"].str[6]
        df["month"] = [None] * len(df)
        for i, cid in enumerate(df["CONTRACT_ID"]):
            try:
                s = str(cid)[7:]
                df.iloc[i, df.columns.get_loc("month")] = (2000 + int(s[0:2]), int(s[2:4]))
            except Exception:
                pass
        df = df.dropna(subset=["month"])
        df["expiry"] = [third_friday(y, m) for (y, m) in df["month"]]
        df["dte"] = [(e - d).days for e in df["expiry"]]
        df = df[df["dte"] >= 5]
        if not len(df):
            return None
        exp = sorted(df["expiry"].unique())[0]
        sub = df[df["expiry"] == exp]

        def interp(side):
            s = sub[sub["cp"] == side].copy()
            if not len(s):
                return None
            ks = []
            for cid in s["CONTRACT_ID"]:
                m = re.search(r"[AM](\d+)$", str(cid))
                ks.append(int(m.group(1)) / 1000.0 if m else None)
            s["strike"] = ks
            s = s.dropna(subset=["strike"]).sort_values("strike")
            if not len(s):
                return None
            below, above = s[s["strike"] <= spot], s[s["strike"] >= spot]
            if len(below) and len(above):
                b, a = below.iloc[-1], above.iloc[0]
                if a["strike"] == b["strike"]:
                    return float(b["iv"])
                wgt = (spot - b["strike"]) / (a["strike"] - b["strike"])
                return float(b["iv"] * (1 - wgt) + a["iv"] * wgt)
            return float(s.iloc[(s["strike"] - spot).abs().argmin()]["iv"])

        def ivd(side, target=0.25):
            s = sub[sub["cp"] == side].dropna(subset=["delta"]).copy()
            if not len(s):
                return None
            s["ad"] = s["delta"].abs()
            s = s[(s["ad"] > 0.10) & (s["ad"] < 0.45)]
            if not len(s):
                return None
            return float(s.iloc[(s["ad"] - target).abs().argmin()]["iv"])

        iv_c, iv_p = interp("C"), interp("P")
        if iv_c is None and iv_p is None:
            return None
        p25, c25 = ivd("P"), ivd("C")
        return {"date": str(d), "iv_call_atm": iv_c, "iv_put_atm": iv_p,
                "iv_atm": float(np.mean([x for x in (iv_c, iv_p) if x is not None])),
                "skew25": (p25 - c25) if (p25 and c25) else None,
                "expiry": str(exp), "dte": int((exp - d).days), "spot": spot}

    def one(d):
        ds = d.strftime("%Y%m%d")
        for _ in range(3):
            try:
                df = ak.option_risk_indicator_sse(date=ds)
                r = atm_iv(df, d)
                return r
            except Exception:
                continue
        return None

    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(one, d): d for d in todo}
        cnt = 0
        for f in as_completed(futs):
            r = f.result()
            if r:
                rows.append(r)
            cnt += 1
            if cnt % 40 == 0:
                log(f"[iv] {cnt}/{len(todo)}")
    df = pd.DataFrame(rows).sort_values("date").drop_duplicates(subset=["date"], keep="last")
    df = df[df["date"].astype(str) >= str(CACHE_START)]
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log(f"[iv] ATM IV 共 {len(df)} 天，至 {df['date'].iloc[-1]}")
    return df


# ================= 因子构建 =================
def pct_rank(s, win=252, minp=120):
    return s.rolling(win, min_periods=minp).rank(pct=True) * 100


def build_factors(idx, basis, opt, iv, qvix, gdf=None):
    df = idx.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.date
    basis = basis.copy(); basis["date"] = pd.to_datetime(basis["date"]).dt.date
    df = df.merge(basis, on="date", how="left")
    if len(opt):
        opt = opt.copy(); opt["date"] = opt["date"].astype(str).str[:10]
        opt["date"] = pd.to_datetime(opt["date"]).dt.date
        df = df.merge(opt, on="date", how="left")
    if len(iv):
        iv = iv.copy(); iv["date"] = pd.to_datetime(iv["date"]).dt.date
        df = df.merge(iv[["date", "iv_call_atm", "iv_put_atm", "iv_atm", "skew25"]], on="date", how="left")
    if len(qvix):
        qvix = qvix.copy(); qvix["date"] = pd.to_datetime(qvix["date"]).dt.date
        df = df.merge(qvix, on="date", how="left")
    if gdf is not None and len(gdf):
        g = gdf.copy()
        g["date"] = pd.to_datetime(g["date"]).dt.date
        keep = ["date"] + [c for c in g.columns if c.endswith(("_r1", "_r3", "_r5", "_r20")) or c in ("glb1", "glb5", "glb20")]
        df = df.merge(g[keep], on="date", how="left")
    for c in ("glb1", "glb5", "glb20"):
        if c not in df:
            df[c] = np.nan
    df = df.sort_values("date").reset_index(drop=True)

    # PCR
    for u in ("510300", "510050"):
        pc = f"sse_{u}_call_vol"
        pp = f"sse_{u}_put_vol"
        if pc in df and pp in df:
            df[f"pcrv_{u}"] = df[pp] / df[pc]
        else:
            df[f"pcrv_{u}"] = np.nan

    # 现货波动
    ret = df["sh000300"].pct_change()
    df["hv20"] = ret.rolling(20).std() * math.sqrt(252) * 100
    df["iv_hv_gap"] = df["iv_atm"] * 100 - df["hv20"]
    df["hs300_ret1"] = ret
    df["hs300_ret5"] = df["sh000300"] / df["sh000300"].shift(5) - 1

    # A股各指数 1/5/20 日收益（跨市场展示用）
    for code in ("sh000001", "sh000300", "sz399006", "sh000852"):
        if code in df:
            df[f"{code}_r1"] = df[code] / df[code].shift(1) - 1
            df[f"{code}_r5"] = df[code] / df[code].shift(5) - 1
            df[f"{code}_r20"] = df[code] / df[code].shift(20) - 1

    # 期货派生
    for p in ("if", "ic"):
        df[f"{p}_oi_chg5"] = df[f"{p}_oi_total"] / df[f"{p}_oi_total"].shift(5) - 1
        df[f"{p}_vior"] = df[f"{p}_vol_total"] / df[f"{p}_oi_total"]
    df["oi_reson"] = np.sign(df["hs300_ret5"]) * df["if_oi_chg5"]

    # 跨市场相对强弱（反转方向：A股相对越弱 → 分位越高 → 越偏多）
    df["rel5"] = df["hs300_ret5"] - df["glb5"]
    df["fwd5"] = df["sh000300"].shift(-5) / df["sh000300"] - 1  # 供条件统计（不参与评分）

    # 分位打分（0-100）
    df["z_iv"] = pct_rank(df["iv_atm"])
    df["z_pcr300"] = pct_rank(df["pcrv_510300"])
    df["z_pcr50"] = pct_rank(df["pcrv_510050"])
    df["z_oi"] = pct_rank(df["oi_reson"])
    df["z_vior"] = pct_rank(df["if_vior"])
    df["z_basis"] = pct_rank(df["ic_basis_ann"])
    df["z_rel"] = 100.0 - pct_rank(df["rel5"])
    df["score"] = (W["iv"] * df["z_iv"] + W["pcr300"] * df["z_pcr300"] + W["pcr50"] * df["z_pcr50"]
                   + W["oi"] * df["z_oi"] + W["vior"] * df["z_vior"] + W["basis"] * df["z_basis"]
                   + W["rel"] * df["z_rel"]) / W_SUM
    return df


def status_of(score):
    try:
        if score is None or not math.isfinite(float(score)):
            return "数据不足", "—", "gray"
    except Exception:
        return "数据不足", "—", "gray"
    if score >= 75:
        return "强烈偏多", "8-10成", "green"
    if score >= 60:
        return "偏多", "6-8成", "teal"
    if score >= 45:
        return "中性", "4-6成", "gold"
    if score >= 30:
        return "偏空", "2-4成", "red"
    return "强烈偏空", "0-2成", "darkred"


def signal_of(pct):
    if pct >= 80:
        return "强多"
    if pct >= 60:
        return "偏多"
    if pct >= 40:
        return "中性"
    if pct >= 20:
        return "偏空"
    return "强空"


# ================= 报告生成 =================
def load_holdings():
    p = PLATFORM / "报告" / "持仓追踪" / "持仓快照_latest.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        hs = sorted(d.get("holdings", []), key=lambda x: -x.get("weight", 0))[:8]
        return {
            "generated_at": d.get("generated_at"),
            "total_mv": round(d.get("total_mv_cny", 0) / 1e4, 1),
            "today_chg": d.get("today_chg_w"),
            "items": [{"name": h.get("name"), "code": h.get("code"), "weight": h.get("weight"),
                       "chg": h.get("chg"), "pnl": h.get("pnl_pct")} for h in hs],
        }
    except Exception:
        return None


def build_payload(df, basis, opt, qvix):
    # 最后有效行（各因子允许最多5个交易日填充；至少 6/7 个因子可用才计分）
    zcols = ["z_iv", "z_pcr300", "z_pcr50", "z_oi", "z_vior", "z_basis", "z_rel"]
    dff = df[zcols].ffill(limit=5)
    valid = dff.notna().sum(axis=1)
    cand = df[valid >= len(zcols) - 1]
    last = cand.iloc[-1] if len(cand) else df.iloc[-1]
    date_last = last["date"]

    def fv(d, col):
        s = df.loc[df["date"] <= d, col].dropna()
        return s.iloc[-1] if len(s) else np.nan

    def fdate(col):
        s = df.loc[:, ["date", col]].dropna()
        return str(s["date"].iloc[-1]) if len(s) else "—"

    zvals = {k: float(last[f"z_{k}"]) if pd.notna(last[f"z_{k}"]) else 50.0
             for k in ["iv", "pcr300", "pcr50", "oi", "vior", "basis", "rel"]}
    score_raw = float(last["score"])
    score_estimated = not math.isfinite(score_raw)
    score = (sum(W[k] * zvals[k] for k in W) / W_SUM) if score_estimated else score_raw
    status, pos, color = status_of(score)
    raw = {
        "iv": f"{fv(date_last,'iv_atm')*100:.2f}%" if pd.notna(fv(date_last, "iv_atm")) else "—",
        "pcr300": f"{fv(date_last,'pcrv_510300'):.2f}" if pd.notna(fv(date_last, "pcrv_510300")) else "—",
        "pcr50": f"{fv(date_last,'pcrv_510050'):.2f}" if pd.notna(fv(date_last, "pcrv_510050")) else "—",
        "oi": f"{fv(date_last,'oi_reson'):+.4f}" if pd.notna(fv(date_last, "oi_reson")) else "—",
        "vior": f"{fv(date_last,'if_vior'):.2f}" if pd.notna(fv(date_last, "if_vior")) else "—",
        "basis": f"{fv(date_last,'ic_basis_ann'):+.2f}%" if pd.notna(fv(date_last, "ic_basis_ann")) else "—",
        "rel": f"{fv(date_last,'rel5')*100:+.1f}pp" if pd.notna(fv(date_last, "rel5")) else "—",
    }
    srcd = {"iv": fdate("iv_atm"), "pcr300": fdate("pcrv_510300"), "pcr50": fdate("pcrv_510050"),
            "oi": fdate("oi_reson"), "vior": fdate("if_vior"), "basis": fdate("ic_basis_ann"),
            "rel": fdate("rel5")}

    factors = []
    for key, name, desc, wt in FACTOR_META:
        z = zvals[key]
        contrib = (z - 50) * wt / W_SUM
        factors.append({
            "key": key, "name": name, "desc": desc, "weight": wt,
            "raw": raw[key], "pct": round(z, 1), "contrib": round(contrib, 1),
            "signal": signal_of(z), "src": srcd[key],
        })

    # 叙事
    head = []
    head.append(f"综合评分 {score:.0f}（满分100），处于「{status}」区间，参考仓位 {pos}。")
    if score_estimated:
        head.append("⚠ 部分因子数据缺失，综合评分由各因子分位按中性 50 替代估算，仅供参考；请以分项信号为准。")
    ranked = sorted(factors, key=lambda x: x["contrib"], reverse=True)
    posi, nega = ranked[0], ranked[-1]
    if posi["contrib"] > 1:
        head.append(f"最大支撑来自「{posi['name']}」（分位 {posi['pct']:.0f}）。")
    if nega["contrib"] < -1:
        head.append(f"最大拖累来自「{nega['name']}」（分位 {nega['pct']:.0f}）。")
    p300 = fv(date_last, "pcrv_510300"); z300 = zvals["pcr300"]
    if pd.notna(p300):
        if z300 <= 5:
            head.append(f"沪深300期权 PCR 仅 {p300:.2f}，处于一年 {z300:.0f}% 分位（极度偏认购/情绪偏热），历史上追高风险偏高。")
        elif z300 >= 95:
            head.append(f"沪深300期权 PCR 达 {p300:.2f}，处于一年 {z300:.0f}% 分位（恐慌区间），历史反向偏多信号强。")
    ivpct = zvals["iv"]
    if ivpct >= 85:
        head.append(f"期权隐波处于一年 {ivpct:.0f}% 高位——恐慌定价充分，往往对应中期底部区域。")
    elif ivpct <= 15:
        head.append(f"期权隐波处于一年 {ivpct:.0f}% 低位——市场自满，警惕波动放大。")
    skew = fv(date_last, "skew25")
    skew_pct = None
    if pd.notna(skew):
        s = df.loc[df["date"] <= date_last, "skew25"].dropna().tail(252)
        if len(s) >= 60:
            skew_pct = float((s <= skew).mean() * 100)
            if skew_pct >= 90:
                head.append(f"25Δ偏度 {skew:+.2f} 处于一年 {skew_pct:.0f}% 高位——尾部保护需求旺盛，短期下行担忧浓。")
    icb = fv(date_last, "ic_basis_ann")
    if pd.notna(icb) and icb <= -10:
        head.append(f"IC 年化贴水 {icb:.1f}%（对冲拥挤/情绪偏弱），贴水快速收敛时通常伴随反弹。")

    def _state(a5, g5):
        if pd.isna(a5) or pd.isna(g5):
            return "数据不足"
        if g5 > 0.005 and a5 < -0.005:
            return "外强内弱"
        if g5 < -0.005 and a5 > 0.005:
            return "外弱内抗"
        if g5 > 0.005 and a5 > 0.005:
            return "外强内强"
        if g5 < -0.005 and a5 < -0.005:
            return "外弱内弱"
        return "分化"

    glb5n = fv(date_last, "glb5"); rel5n = fv(date_last, "rel5"); hs5n = fv(date_last, "hs300_ret5")
    if pd.notna(glb5n) and pd.notna(rel5n):
        stt = _state(hs5n, glb5n)
        if stt == "外弱内抗":
            head.append(f"⚠ 外弱内抗：外围5日 {glb5n*100:+.1f}% 而沪深300 {hs5n*100:+.1f}%。历史该组合未来5日均值约 -1%、胜率约27%（补跌风险，尤其高β）；需缩量+涨停恢复确认后再谈进攻。")
        elif stt == "外强内弱":
            head.append(f"外强内弱：外围5日 {glb5n*100:+.1f}% 而沪深300 {hs5n*100:+.1f}%。历史该组合5日均值约 +0.2%、胜率约51%（无显著方向），但外盘一旦转弱易补跌，关注创业板/高β。")
        elif stt == "外强内强":
            head.append(f"内外同涨：外围5日 {glb5n*100:+.1f}%、沪深300 {hs5n*100:+.1f}%；A股相对强弱 {rel5n*100:+.1f}pp，历史上相对偏强后短期易均值回归。")
        elif stt == "外弱内弱":
            head.append(f"内外同跌：外围5日 {glb5n*100:+.1f}%、沪深300 {hs5n*100:+.1f}%；相对强弱 {rel5n*100:+.1f}pp，等待外弱内抗+缩量企稳信号。")
        else:
            head.append(f"内外分化：外围5日 {glb5n*100:+.1f}%、沪深300 {hs5n*100:+.1f}%（相对 {rel5n*100:+.1f}pp）。")
    if score >= 85 or score <= 15:
        head.append("⚠️ 评分处于极端读数区：历史分档收益在此区间会衰减，注意仓位纪律与止盈止损。")
    late = []
    for k, nm in [("iv", "IV"), ("pcr300", "期权统计"), ("oi", "期货"), ("basis", "基差")]:
        if srcd[k] != str(date_last):
            late.append(f"{nm}数据截至 {srcd[k]}")
    if late:
        head.append("⏱ " + "，".join(late) + "（今日数据未发布或缺失，已按最近值计分）。")

    # 历史序列（图）
    hist_rows = df.dropna(subset=["score"]).tail(120)
    history = [{"d": r["date"].strftime("%m-%d"), "score": round(float(r["score"]), 1),
                "hs300": round(float(r["sh000300"]), 1)} for _, r in hist_rows.iterrows()]

    # 基差明细
    basis_tab = []
    for p in PRODUCTS:
        ann = fv(date_last, f"{p.lower()}_basis_ann")
        if pd.isna(ann):
            continue
        s_now = df.loc[df["date"] <= date_last, f"{p.lower()}_basis_ann"].dropna()
        chg5v = float(s_now.iloc[-1] - s_now.iloc[-6]) if len(s_now) > 6 else np.nan
        oi = fv(date_last, f"{p.lower()}_oi_total")
        basis_tab.append({
            "p": p, "symbol": str(fv(date_last, f"{p.lower()}_symbol") or "—"),
            "ann": round(float(ann), 2), "chg5": round(chg5v, 2) if pd.notna(chg5v) else None,
            "oi": round(float(oi) / 1e4, 2) if pd.notna(oi) else None,
        })

    # PCR 明细
    pcr_tab = []
    names = {"510050": "上证50ETF", "510300": "沪深300ETF", "510500": "中证500ETF",
             "588000": "科创50ETF", "588080": "科创板50ETF", "159919": "300ETF(深)",
             "159915": "创业板ETF(深)"}
    for code, nm in names.items():
        for pre in ("sse_", "szse_"):
            cv = f"{pre}{code}_call_vol"
            pv = f"{pre}{code}_put_vol"
            if cv in df and pv in df:
                v_now = fv(date_last, f"{pre}{code}_call_vol")
                p_now = fv(date_last, f"{pre}{code}_put_vol")
                oi_c = fv(date_last, f"{pre}{code}_call_oi")
                oi_p = fv(date_last, f"{pre}{code}_put_oi")
                if pd.notna(v_now) and v_now > 0:
                    pcr_tab.append({
                        "code": code, "name": nm,
                        "vol": round(float(v_now + p_now) / 1e4, 1),
                        "pcr_vol": round(float(p_now / v_now), 2),
                        "pcr_oi": round(float(oi_p / oi_c), 2) if pd.notna(oi_c) and oi_c else None,
                    })
                break

    # IV 明细
    iv_st = {
        "atm": fv(date_last, "iv_atm"), "call": fv(date_last, "iv_call_atm"),
        "put": fv(date_last, "iv_put_atm"), "skew": skew, "skew_pct": skew_pct,
        "hv20": fv(date_last, "hv20"), "gap": fv(date_last, "iv_hv_gap"),
        "pct": ivpct,
    }
    iv_st = {k: (round(float(v), 4) if v is not None and pd.notna(v) else None) for k, v in iv_st.items()}
    qnow = fv(date_last, "qvix_300etf")
    qdate = fdate("qvix_300etf")
    iv_st["qvix300"] = round(float(qnow), 2) if pd.notna(qnow) else None
    iv_st["qvix300_date"] = qdate

    # 跨市场相对强弱（展示 + 条件统计）
    glb = None
    glb1n = fv(date_last, "glb1"); rel5n = fv(date_last, "rel5")
    if pd.notna(rel5n):
        def _p(v):
            return round(float(v) * 100, 2) if pd.notna(v) else None
        a_rows = []
        for code, nm in [("sh000001", "上证指数"), ("sh000300", "沪深300"), ("sz399006", "创业板指"), ("sh000852", "中证1000")]:
            a_rows.append({"name": nm, "r1": _p(fv(date_last, f"{code}_r1")),
                           "r5": _p(fv(date_last, f"{code}_r5")), "r20": _p(fv(date_last, f"{code}_r20"))})
        ext_names = [("spx", "标普500"), ("ndx", "纳斯达克"), ("hsi", "恒生指数"),
                     ("ewj", "日经(EWJ代理)"), ("ewy", "韩国(EWY代理)"), ("eem", "新兴市场(EEM)")]
        ext_rows = []
        for key, nm in ext_names:
            ext_rows.append({"name": nm,
                             "r1": _p(fv(date_last, f"{key}_r1")),
                             "r5": _p(fv(date_last, f"{key}_r5")),
                             "r20": _p(fv(date_last, f"{key}_r20"))})
        dfe = df[df["date"] >= date(2024, 6, 1)].dropna(subset=["glb5", "fwd5"])

        def cond(mask):
            s = dfe[mask].dropna(subset=["fwd5"])
            if len(s) < 10:
                return None
            return {"n": int(len(s)), "fwd5": round(float(s["fwd5"].mean()) * 100, 2),
                    "win": int(round(float((s["fwd5"] > 0).mean()) * 100))}

        glb = {
            "date": str(date_last),
            "state": _state(hs5n, fv(date_last, "glb5")),
            "a5": _p(hs5n), "glb1": _p(glb1n), "glb5": _p(fv(date_last, "glb5")), "glb20": _p(fv(date_last, "glb20")),
            "rel5_pp": round(float(rel5n) * 100, 2),
            "strength_pct": round(100.0 - float(last["z_rel"]), 0),
            "a": a_rows, "ext": ext_rows,
            "cond": {"strong_weak": cond((dfe["glb5"] > 0.005) & (dfe["hs300_ret5"] < -0.005)),
                     "weak_strong": cond((dfe["glb5"] < -0.005) & (dfe["hs300_ret5"] > 0.005)),
                     "strong_weak_turn": cond((dfe["glb5"] > 0.005) & (dfe["hs300_ret5"] < -0.005) & (dfe["glb1"] < -0.008))},
        }

    # 近20日明细
    recent = []
    for _, r in df.dropna(subset=["score"]).tail(20).iloc[::-1].iterrows():
        chg = r["hs300_ret1"]
        recent.append({
            "d": str(r["date"]), "score": round(float(r["score"]), 1),
            "hs300": round(float(r["sh000300"]), 1),
            "chg": round(float(chg) * 100, 2) if pd.notna(chg) else None,
            "z_iv": round(float(r["z_iv"]), 0) if pd.notna(r["z_iv"]) else None,
            "z_pcr300": round(float(r["z_pcr300"]), 0) if pd.notna(r["z_pcr300"]) else None,
            "z_oi": round(float(r["z_oi"]), 0) if pd.notna(r["z_oi"]) else None,
            "z_basis": round(float(r["z_basis"]), 0) if pd.notna(r["z_basis"]) else None,
            "z_rel": round(float(r["z_rel"]), 0) if pd.notna(r["z_rel"]) else None,
        })

    # 持仓视角
    holdings = load_holdings()
    hold_view = None
    if holdings and holdings.get("items"):
        if score >= 60:
            advice = "择时偏多：大盘环境对组合有利，可按既定计划执行，但主题仓上限纪律不变。"
        elif score >= 45:
            advice = "择时中性：维持既定仓位，不追高不恐慌，等待评分方向性突破。"
        else:
            advice = "择时偏空：组合当前以机器人/半导体/算力等高β主题为主，与大盘短期方向同向波动；建议控制总仓位、暂停加仓，高弹性持仓严格执行个股止损，待评分回升至45上方再恢复进攻。"
        hold_view = {"gen": holdings.get("generated_at"), "total_mv": holdings.get("total_mv"),
                     "today": holdings.get("today_chg"), "items": holdings["items"], "advice": advice}

    checks = {"index": str(date_last), "opt": srcd["pcr300"], "iv": srcd["iv"],
              "fut": srcd["oi"], "basis": srcd["basis"], "qvix": qdate, "rel": srcd["rel"]}

    return {
        "date": str(date_last), "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "score": round(score, 1), "score_estimated": score_estimated, "status": status, "position": pos, "color": color,
        "headline": head, "factors": factors,
        "charts": {"history": history,
                   "radar": [{"name": m[1], "value": round(zvals[m[0]], 1)} for m in FACTOR_META]},
        "basis": basis_tab, "pcr": pcr_tab, "iv": iv_st, "global": glb,
        "recent": recent, "holdings": hold_view, "checks": checks,
        "validation": VALIDATION,
        "hs300": round(float(fv(date_last, "sh000300")), 2),
        "sh_idx": round(float(fv(date_last, "sh000001")), 2),
    }


# ================= 预测台账 / 因子自检 / 即时提示 =================
# (原始列, 有效方向符号)：rel 为反转因子，原始"相对强弱"与未来收益负相关，乘 -1 后统一为"有效 IC 越大越好"
FACTOR_RAW = {"iv": ("iv_atm", 1), "pcr300": ("pcrv_510300", 1), "pcr50": ("pcrv_510050", 1),
              "oi": ("oi_reson", 1), "vior": ("if_vior", 1), "basis": ("ic_basis_ann", 1),
              "rel": ("rel5", -1)}


def sp(a, b):
    m = a.notna() & b.notna()
    if int(m.sum()) < 30:
        return None
    return float(a[m].rank().corr(b[m].rank()))


def build_predictions(df):
    """每日预测台账：评分+因子落库，到期计算未来1/3/5/10日收益与命中。"""
    d = df.copy()
    for h in (1, 3, 5, 10):
        d[f"fwd{h}"] = d["sh000300"].shift(-h) / d["sh000300"] - 1
    keep = ["date", "score", "z_iv", "z_pcr300", "z_pcr50", "z_oi", "z_vior", "z_basis", "z_rel",
            "iv_atm", "pcrv_510300", "pcrv_510050", "oi_reson", "if_vior", "ic_basis_ann", "rel5", "glb5",
            "sh000300", "fwd1", "fwd3", "fwd5", "fwd10"]
    keep = [c for c in keep if c in d.columns]
    out = d.loc[d["score"].notna(), keep].copy().reset_index(drop=True)
    if not len(out):
        return out
    out = out.rename(columns={"sh000300": "hs300"})
    out["hit5"] = np.where(out["score"] >= 60, (out["fwd5"] > 0).astype(float),
                           np.where(out["score"] <= 40, (out["fwd5"] < 0).astype(float), np.nan))
    out["date"] = out["date"].astype(str)
    out.to_csv(DATA / "predictions.csv", index=False, encoding="utf-8-sig")
    return out


def build_verification(df, preds):
    """滚动IC自检：复合评分与各因子的有效性与矫正系数；写 verification.json。"""
    matured = preds[preds["fwd5"].notna()] if len(preds) else preds

    def ic_of(col, win):
        if not len(matured) or col not in matured:
            return None
        s = matured if win is None else matured.tail(win)
        return sp(s[col], s["fwd5"])

    def hit(win):
        if not len(matured) or "hit5" not in matured:
            return {"rate": None, "n": 0}
        strong = matured[matured["hit5"].notna()]
        s = strong if win is None else strong.tail(win)
        rate = round(float(s["hit5"].mean() * 100), 1) if len(s) >= 8 else None
        return {"rate": rate, "n": int(len(s))}

    comp = {"ic120": ic_of("score", 120), "ic250": ic_of("score", 250), "all": ic_of("score", None)}
    factors = []
    for key, (col, sgn) in FACTOR_RAW.items():
        ic120 = ic_of(col, 120)
        ic250 = ic_of(col, 250)
        # 统一到“有效方向”：反转因子取相反数后再评估健康度与矫正系数
        if ic120 is not None:
            ic120 = ic120 * sgn
        if ic250 is not None:
            ic250 = ic250 * sgn
        ic_use = ic120 if ic120 is not None else ic250
        tilt = 1.0 if ic_use is None else max(0.5, min(1.5, 1 + 1.5 * ic_use))
        health = "数据不足" if ic_use is None else ("有效" if ic_use >= 0.03 else ("失效" if ic_use <= -0.03 else "中性"))
        if health == "失效":
            tilt = min(tilt, 0.6)
        factors.append({"key": key, "ic120": round(ic120, 3) if ic120 is not None else None,
                        "ic250": round(ic250, 3) if ic250 is not None else None,
                        "tilt": round(tilt, 2), "health": health})
    low = comp["ic120"]
    model_health = "数据不足" if low is None else ("健康" if low >= 0.05 else ("偏弱" if low >= 0 else "失效预警"))
    ver = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "window": "滚动120/250个已完成5日预测（信号日收盘计）",
        "model_health": model_health,
        "composite": {k: (round(v, 3) if v is not None else None) for k, v in comp.items()},
        "hit": {"last20": hit(20), "last60": hit(60), "all": hit(None)},
        "factors": factors,
        "n_predictions": int(len(preds)), "n_matured": int(len(matured)),
    }
    (DATA / "verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=1), encoding="utf-8")
    return ver


def compute_adaptive(zvals, ver):
    """因子矫正：按滚动IC对基础权重做有界倾斜（0.5~1.5），归一化得到自适应权重。"""
    tilts = {f["key"]: f["tilt"] for f in (ver.get("factors") or [])}
    ws = {k: W[k] * float(tilts.get(k, 1.0)) for k in W}
    tot = sum(ws.values()) or 1.0
    score = sum(ws[k] * float(zvals.get(k, 50.0)) for k in W) / tot
    return round(score, 1), {k: round(ws[k] / tot, 3) for k in W}


def build_alerts(df, payload, ver, adaptive_score):
    """预测时即时生成机会/风险提示（供工作台概览展示），按日去重合并入 alerts.json。"""
    if not len(df):
        return []
    last = df.iloc[-1]
    hist = df.loc[df["score"].notna()]
    prev = hist.iloc[-1] if len(hist) else None
    date_s = str(last["date"])
    alerts = []

    def add(level, title, msg):
        alerts.append({"date": date_s, "level": level, "title": title, "msg": msg,
                       "ts": datetime.now().strftime("%Y-%m-%d %H:%M")})

    score = float(payload.get("score"))
    status, pos, _ = status_of(score)
    if payload.get("score_estimated"):
        add("warning", "择时因子数据缺失",
            "部分因子今日缺失，综合评分由各因子分位按中性 50 替代估算，仅供参考；请以分项信号为准。")
    if prev is not None and pd.notna(prev["score"]):
        ps = float(prev["score"])
        pstatus, ppos, _ = status_of(ps)
        if pstatus != status:
            lvl = "opportunity" if score > ps else "risk"
            add(lvl, f"择时状态切换：{pstatus} → {status}",
                f"综合评分 {ps:.0f}（{prev['date']}） → {score:.0f}，参考仓位调整为 {pos}（前值 {ppos}）。")

    def zof(k):
        v = last.get(f"z_{k}")
        return float(v) if pd.notna(v) else None

    pcr = last.get("pcrv_510300")
    if zof("pcr300") is not None and pd.notna(pcr):
        if zof("pcr300") <= 3:
            add("risk", "期权PCR处一年极低位（情绪偏热）",
                f"沪深300ETF期权认沽/认购成交比 {pcr:.2f}，一年{zof('pcr300'):.0f}%分位——历史上该状态后5日收益偏弱，追高需谨慎。")
        elif zof("pcr300") >= 97:
            add("opportunity", "期权PCR恐慌区（反向机会）",
                f"沪深300ETF期权认沽/认购成交比 {pcr:.2f}，一年{zof('pcr300'):.0f}%分位——恐慌抛售定价充分，历史上随后5日收益偏正。")
    if zof("iv") is not None:
        if zof("iv") >= 90:
            add("opportunity", "隐波一年高位：恐慌定价充分",
                f"510300期权ATM隐波处一年{zof('iv'):.0f}%分位，高波动率环境常对应中期底部区域；但需防波动率继续冲高。")
        elif zof("iv") <= 10:
            add("risk", "隐波一年低位：市场过度自满",
                f"510300期权ATM隐波仅一年{zof('iv'):.0f}%分位，低波动往往酝酿变盘，警惕单边行情放大。")
    skew = last.get("skew25")
    if pd.notna(skew):
        s_hist = df.loc[df["date"] <= last["date"], "skew25"].dropna().tail(252)
        if len(s_hist) >= 60:
            sk_pct = float((s_hist <= skew).mean() * 100)
            if sk_pct >= 95:
                add("risk", "25Δ偏度一年高位：尾部保护需求旺盛",
                    f"看跌-看涨25Δ隐波差 {skew:+.2f}（一年{sk_pct:.0f}%分位），期权市场为下行尾部支付高溢价，短期下行担忧浓。")
    icb = last.get("ic_basis_ann")
    if pd.notna(icb) and icb <= -12:
        add("opportunity", "IC深度贴水（对冲拥挤）",
            f"中证500期指年化基差 {icb:.1f}%，贴水极端反映对冲需求拥挤，收敛阶段常伴反弹（6-8月分红季需剔除）。")
    # 跨市场相对强弱（外围美日韩+新兴）
    glb5v = last.get("glb5")
    hs5v = last.get("hs300_ret5")
    if pd.notna(glb5v) and pd.notna(hs5v):
        state_x = "分化"
        if glb5v > 0.005 and hs5v < -0.005:
            state_x = "外强内弱"
            add("info", "外强内弱：内部供给主导",
                f"外围5日 {glb5v*100:+.1f}% 而沪深300 {hs5v*100:+.1f}%；2024-06以来该组合未来5日均值约 +0.2%、胜率约51%（无显著方向）；若外盘转弱易补跌，关注创业板/高β。")
            glb1v = last.get("glb1")
            if pd.notna(glb1v) and glb1v < -0.008:
                add("warning", "外盘转弱且A股相对弱：补跌风险",
                    f"最近一场外围加权 {glb1v*100:+.1f}%，叠加5日「外强内弱」结构；此类组合历史样本少但方向一致偏弱，优先控制高β仓位。")
        elif glb5v < -0.005 and hs5v > 0.005:
            state_x = "外弱内抗"
            add("risk", "外弱内抗：警惕补跌",
                f"外围5日 {glb5v*100:+.1f}% 而沪深300 {hs5v*100:+.1f}%；2024-06以来该组合未来5日均值约 -1%、胜率约27%，相对抗跌后补跌概率高（尤其高β）；等缩量+涨停恢复确认再谈进攻。")
        zr = zof("rel")
        if zr is not None and state_x not in ("外强内弱", "外弱内抗"):
            if zr >= 85:
                add("opportunity", "A股相对外围偏弱（一年低位）",
                    f"沪深300近5日相对外围偏离 {last.get('rel5', float('nan'))*100:+.1f}pp，强度分位处于一年低位；历史最低档未来5日均值约 +0.8%，极端落后后反弹概率较高。")
            elif zr <= 15:
                add("warning", "A股相对外围偏强（一年高位）",
                    f"沪深300近5日相对外围偏离 {last.get('rel5', float('nan'))*100:+.1f}pp，强度分位处于一年高位；历史上相对强势后5日易均值回归，注意高β兑现。")
    if score >= 85:
        add("warning", "评分极端偏多：注意收益衰减",
            "历史分档显示最高档未来5日收益会衰减，建议分批兑现而非追加。")
    if score <= 15:
        add("warning", "评分极端偏空：注意超跌反弹",
            "评分处于极端低区，历史上该区间收益分布不稳定，空仓者勿追空，持仓者执行止损纪律。")
    if abs(adaptive_score - score) >= 12:
        add("warning", "基础评分与自适应评分分歧",
            f"基础 {score:.0f} vs 自适应 {adaptive_score:.0f}：近期部分因子有效性与全样本不一致，请关注模型自检表。")
    if ver.get("model_health") == "失效预警":
        add("warning", "模型健康预警：滚动IC转负",
            "复合评分最近120个完成预测的IC为负，模型可能阶段性失效，暂停单独依赖评分加/减仓。")
    if not alerts:
        add("info", "今日无极端信号",
            f"综合评分 {score:.0f}（{status}），参考仓位 {pos}，各因子处于常态区间。")

    old = []
    try:
        p = DATA / "alerts.json"
        if p.exists():
            old = json.loads(p.read_text(encoding="utf-8")).get("items") or []
    except Exception:
        old = []
    merged = [a for a in old if str(a.get("date")) != date_s] + alerts
    merged = merged[-200:]
    (DATA / "alerts.json").write_text(
        json.dumps({"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "items": merged},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return alerts


HTML_TPL = r"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>大盘择时日报 · 期权期货因子 · __DATE__</title>
<style>
:root{
  --bg:#f7f5f0;--bg2:#f0ede5;--card:#fff;--card2:#fbfaf6;--bd:#e3ded2;--bd2:#d3ccbc;
  --t:#2b2b28;--t2:#5d5d54;--tm:#8b8b7e;
  --teal:#1f7a6f;--teal2:#e5f1ee;--gold:#a9781f;--gold2:#f6eeda;
  --red:#b23c32;--red2:#f7e6e3;--green:#2b7a4e;--green2:#e4f2e8;--darkred:#7d231b;
  --blue:#2f5f96;--blue2:#e6edf6;
  --shadow:0 1px 2px rgba(40,35,25,.05),0 8px 24px rgba(40,35,25,.05);
}
html[data-theme="dark"]{
  --bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card2:#191916;--bd:#2a2a25;--bd2:#3d3d35;
  --t:#d4cfc4;--t2:#9e9e90;--tm:#737368;
  --teal:#5eaaa0;--teal2:#1e2b29;--gold:#d4a853;--gold2:#2e2718;
  --red:#d4756b;--red2:#2e1e1c;--green:#6b9e6b;--green2:#1d2a1f;--darkred:#b4574d;
  --blue:#7aa2d4;--blue2:#1a2433;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 8px 24px rgba(0,0,0,.28);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--t);font-size:15px;line-height:1.7;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased}
.wrap{max-width:1120px;margin:0 auto;padding:0 22px 60px}
a{color:var(--teal);text-decoration:none}
.theme-toggle{position:fixed;top:16px;right:16px;z-index:99;background:var(--card);border:1px solid var(--bd);
  border-radius:999px;padding:7px 15px;font-size:13px;color:var(--t2);cursor:pointer;box-shadow:var(--shadow)}
.theme-toggle:hover{border-color:var(--teal);color:var(--teal)}
.hero{padding:44px 0 26px;border-bottom:1px solid var(--bd);display:flex;gap:34px;align-items:center;flex-wrap:wrap}
.kicker{font-size:12px;letter-spacing:.16em;color:var(--gold);font-weight:600}
h1{font-size:26px;margin:6px 0 8px;font-weight:700}
.sub{color:var(--t2);font-size:13.5px}
.gauge{width:172px;height:172px;border-radius:50%;flex:none;
  background:conic-gradient(var(--gcol) calc(var(--p)*1%), var(--bd) 0);display:grid;place-items:center;box-shadow:var(--shadow)}
.ginner{width:134px;height:134px;border-radius:50%;background:var(--card);display:flex;flex-direction:column;
  align-items:center;justify-content:center;gap:2px}
.ginner b{font-size:40px;line-height:1}
.ginner span{font-size:12px;color:var(--tm)}
.chip{display:inline-block;border-radius:999px;padding:4px 14px;font-size:13px;font-weight:600;color:#fff}
.status-row{display:flex;gap:10px;align-items:center;margin-top:10px;flex-wrap:wrap}
.pos{background:var(--card);border:1px solid var(--bd);border-radius:999px;padding:4px 14px;font-size:13px;color:var(--t2)}
h2{font-size:19px;margin:38px 0 14px;display:flex;align-items:center;gap:8px}
.headline{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:18px 22px;box-shadow:var(--shadow)}
.headline li{margin:5px 0}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:860px){.grid{grid-template-columns:1fr}.hero{gap:20px}}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:16px 18px;box-shadow:var(--shadow)}
.card h3{margin:0 0 10px;font-size:14.5px;color:var(--t2);font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13px}
th{color:var(--tm);font-weight:500;text-align:right;padding:6px 6px;border-bottom:1px solid var(--bd);white-space:nowrap}
td{text-align:right;padding:7px 6px;border-bottom:1px solid var(--bd);white-space:nowrap}
th:first-child,td:first-child{text-align:left;white-space:normal}
tr:last-child td{border-bottom:none}
.f-row{display:grid;grid-template-columns:180px 1fr 92px;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid var(--bd)}
.f-row:last-child{border-bottom:none}
.f-name{font-weight:600;font-size:13.5px}
.f-desc{font-size:11.5px;color:var(--tm);line-height:1.45;margin-top:2px}
.bar{height:9px;border-radius:6px;background:var(--bd);overflow:hidden;position:relative}
.bar>i{display:block;height:100%;border-radius:6px;background:var(--teal)}
.barlab{display:flex;justify-content:space-between;font-size:11px;color:var(--tm);margin-top:3px}
.sig{display:inline-block;border-radius:7px;padding:1px 9px;font-size:12px;font-weight:600}
.sig.g{background:var(--green2);color:var(--green)}.sig.r{background:var(--red2);color:var(--red)}
.sig.m{background:var(--blue2);color:var(--blue)}
.sig.w{background:var(--gold2);color:var(--gold)}
.contrib{font-variant-numeric:tabular-nums;font-weight:700}
.pill{background:var(--bg2);border-radius:8px;padding:2px 8px;font-size:12px;color:var(--t2)}
.chart{width:100%;height:320px}
.chart-s{width:100%;height:300px}
.note{font-size:12px;color:var(--tm)}
ul.bul{margin:8px 0;padding-left:20px}
ul.bul li{margin:4px 0;color:var(--t2);font-size:13px}
.footer{margin-top:44px;padding-top:16px;border-top:1px solid var(--bd);font-size:12px;color:var(--tm)}
.tag{font-size:11px;color:var(--tm);background:var(--bg2);border-radius:6px;padding:1px 7px;margin-left:6px}
.kv{display:flex;gap:14px;flex-wrap:wrap;margin:6px 0 4px}
.kv div{background:var(--bg2);border-radius:10px;padding:8px 12px;font-size:12.5px;color:var(--t2)}
.kv b{display:block;font-size:16px;color:var(--t)}
.alert-row{display:flex;gap:12px;padding:10px 4px;border-bottom:1px solid var(--bd);align-items:flex-start}
.alert-row:last-child{border-bottom:none}
.al-tag{flex:none;border-radius:7px;padding:1px 10px;font-size:12px;font-weight:700;color:#fff}
.alert-row.opportunity .al-tag{background:var(--green)}
.alert-row.risk .al-tag{background:var(--red)}
.alert-row.warning .al-tag{background:var(--gold)}
.alert-row.info .al-tag{background:var(--tm)}
.alert-row b{font-size:13.5px}
.alert-row .al-msg{font-size:12.5px;color:var(--t2);margin-top:2px}
</style>
</head>
<body>
<button class="theme-toggle" id="themeBtn">🌙 夜间</button>
<div class="wrap">
  <div class="hero">
    <div class="gauge" id="gauge" style="--p:__SCORE__;--gcol:__GCOL__">
      <div class="ginner"><b id="score">__SCORE__</b><span>综合评分 / 100</span></div>
    </div>
    <div style="flex:1;min-width:280px">
      <div class="kicker">A股大盘择时 · 期权期货 + 跨市场 · v1.2</div>
      <h1>综合评分 <span style="color:var(--gcol,var(--teal))" id="statusColor">__STATUS__</span></h1>
      <div class="status-row">
        <span class="chip" style="background:var(--__COLORKEY__)">__STATUS__</span>
        <span class="pos">参考仓位：__POSITION__</span>
        <span class="pos">报告日期：__DATE__（生成 __GEN__）</span>
        <button class="pos" id="timingRefreshBtn" title="重跑 deriv_timing.py，完整更新到最新状态" style="cursor:pointer;color:var(--teal);border-color:var(--teal);font:inherit">🔄 刷新报告</button>
      </div>
      <div class="sub" style="margin-top:10px">数据截至：指数 __C_INDEX__ ｜ 期权统计 __C_OPT__ ｜ 期权IV __C_IV__ ｜ 期货持仓 __C_FUT__ ｜ QVIX __C_QVIX__</div>
      <div class="sub" style="margin-top:4px">沪深300 __HS300__ ｜ 上证指数 __SH__</div>
    </div>
  </div>

  <h2>🧭 核心结论</h2>
  <div class="headline"><ul id="headline"></ul></div>

  <h2>🔔 今日提示（预测时生成 · 次日有效）</h2>
  <div class="card" id="alertCard"><div id="alertList"></div></div>

  <h2>🎛 七因子评分明细</h2>
  <div class="card">
    <div id="factorList"></div>
    <div class="note" style="margin-top:8px">分位=该因子在过去252个交易日中的相对位置（0-100）。贡献度=分位相对中位50按权重折算的综合分偏移。分位越高越偏多（跨市场相对强弱为反转方向：A股相对越弱分位越高）。</div>
  </div>

  <div class="grid" style="margin-top:16px">
    <div class="card"><h3>择时评分 vs 沪深300（近120个交易日）</h3><div id="histChart" class="chart"></div></div>
    <div class="card"><h3>因子分位雷达</h3><div id="radarChart" class="chart"></div></div>
  </div>

  <h2>🌍 跨市场相对强弱（A股 vs 美日韩/新兴）</h2>
  <div class="card" id="globalCard">
    <div class="kv" id="gKv"></div>
    <div class="grid" style="gap:14px;margin-top:10px">
      <div>
        <h3>A股近 1/5/20 日</h3>
        <table><thead><tr><th>市场</th><th>1日</th><th>5日</th><th>20日</th></tr></thead><tbody id="gABody"></tbody></table>
      </div>
      <div>
        <h3>外围近 1/5/20 日（截至A股收盘前最近一场）</h3>
        <table><thead><tr><th>市场</th><th>1日</th><th>5日</th><th>20日</th></tr></thead><tbody id="gEBody"></tbody></table>
      </div>
    </div>
    <ul class="bul" id="gNotes" style="margin-top:8px"></ul>
  </div>

  <h2>🧬 模型自检 · 因子健康</h2>
  <div class="grid">
    <div class="card">
      <h3>因子有效性（滚动IC）与权重矫正</h3>
      <table><thead><tr><th>因子</th><th>IC120</th><th>IC250</th><th>健康</th><th>矫正系数</th></tr></thead>
      <tbody id="verBody"></tbody></table>
      <div class="note" id="verNote" style="margin-top:6px"></div>
    </div>
    <div class="card">
      <h3>预测验证与自适应评分</h3>
      <div class="kv" id="verKv"></div>
      <ul class="bul" id="verBul"></ul>
    </div>
  </div>

  <h2>📊 市场状态明细</h2>
  <div class="grid">
    <div class="card">
      <h3>股指期货基差（主力当月，年化）</h3>
      <table><thead><tr><th>品种</th><th>合约</th><th>年化基差</th><th>5日变化(pp)</th><th>总持仓(万手)</th></tr></thead>
      <tbody id="basisBody"></tbody></table>
      <div class="note" style="margin-top:6px">负值=贴水（期货低于现货）。贴水深反映对冲需求强/情绪谨慎；极端贴水后收敛常伴随反弹。</div>
    </div>
    <div class="card">
      <h3>期权 PCR 与情绪（T日收盘）</h3>
      <table><thead><tr><th>标的</th><th>成交(万张)</th><th>成交PCR</th><th>持仓PCR</th></tr></thead>
      <tbody id="pcrBody"></tbody></table>
      <div class="note" style="margin-top:6px">PCR=认沽/认购。偏高=看跌需求旺（恐慌，反向偏多）；偏低=认购活跃（贪婪，谨慎追高）。</div>
    </div>
  </div>

  <div class="grid" style="margin-top:16px">
    <div class="card">
      <h3>波动率结构（510300 ETF期权）</h3>
      <div class="kv" id="ivKv"></div>
      <ul class="bul" id="ivNotes"></ul>
    </div>
    <div class="card">
      <h3>最近20个交易日信号轨迹</h3>
      <table><thead><tr><th>日期</th><th>评分</th><th>沪深300</th><th>涨跌%</th><th>IV分位</th><th>PCR分位</th><th>OI分位</th><th>相对</th></tr></thead>
      <tbody id="recentBody"></tbody></table>
    </div>
  </div>

  <h2>📌 持仓视角</h2>
  <div class="card" id="holdCard">
    <div class="note" id="holdAdvice"></div>
    <table style="margin-top:8px"><thead><tr><th>持仓</th><th>代码</th><th>权重%</th><th>当日涨跌%</th><th>持有收益%</th></tr></thead>
    <tbody id="holdBody"></tbody></table>
  </div>

  <h2>✅ 历史验证与模型纪律</h2>
  <div class="grid">
    <div class="card">
      <h3>回测表现（__VSAMPLE__）</h3>
      <table>
        <thead><tr><th></th><th>IC(5日)</th><th>年化</th><th>最大回撤</th><th>Sharpe</th></tr></thead>
        <tbody>
          <tr><td>择时模型</td><td>__VIC__</td><td>+__VANN__%</td><td>__VDD__%</td><td>__VSH__</td></tr>
          <tr><td>买入持有</td><td>—</td><td>+__VANNBH__%</td><td>__VDDBH__%</td><td>__VSHBH__</td></tr>
        </tbody>
      </table>
      <ul class="bul">
        <li>IC(5日)：评分与未来5日沪深300收益的秩相关（0.16≈显著正相关）；2025年 0.085 / 2026年 0.181，方向稳定。</li>
        <li>分档检验：最低两档未来5日均收益 ≈ -0.5%~+0.1%，第6-8档 ≈ +0.6%~+0.8%。</li>
      </ul>
    </div>
    <div class="card">
      <h3>使用纪律</h3>
      <ul class="bul">
        <li><b>择时是概率工具</b>：评分高≠必涨，只代表未来1-2周收益分布占优；单次信号胜率约55-60%。</li>
        <li><b>与个股分析分工</b>：本工具只回答「大盘短期偏多还是偏空」，个股买卖仍按 /analyze 双轨建议执行。</li>
        <li><b>分红季基差失真</b>：6-8月分红期贴水天然扩大，基差因子说服力下降。</li>
        <li><b>极端行情失效</b>：单边急跌/政策冲击中情绪因子会钝化，需结合成交量与政策面。</li>
        <li><b>PCR结构效应</b>：结构性产品与做市行为会长期压低PCR，故采用滚动分位而非绝对阈值。</li>
        <li><b>数据口径</b>：期权统计/IV为T日收盘后发布，期货/指数为当日收盘；盘中运行会标注滞后。</li>
      </ul>
    </div>
  </div>

  <div class="footer">
    数据源：新浪财经（指数/期货K线）、上交所期权风险指标与期权每日统计、深交所期权统计、中金所行情口径、akshare QVIX（备用）。
    <br>本报告为量化择时研究工具，不构成投资建议；市场有风险，决策需结合个券基本面与仓位管理。
  </div>
</div>

<script src="echarts.min.js"></script>
<script>
const P = __PAYLOAD__;
const FMT = (v,d=2)=> (v===null||v===undefined)?'—':Number(v).toFixed(d);
function cssv(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim()}
function sigClass(s){return {'强多':'g','偏多':'g','中性':'m','偏空':'r','强空':'r'}[s]||'m'}
function fmtSigned(v,d=2){if(v===null||v===undefined)return '—';const x=Number(v);return (x>0?'+':'')+x.toFixed(d)}

// headline
const hl = document.getElementById('headline');
P.headline.forEach(t=>{const li=document.createElement('li');li.textContent=t;hl.appendChild(li)});

// factors
const fl = document.getElementById('factorList');
P.factors.forEach(f=>{
  const row=document.createElement('div');row.className='f-row';
  const contrib=(f.contrib>0?'+':'')+f.contrib;
  const cColor=f.contrib>0.5?'var(--green)':(f.contrib<-0.5?'var(--red)':'var(--t2)');
  row.innerHTML=`
    <div><div class="f-name">${f.name}<span class="tag">权重 ${f.weight}</span></div><div class="f-desc">${f.desc}</div></div>
    <div><div class="bar"><i style="width:${f.pct}%;background:${f.pct>=60?'var(--green)':f.pct>=40?'var(--teal)':f.pct>=20?'var(--gold)':'var(--red)'}"></i></div>
      <div class="barlab"><span>现值 ${f.raw}</span><span>分位 ${FMT(f.pct,0)}</span></div></div>
    <div style="text-align:right"><span class="sig ${sigClass(f.signal)}">${f.signal}</span>
      <div class="contrib" style="color:${cColor};margin-top:4px">${contrib} 分</div></div>`;
  fl.appendChild(row);
});

// alerts（预测时生成，次日有效）
const LVL = {opportunity:'机会', risk:'风险', warning:'提醒', info:'信息'};
const alBox = document.getElementById('alertList');
if(P.alerts && P.alerts.length){
  alBox.innerHTML = P.alerts.map(a=>`<div class="alert-row ${a.level}"><span class="al-tag">${LVL[a.level]||'信息'}</span>
    <div><b>${a.title}</b><div class="al-msg">${a.msg}</div></div></div>`).join('');
}else{ alBox.innerHTML = '<div class="note">暂无提示</div>'; }

// verification / adaptive
const V = P.verification;
if(V){
  const FN = {iv:'隐波分位', pcr300:'PCR300', pcr50:'PCR50', oi:'增仓共振', vior:'成交持仓比', basis:'IC基差'};
  const vb = document.getElementById('verBody');
  (V.factors||[]).forEach(f=>{
    vb.innerHTML += `<tr><td>${FN[f.key]||f.key}</td><td>${f.ic120==null?'—':f.ic120.toFixed(3)}</td>
      <td>${f.ic250==null?'—':f.ic250.toFixed(3)}</td><td>${f.health}</td><td>×${f.tilt}</td></tr>`;
  });
  document.getElementById('verNote').textContent =
    `复合评分滚动IC120 = ${V.composite && V.composite.ic120!=null ? V.composite.ic120 : '—'}，模型健康：${V.model_health}。` +
    `矫正系数 1.0=不变，近期有效(IC≥0.03)最高加权×1.5，失效(IC≤-0.03)降权至≤×0.6。`;
  const kv = document.getElementById('verKv');
  const h = V.hit || {};
  kv.innerHTML = `<div>基础评分<b>${FMT(P.score,1)}</b></div><div>自适应评分<b>${FMT(P.adaptive && P.adaptive.score,1)}</b></div>` +
    `<div>预测台账<b>${V.n_predictions} 条</b></div><div>已验证<b>${V.n_matured} 条</b></div>` +
    `<div>近20次强信号命中<b>${h.last20 && h.last20.rate!=null ? h.last20.rate+'%' : '—'}</b></div>` +
    `<div>近60次命中<b>${h.last60 && h.last60.rate!=null ? h.last60.rate+'%' : '—'}</b></div>`;
  document.getElementById('verBul').innerHTML =
    '<li>强信号=评分≥60（预期涨）或≤40（预期跌），命中=5个交易日后方向一致。</li>' +
    '<li>自适应评分按近期因子 IC 对权重做有界倾斜；与基础评分分歧≥12分时在「今日提示」标注。</li>' +
    '<li>预测台账逐日落库 data/predictions.csv，可随时复核历史判断。</li>';
}

// 跨市场相对强弱
const G = P.global;
if(G){
  document.getElementById('gKv').innerHTML =
    `<div>相对结构<b>${G.state}</b></div>` +
    `<div>沪深300 5日<b>${fmtSigned(G.a5,2)}%</b></div>` +
    `<div>外围加权 5日<b>${fmtSigned(G.glb5,2)}%</b></div>` +
    `<div>相对强弱<b>${fmtSigned(G.rel5_pp,2)}pp</b></div>` +
    `<div>A股强度分位<b>${FMT(G.strength_pct,0)}</b></div>`;
  const gRows = arr => (arr||[]).map(x=>`<tr><td>${x.name}</td><td>${fmtSigned(x.r1,2)}%</td><td>${fmtSigned(x.r5,2)}%</td><td>${fmtSigned(x.r20,2)}%</td></tr>`).join('');
  document.getElementById('gABody').innerHTML = gRows(G.a);
  document.getElementById('gEBody').innerHTML = gRows(G.ext);
  const C = G.cond || {};
  const cf = (o,lab)=> o ? `<li>${lab}：n=${o.n}，未来5日均值 <b>${fmtSigned(o.fwd5,2)}%</b>，胜率 <b>${o.win}%</b>。</li>` : '';
  document.getElementById('gNotes').innerHTML =
    '<li>关系：外强内弱=内部供给主导（无显著方向，但外盘转弱易补跌）；外弱内抗=相对抗跌后5日补跌概率高（历史胜率约27%）；内外同涨时，A股相对偏强后短期易均值回归。</li>' +
    cf(C.strong_weak,'外强内弱(5日)') + cf(C.weak_strong,'外弱内抗(5日)') + cf(C.strong_weak_turn,'外强内弱+外盘转跌') +
    '<li>统计区间 2024-06 以来；日经/韩国用 EWJ/EWY（美股上市ETF）代理，均按「A股收盘前最近一场海外收盘」对齐，无前视。</li>';
}else{ document.getElementById('globalCard').style.display='none'; }

// tables
const bb=document.getElementById('basisBody');
P.basis.forEach(b=>{bb.innerHTML+=`<tr><td>${b.p}</td><td>${b.symbol}</td><td>${fmtSigned(b.ann,2)}%</td><td>${fmtSigned(b.chg5,2)}</td><td>${FMT(b.oi,1)}</td></tr>`});
const pb=document.getElementById('pcrBody');
P.pcr.forEach(p=>{pb.innerHTML+=`<tr><td>${p.name}</td><td>${FMT(p.vol,0)}</td><td>${FMT(p.pcr_vol,2)}</td><td>${p.pcr_oi===null?'—':FMT(p.pcr_oi,2)}</td></tr>`});

// iv
const iv=P.iv, kv=document.getElementById('ivKv');
const items=[['ATM隐波',iv.atm===null?'—':FMT(iv.atm*100,2)+'%'],['隐波分位',FMT(iv.pct,0)],['25Δ偏度',iv.skew===null?'—':fmtSigned(iv.skew,2)],
  ['偏度分位',iv.skew_pct===null?'—':FMT(iv.skew_pct,0)],['20日历史波动',iv.hv20===null?'—':FMT(iv.hv20,1)+'%'],
  ['IV-HV溢价',iv.gap===null?'—':fmtSigned(iv.gap,1)+'pp'],['QVIX(300ETF)',iv.qvix300===null?'—':FMT(iv.qvix300,1)+`（${iv.qvix300_date||'—'}）`]];
items.forEach(([k,v])=>{kv.innerHTML+=`<div>${k}<b>${v}</b></div>`});
const ivNote=document.getElementById('ivNotes');
if(iv.skew_pct!==null){ivNote.innerHTML+=`<li>25Δ偏度=${FMT(iv.skew,2)}（一年${FMT(iv.skew_pct,0)}%分位）：正值越大=虚值认沽相对认购越贵，尾部保护需求越高。</li>`}
if(iv.gap!==null){ivNote.innerHTML+=`<li>IV-HV溢价 ${fmtSigned(iv.gap,1)}pp：隐波相对实现波动${iv.gap>0?'偏高（期权不便宜）':'偏低'}。</li>`}

// recent
const rb=document.getElementById('recentBody');
P.recent.forEach(r=>{rb.innerHTML+=`<tr><td>${r.d}</td><td><b>${FMT(r.score,1)}</b></td><td>${FMT(r.hs300,1)}</td>
  <td style="color:${(r.chg||0)>=0?'var(--red)':'var(--green)'}">${fmtSigned(r.chg,2)}</td>
  <td>${r.z_iv===null?'—':FMT(r.z_iv,0)}</td><td>${r.z_pcr300===null?'—':FMT(r.z_pcr300,0)}</td><td>${r.z_oi===null?'—':FMT(r.z_oi,0)}</td>
  <td>${r.z_rel===null||r.z_rel===undefined?'—':FMT(r.z_rel,0)}</td></tr>`});

// holdings
if(P.holdings){
  document.getElementById('holdAdvice').textContent =
    `快照 ${P.holdings.gen||''} ｜ 持仓市值 ${P.holdings.total_mv||'—'} 万 ｜ 当日加权涨跌 ${P.holdings.today??'—'}%。` + P.holdings.advice;
  const hb=document.getElementById('holdBody');
  P.holdings.items.forEach(h=>{hb.innerHTML+=`<tr><td>${h.name}</td><td>${h.code}</td><td>${FMT(h.weight,1)}</td>
    <td style="color:${(h.chg||0)>=0?'var(--red)':'var(--green)'}">${h.chg===null||h.chg===undefined?'—':fmtSigned(h.chg,2)}</td>
    <td style="color:${(h.pnl||0)>=0?'var(--red)':'var(--green)'}">${h.pnl===null||h.pnl===undefined?'—':fmtSigned(h.pnl,1)}</td></tr>`});
}else{document.getElementById('holdCard').style.display='none'}

// charts
let histChart, radarChart;
function renderCharts(){
  if(typeof echarts==='undefined'){return}
  const t2=cssv('--t2'),tm=cssv('--tm'),bd=cssv('--bd');
  if(!histChart){histChart=echarts.init(document.getElementById('histChart'))}
  const h=P.charts.history;
  histChart.setOption({
    backgroundColor:'transparent',
    tooltip:{trigger:'axis'},
    legend:{textStyle:{color:t2},top:0},
    grid:{left:50,right:58,top:34,bottom:26},
    xAxis:{type:'category',data:h.map(x=>x.d),axisLabel:{color:tm,fontSize:10},axisLine:{lineStyle:{color:bd}}},
    yAxis:[{type:'value',min:0,max:100,axisLabel:{color:tm},splitLine:{lineStyle:{color:bd,opacity:.35}}},
           {type:'value',scale:true,axisLabel:{color:tm},splitLine:{show:false}}],
    series:[
      {name:'择时评分',type:'line',data:h.map(x=>x.score),smooth:true,symbol:'none',
        lineStyle:{width:2.5,color:cssv('--teal')},
        areaStyle:{opacity:.10,color:cssv('--teal')},
        markLine:{silent:true,symbol:'none',label:{color:tm,fontSize:10},lineStyle:{type:'dashed',color:tm,opacity:.6},
          data:[{yAxis:60,label:{formatter:'偏多60'}},{yAxis:45,label:{formatter:'中45'}},{yAxis:30,label:{formatter:'空30'}}]}},
      {name:'沪深300',type:'line',yAxisIndex:1,data:h.map(x=>x.hs300),smooth:true,symbol:'none',
        lineStyle:{width:1.6,color:cssv('--gold')}}
    ]
  },true);
  if(!radarChart){radarChart=echarts.init(document.getElementById('radarChart'))}
  radarChart.setOption({
    backgroundColor:'transparent',
    tooltip:{},
    radar:{indicator:P.charts.radar.map(x=>({name:x.name,max:100,min:0})),
      axisName:{color:t2,fontSize:11},splitLine:{lineStyle:{color:bd}},splitArea:{show:false},
      axisLine:{lineStyle:{color:bd}}},
    series:[{type:'radar',data:[{value:P.charts.radar.map(x=>x.value),name:'分位',
      areaStyle:{opacity:.25,color:cssv('--teal')},lineStyle:{width:2,color:cssv('--teal')},symbolSize:4,
      itemStyle:{color:cssv('--teal')}}]}]
  },true);
}
window.addEventListener('resize',()=>{histChart&&histChart.resize();radarChart&&radarChart.resize()});

// theme
const btn=document.getElementById('themeBtn');
function applyTheme(t){
  document.documentElement.dataset.theme=t;
  localStorage.setItem('theme',t);
  btn.textContent = t==='dark'?'☀️ 白天':'🌙 夜间';
  renderCharts();
}
btn.onclick=()=>applyTheme(document.documentElement.dataset.theme==='dark'?'light':'dark');
applyTheme(localStorage.getItem('theme')||'light');

// 头部「刷新报告」= 触发底部任务刷新控件的同一提交逻辑
const timingRefreshBtn=document.getElementById('timingRefreshBtn');
if(timingRefreshBtn) timingRefreshBtn.addEventListener('click',()=>{
  const b=document.getElementById('bd-tr-btn');
  if(b) b.click();
});
</script>
</body>
</html>
"""


def write_reports(payload, quiet=False):
    import shutil
    # echarts 本地化
    target_js = BASE / "echarts.min.js"
    if not target_js.exists():
        src = PLATFORM / "报告" / "底部推演" / "echarts.min.js"
        if src.exists():
            shutil.copyfile(src, target_js)
    html = (HTML_TPL
            .replace("__DATE__", payload["date"])
            .replace("__GEN__", payload["generated_at"])
            .replace("__SCORE__", str(payload["score"]))
            .replace("__STATUS__", payload["status"])
            .replace("__POSITION__", payload["position"])
            .replace("__COLORKEY__", payload["color"])
            .replace("__GCOL__", f"var(--{payload['color']})")
            .replace("__C_INDEX__", payload["checks"]["index"])
            .replace("__C_OPT__", payload["checks"]["opt"])
            .replace("__C_IV__", payload["checks"]["iv"])
            .replace("__C_FUT__", payload["checks"]["fut"])
            .replace("__C_QVIX__", payload["checks"]["qvix"])
            .replace("__HS300__", f"{payload['hs300']}")
            .replace("__SH__", f"{payload['sh_idx']}")
            .replace("__VSAMPLE__", VALIDATION["sample"])
            .replace("__VIC__", f"{VALIDATION['ic5']}")
            .replace("__VANN__", f"{VALIDATION['ann']}")
            .replace("__VDD__", f"{VALIDATION['dd']}")
            .replace("__VSH__", f"{VALIDATION['sharpe']}")
            .replace("__VANNBH__", f"{VALIDATION['ann_bh']}")
            .replace("__VDDBH__", f"{VALIDATION['dd_bh']}")
            .replace("__VSHBH__", f"{VALIDATION['sharpe_bh']}")
            .replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False)))
    # 注入工作台任务刷新控件：报告内「🔄 刷新报告」→ POST /api/jobs{task:'timing'} → 重跑后跳到最新日报
    try:
        widget = TASK_WIDGET.read_text(encoding="utf-8")
        meta = {"task": "timing", "title": "大盘择时", "date": "", "auto_date": False,
                "refresh": True, "reload_url": "大盘择时日报.html", "match": "大盘择时"}
        widget = widget.replace("__TASK_REFRESH_META__", json.dumps(meta, ensure_ascii=False))
        html = html.replace("</body>", widget + "\n</body>")
    except Exception as e:
        log(f"[widget] 刷新控件注入失败: {e}")
    dated = BASE / f"大盘择时_{payload['date']}.html"
    latest = BASE / "大盘择时日报.html"
    dated.write_text(html, encoding="utf-8")
    latest.write_text(html, encoding="utf-8")
    (DATA / "latest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return dated, latest


def main():
    global QUIET
    ap = argparse.ArgumentParser()
    ap.add_argument("--bootstrap", action="store_true", help="首次全量构建缓存")
    ap.add_argument("--refresh", action="store_true", help="强制重采最近5个交易日数据（报告按钮使用）")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--open", action="store_true")
    args = ap.parse_args()
    QUIET = args.quiet
    t0 = datetime.now()

    # 1) 数据更新
    idx = fetch_indexes()
    qvix = fetch_qvix()
    raw = fetch_contracts(bootstrap=args.bootstrap)
    basis = rebuild_basis(raw, idx)
    opt = update_option_stats(idx, bootstrap=args.bootstrap, refresh=args.refresh)
    iv = update_iv(idx, bootstrap=args.bootstrap, refresh=args.refresh)
    gdf, gstatus = fetch_global(idx)

    # 2) 因子与评分
    df = build_factors(idx, basis, opt, iv, qvix, gdf)
    df.to_csv(DATA / "timing_history.csv", index=False, encoding="utf-8-sig")
    payload = build_payload(df, basis, opt, qvix)

    # 2.5) 预测台账 / 因子自检 / 即时提示 / 自适应评分
    preds = build_predictions(df)
    ver = build_verification(df, preds)
    zvals = {f["key"]: f["pct"] for f in payload["factors"]}
    adapt_score, adapt_w = compute_adaptive(zvals, ver)
    payload["adaptive"] = {"score": adapt_score, "weights": adapt_w, "model_health": ver.get("model_health")}
    payload["verification"] = ver
    payload["alerts"] = build_alerts(df, payload, ver, adapt_score)
    payload["pred_stats"] = {"n_predictions": ver["n_predictions"], "n_matured": ver["n_matured"]}

    # 3) 报告
    dated, latest = write_reports(payload)
    el = (datetime.now() - t0).total_seconds()

    # 4) 控制台摘要
    print("=" * 62)
    print(f"大盘择时日报  {payload['date']}   综合评分 {payload['score']:.1f} → {payload['status']}（参考仓位 {payload['position']}）")
    print(f"自适应评分 {adapt_score:.1f} | 模型健康 {ver.get('model_health')} | 预测 {ver['n_predictions']} 条（已验证 {ver['n_matured']}）")
    print("-" * 62)
    for f in payload["factors"]:
        print(f"  {f['name']:<18} 现值 {f['raw']:>10}  分位 {f['pct']:>5.0f}  贡献 {f['contrib']:+.1f}  {f['signal']}  [{f['src']}]")
    glb = payload.get("global")
    if glb:
        print(f"  🌍 跨市场：{glb['state']} | 沪深300 5日 {glb['a5']:+.2f}% vs 外围5日 {glb['glb5']:+.2f}% "
              f"(相对 {glb['rel5_pp']:+.2f}pp, 强度分位 {glb['strength_pct']:.0f})")
    print("-" * 62)
    for line in payload["headline"]:
        print("  · " + line)
    if payload["alerts"]:
        print("-" * 62)
        print("  🔔 今日提示：")
        for a in payload["alerts"]:
            print(f"    [{a['level']}] {a['title']}：{a['msg']}")
    h = payload["holdings"]
    if h:
        print("-" * 62)
        print("  📌 持仓视角: " + h["advice"])
    print("-" * 62)
    print(f"报告: {dated}")
    print(f"耗时 {el:.0f}s")
    if args.open:
        import os
        os.startfile(str(latest))


if __name__ == "__main__":
    main()
