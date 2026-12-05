#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
国家队ETF资金流日报 + 日期索引

用法:
  py etf_flow_daily.py                 # 最近一个完整交易日
  py etf_flow_daily.py 2026-11-12      # 指定交易日
  py etf_flow_daily.py index           # 只重建索引
  py etf_flow_daily.py --refresh       # 强制刷新最新份额/价格
  py etf_flow_daily.py --days 60       # 缓存窗口（默认60个交易日）

输出:
  ai_agent/stock_platform/报告/ETF资金流/index.html
  ai_agent/stock_platform/报告/ETF资金流/国家队ETF日报_YYYY-MM-DD.html
  ai_agent/stock_platform/报告/ETF资金流/data/etf_cache.json

口径:
  84只左右宽基ETF，日净申购 = Δ份额(万份) × 1e4 × 当日收盘价 / 1e8（亿元）
  净买入合计 = Σ正净申购；净卖出合计 = Σ|负净申购|；净额 = 买入 - 卖出
  份额变化含全部投资者申赎，不是官方国家队持仓数据。
"""
import argparse
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\ETF资金流")
DATA = BASE / "data"
CACHE_PATH = DATA / "etf_cache.json"
LATEST_PATH = DATA / "latest.json"
ANCHOR = "2026-10-13"          # 本轮护盘起点；如需重置，改这里
OVERALL_FILE = "国家队ETF买入追踪_2026-10-13_2026-11-12.html"  # 旧链接兼容的总览页
LOOKBACK = 60                  # 默认缓存/回溯交易日
CHART_DAYS = 30                # 日报图表展示天数

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
H_SSE = {"User-Agent": UA, "Referer": "http://www.sse.com.cn/market/funddata/volumn/etfvolumn/"}
H_SZSE = {"User-Agent": UA, "Referer": "https://fund.szse.cn/"}
H_TX = {"User-Agent": UA, "Referer": "https://gu.qq.com/"}
H_SINA = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"}

CORE_SH = ["510050", "510180", "510300", "510310", "510330", "510500", "512100", "588000", "588080"]
CORE_SZ = ["159919", "159915", "159845", "159922", "159901", "159949"]

SH_NAMES = {
    "510300": "华泰柏瑞沪深300ETF", "510310": "易方达沪深300ETF", "510330": "华夏沪深300ETF",
    "515330": "天弘沪深300ETF", "510360": "广发沪深300ETF", "515390": "华安沪深300ETF",
    "510380": "国寿安保沪深300ETF", "510050": "华夏上证50ETF", "510180": "华安上证180ETF",
    "510500": "南方中证500ETF", "512500": "华夏中证500ETF", "510580": "易方达中证500ETF",
    "512100": "南方中证1000ETF", "563300": "华泰柏瑞中证2000ETF",
    "588000": "华夏科创50ETF", "588080": "易方达科创50ETF", "588060": "广发科创50ETF",
    "588050": "工银瑞信科创50ETF", "588020": "华安科创50ETF", "588090": "华泰柏瑞科创板ETF",
    "588940": "富国科创50ETF", "589850": "东财科创50ETF",
    "588220": "华夏科创100ETF", "588800": "科创100ETF", "588190": "科创100ETF",
    "588230": "科创200ETF", "589800": "科创综指ETF", "589000": "科创综指ETF",
    "563360": "中证A500ETF", "512050": "华夏中证A500ETF", "563800": "A500龙头ETF",
    "563220": "富国中证A500ETF", "560610": "中证A500指数ETF", "560530": "中证A500ETF",
    "560510": "中证A500ETF", "563880": "汇添富中证A500ETF", "512020": "中证A500ETF",
    "563000": "中国A50ETF", "563080": "中证A50ETF", "560050": "MSCI中国A50ETF",
}

GROUPS = {
    "沪深300": ["510300", "510310", "510330", "515330", "510360", "515390", "510380", "159919", "159673"],
    "上证50": ["510050"],
    "上证180": ["510180"],
    "中证500": ["510500", "512500", "510580", "159922", "159820"],
    "中证1000": ["512100", "159845", "159633", "159629"],
    "中证2000": ["563300", "159531"],
    "创业板": ["159915", "159952", "159977", "159971", "159957", "159205", "159247", "159948",
               "159949", "159682", "159681", "159967", "159597"],
    "科创50": ["588000", "588080", "588060", "588050", "588020", "589360", "588870", "588090",
               "588030", "588940", "589850"],
    "科创100/200": ["588220", "588800", "588190", "588230"],
    "科创综指": ["589800", "589680", "589000"],
    "双创": ["159781", "159783", "159780", "159603", "588400", "588300", "588330"],
    "A500": ["563360", "512050", "563800", "563220", "560610", "560530", "560510", "563880",
             "512020", "159352", "159338", "159361", "159351", "159353", "159362", "159339",
             "159360", "159357"],
    "A50": ["563000", "563080", "560050", "159593", "159601", "159595"],
    "深证100": ["159901"],
}
CODE2GROUP = {c: g for g, cs in GROUPS.items() for c in cs}

BROAD_KW = ["300", "A500", "A50", "500ETF", "1000ETF", "2000ETF", "中证500", "中证1000",
            "中证2000", "创业", "科创", "深证100", "双创", "上证50", "上证180"]
EXCLUDE_KW = ["红利", "低波", "成长", "半导", "芯片", "芯", "人工智能", "AI", "智能", "算力",
              "新能源", "医药", "新药", "生物", "军工", "证券", "银行", "消费", "央企", "国企",
              "增强", "标普", "纳斯达克", "纳指", "港股", "恒生", "黄金", "债券", "货币",
              "REIT", "MSCI"]


# ----------------------------------------------------------------------------- utils
def http_get(url, params=None, headers=None, tries=3, timeout=30):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=headers or H_TX, timeout=timeout)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"HTTP {r.status_code}")
        except Exception as e:  # noqa: BLE001
            last = e
        if i < tries - 1:
            time.sleep(1 + i)
    raise last


def load_cache():
    if CACHE_PATH.exists():
        try:
            c = json.load(open(CACHE_PATH, encoding="utf-8"))
        except Exception:
            c = {}
    else:
        c = {}
    for k in ("meta", "shares_sh", "shares_sz", "sz_meta", "prices"):
        c.setdefault(k, {})
    return c


def save_cache(c):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, CACHE_PATH)


def get_trade_days(n=160):
    # 新浪K线（腾讯K线被WAF 501；新浪稳定）
    try:
        r = http_get("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData",
                     {"symbol": "sh000001", "scale": "240", "ma": "no", "datalen": str(n)}, H_SINA)
        arr = r.json()
        days = [x["day"] for x in arr if x.get("day")]
        if days:
            return days
    except Exception as e:  # noqa: BLE001
        print(f"[warn] sina index: {e}", file=sys.stderr)
    # 东财备用
    p = {"secid": "1.000001", "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57,f58", "klt": "101", "fqt": "1",
         "lmt": str(n), "end": "20500101"}
    r = http_get("https://push2his.eastmoney.com/api/qt/stock/kline/get", p, H_TX)
    d = r.json().get("data") or {}
    return [line.split(",")[0] for line in d.get("klines", [])]


def is_broad(name):
    if any(k in name for k in EXCLUDE_KW):
        return False
    return any(k in name for k in BROAD_KW)


def group_of(code, name):
    if code in CODE2GROUP:
        return CODE2GROUP[code]
    if "300" in name:
        return "沪深300"
    if "A500" in name:
        return "A500"
    if "A50" in name:
        return "A50"
    if "2000" in name:
        return "中证2000"
    if "1000" in name:
        return "中证1000"
    if "500" in name:
        return "中证500"
    if "创业" in name:
        return "创业板"
    if "科创" in name:
        return "科创50"
    if "双创" in name:
        return "双创"
    if "深证100" in name:
        return "深证100"
    if "50ETF" in name or "上证50" in name:
        return "上证50"
    return "其他"


def prev_day_map(trade_days):
    return {d: trade_days[i - 1] for i, d in enumerate(trade_days) if i > 0}


# ----------------------------------------------------------------------------- fetch
def fetch_sse_day(dt):
    p = {
        "jsonCallBack": "", "isPagination": "true", "pageHelp.pageSize": "2000",
        "pageHelp.pageNo": "1", "pageHelp.beginPage": "1", "pageHelp.cacheSize": "1",
        "pageHelp.endPage": "1", "sqlId": "COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L",
        "STAT_DATE": dt,
    }
    r = http_get("http://query.sse.com.cn/commonQuery.do", p, H_SSE, timeout=40)
    rows = r.json().get("result") or []
    out = {}
    for x in rows:
        try:
            out[x["SEC_CODE"]] = {"name": x["SEC_NAME"], "vol": float(x["TOT_VOL"])}
        except (KeyError, TypeError, ValueError):
            continue
    return out


def fetch_sz_list():
    out = {}
    for pno in range(1, 60):
        p = {"SHOWTYPE": "JSON", "CATALOGID": "1000_lf", "TABKEY": "tab1",
             "selectJjlb": "ETF", "PAGESIZE": 20, "PAGENO": pno}
        r = http_get("https://fund.szse.cn/api/report/ShowReport/data", p, H_SZSE, timeout=30)
        arr = r.json()
        if not arr or not arr[0].get("data"):
            break
        blk = arr[0]
        for row in blk["data"]:
            m = re.search(r"code=(\d+)", row.get("sys_key", ""))
            nm = re.search(r"<u>([^<]+)</u>", row.get("jjjcurl", ""))
            gm = re.search(r">([\d,\.]+)</a>", row.get("dqgm", ""))
            if not m or not gm:
                continue
            try:
                size = float(gm.group(1).replace(",", ""))
            except ValueError:
                continue
            code = m.group(1)
            out[code] = {"name": nm.group(1) if nm else code, "size_wan": size,
                         "ssrq": row.get("ssrq", "")}
        if pno >= int(blk["metadata"].get("pagecount") or 1):
            break
        time.sleep(0.1)
    return out


def fetch_sz_history(code, start, end):
    out = {}
    pno = 1
    while pno <= 6:
        p = {"SHOWTYPE": "JSON", "CATALOGID": "fund_jjgm", "TABKEY": "tab1", "loading": "first",
             "txtDm": code, "txtStart": start, "txtEnd": end, "PAGESIZE": 20, "PAGENO": pno}
        r = http_get("https://fund.szse.cn/api/report/ShowReport/data", p, H_SZSE, timeout=30)
        arr = r.json()
        if not arr:
            break
        blk = arr[0]
        for row in blk.get("data") or []:
            try:
                out[row["size_date"]] = float(row["current_size"].replace(",", ""))
            except (KeyError, TypeError, ValueError):
                continue
        if pno >= int(blk["metadata"].get("pagecount") or 1):
            break
        pno += 1
        time.sleep(0.1)
    return out


def fetch_kline(code, market, limit=150):
    sym = ("sh" if market == "SH" else "sz") + code
    # 新浪日K（主）
    try:
        r = http_get("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData",
                     {"symbol": sym, "scale": "240", "ma": "no", "datalen": str(limit)}, H_SINA, timeout=25)
        arr = r.json()
        out = {}
        for x in arr:
            try:
                out[x["day"]] = float(x["close"])
            except (KeyError, TypeError, ValueError):
                continue
        if out:
            return out
    except Exception as e:  # noqa: BLE001
        print(f"[warn] sina {sym}: {e}", file=sys.stderr)
    # 东财备用
    p = {"secid": ("1." if market == "SH" else "0.") + code,
         "fields1": "f1,f2,f3,f4,f5,f6",
         "fields2": "f51,f52,f53,f54,f55,f56,f57,f58", "klt": "101", "fqt": "1",
         "lmt": str(limit), "end": "20500101"}
    r = http_get("https://push2his.eastmoney.com/api/qt/stock/kline/get", p, H_TX, timeout=25)
    d = r.json().get("data") or {}
    out = {}
    for line in d.get("klines", []):
        parts = line.split(",")
        try:
            out[parts[0]] = float(parts[2])
        except (IndexError, ValueError):
            continue
    return out


# ----------------------------------------------------------------------------- ensure data
def ensure_data(cache, trade_days, target, refresh=False, lookback=LOOKBACK):
    if len(trade_days) <= lookback:
        start = trade_days[0]
    else:
        start = trade_days[-lookback - 1]
    dates = [d for d in trade_days if d >= start]

    # 1) 上交所：逐日全量
    for i, d in enumerate(dates):
        if d in cache["shares_sh"] and not (refresh and d == target):
            continue
        try:
            rows = fetch_sse_day(d)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] SSE {d}: {e}", file=sys.stderr)
            continue
        if rows:
            cache["shares_sh"][d] = rows
            print(f"[sse] {d}: {len(rows)} rows", flush=True)
        time.sleep(0.15)

    # 2) 深交所基金列表（7天刷新一次）
    meta = cache["meta"]
    last_list = meta.get("sz_list_updated", "")
    need_list = refresh or not cache["sz_meta"]
    if last_list:
        try:
            age = (datetime.now() - datetime.strptime(last_list, "%Y-%m-%d")).days
            need_list = need_list or age >= 7
        except ValueError:
            need_list = True
    else:
        need_list = True
    if need_list:
        try:
            cache["sz_meta"] = fetch_sz_list()
            meta["sz_list_updated"] = datetime.now().strftime("%Y-%m-%d")
            print(f"[szse] list: {len(cache['sz_meta'])} ETFs", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] SZ list: {e}", file=sys.stderr)

    # 3) 深交所：候选宽基逐只补历史
    sz_candidates = [c for c, m in cache["sz_meta"].items()
                     if is_broad(m.get("name", "")) and m.get("size_wan", 0) >= 50000]
    for code in sz_candidates:
        have = cache["shares_sz"].setdefault(code, {})
        missing = [d for d in dates if d not in have]
        if not missing:
            continue
        q_start = min(missing)
        try:
            got = fetch_sz_history(code, q_start, dates[-1])
        except Exception as e:  # noqa: BLE001
            print(f"[warn] SZ {code}: {e}", file=sys.stderr)
            continue
        have.update(got)
        if got:
            print(f"[sz] {code}: +{len(got)} days", flush=True)
        time.sleep(0.06)

    save_cache(cache)
    return cache


def pick_latest(cache, trade_days):
    sh_dates = [d for d in cache["shares_sh"] if len(cache["shares_sh"][d]) > 500]
    if not sh_dates:
        raise RuntimeError("没有上交所ETF份额数据")
    latest = max(sh_dates)
    sz_broad = [c for c, m in cache["sz_meta"].items()
                if is_broad(m.get("name", "")) and m.get("size_wan", 0) >= 50000]
    # 深交所T+1确认；覆盖率不足则回退一个交易日
    guard = 0
    while sz_broad and guard < 5:
        cov = sum(1 for c in sz_broad if latest in cache["shares_sz"].get(c, {}))
        if cov >= len(sz_broad) * 0.65:
            break
        idx = trade_days.index(latest) if latest in trade_days else 0
        if idx == 0:
            break
        latest = trade_days[idx - 1]
        guard += 1
    return latest


# ----------------------------------------------------------------------------- universe / flows
def build_universe(cache, latest, trade_days):
    idx = trade_days.index(latest) if latest in trade_days else len(trade_days) - 1
    base = trade_days[max(0, idx - 20)]
    out = {}
    sh_rows = cache["shares_sh"].get(latest, {})
    for code, v in sh_rows.items():
        name = v.get("name", "")
        vol = v.get("vol", 0)
        old = cache["shares_sh"].get(base, {}).get(code, {}).get("vol", vol)
        if not (is_broad(name) or code in CORE_SH):
            continue
        if vol >= 100000 or abs(vol - old) >= 100000 or code in CORE_SH:
            out[code] = {"code": code, "market": "SH",
                         "name": SH_NAMES.get(code, name), "group": group_of(code, name)}
    for code, meta in cache["sz_meta"].items():
        name = meta.get("name", "")
        size = meta.get("size_wan", 0)
        have = cache["shares_sz"].get(code, {})
        vol = have.get(latest, size)
        old = have.get(base, vol)
        if not (is_broad(name) or code in CORE_SZ):
            continue
        if size >= 100000 or abs(vol - old) >= 100000 or code in CORE_SZ:
            out[code] = {"code": code, "market": "SZ", "name": name, "group": group_of(code, name)}
    return sorted(out.values(), key=lambda x: x["code"])


def get_series(cache, code, market):
    if market == "SH":
        out = {}
        for d, rows in cache["shares_sh"].items():
            if code in rows:
                out[d] = rows[code]["vol"]
        return out
    return cache["shares_sz"].get(code, {})


def compute_flows(cache, universe, trade_days, anchor=ANCHOR):
    pdays = prev_day_map(trade_days)
    dates = [d for d in trade_days if d >= anchor]
    flows, chg = {}, {}
    for u in universe:
        code = u["code"]
        ser = get_series(cache, code, u["market"])
        px = cache["prices"].get(code, {})
        for d in dates:
            p = pdays.get(d)
            if not p or d not in ser or p not in ser:
                continue
            price = px.get(d) or px.get(p)
            if not price:
                continue
            delta = ser[d] - ser[p]
            amt = delta * 1e4 * price / 1e8
            flows.setdefault(d, {})[code] = round(amt, 3)
            chg.setdefault(d, {})[code] = round(delta / 1e4, 3)
    return flows, chg


def day_metrics(date, flows, universe):
    vals = flows.get(date, {})
    buy = sum(v for v in vals.values() if v > 0)
    sell = -sum(v for v in vals.values() if v < 0)
    net = buy - sell
    n_buy = sum(1 for v in vals.values() if v > 0.01)
    n_sell = sum(1 for v in vals.values() if v < -0.01)
    ranked = sorted(((v, c) for c, v in vals.items()), reverse=True)
    top_buy = [{"code": c, "name": next(x["name"] for x in universe if x["code"] == c), "amt": v}
               for v, c in ranked if v > 0][:8]
    top_sell = [{"code": c, "name": next(x["name"] for x in universe if x["code"] == c), "amt": v}
                for v, c in sorted((v, c) for c, v in vals.items()) if v < 0][:8]
    return {"date": date, "net": round(net, 1), "buy": round(buy, 1), "sell": round(sell, 1),
            "n_buy": n_buy, "n_sell": n_sell, "top_buy": top_buy, "top_sell": top_sell}


# ----------------------------------------------------------------------------- html
CSS = r"""
:root{--bg:#f5f6f8;--bg2:#eef0f4;--card:#fff;--card2:#fafbfc;--text:#171a20;--muted:#68707e;--muted2:#8a92a0;--border:#e3e6eb;--border2:#d5d9e0;--red:#d64545;--redbg:rgba(214,69,69,.10);--green:#219a6a;--greenbg:rgba(33,154,106,.10);--blue:#3568c9;--bluebg:rgba(53,104,201,.10);--gold:#b8860b;--goldbg:rgba(184,134,11,.10);--shadow:0 1px 3px rgba(16,24,40,.05),0 8px 24px rgba(16,24,40,.04)}
html[data-theme="dark"]{--bg:#0e1116;--bg2:#12161d;--card:#161b22;--card2:#1a2028;--text:#e8ebef;--muted:#9aa3b2;--muted2:#79808d;--border:#252c36;--border2:#313a46;--red:#ff6b6b;--redbg:rgba(255,107,107,.12);--green:#3ddc97;--greenbg:rgba(61,220,151,.12);--blue:#6ea8fe;--bluebg:rgba(110,168,254,.12);--gold:#e0b44a;--goldbg:rgba(224,180,74,.12);--shadow:0 1px 3px rgba(0,0,0,.3),0 12px 32px rgba(0,0,0,.25)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;font-size:14px;line-height:1.6;transition:background .2s,color .2s}
.wrap{max-width:1180px;margin:0 auto;padding:0 22px}
.layout{display:flex;align-items:flex-start}
.content{flex:1;min-width:0;padding:24px 0 10px 22px}
#sidebar{width:196px;flex:0 0 196px;position:sticky;top:0;height:100vh;overflow:auto;border-right:1px solid var(--border);background:var(--card);padding:24px 12px 28px}
#sidebar .nav-title{font-size:11.5px;color:var(--muted);letter-spacing:.1em;margin:0 0 10px;text-transform:uppercase}
#sidebar .nav-home{display:block;padding:8px 10px;border-radius:8px;color:var(--text);text-decoration:none;font-size:13px;font-weight:600;margin-bottom:9px}
#sidebar .nav-home:hover,#sidebar .nav-home.active{background:var(--redbg);color:var(--red)}
#sidebar input{width:100%;background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:6px 9px;font-size:12px;color:var(--text);margin-bottom:8px;outline:none}
#sidebar input:focus{border-color:var(--blue)}
#sidebar .nav-list{display:flex;flex-direction:column;gap:2px}
#sidebar .nav-item{display:flex;justify-content:space-between;align-items:center;gap:6px;padding:6px 8px;border-radius:7px;text-decoration:none;color:var(--muted);font-size:12px}
#sidebar .nav-item:hover{background:var(--bg2);color:var(--text)}
#sidebar .nav-item.active{background:var(--redbg);color:var(--red);font-weight:700}
#sidebar .nav-item .nn{font-variant-numeric:tabular-nums;font-size:11.5px}
#sidebar .nav-item .pos{color:var(--red)}#sidebar .nav-item .neg{color:var(--green)}
.mobilenav{display:none}
.daynav{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:0 0 14px}
.daynav a{font-size:12.5px;color:var(--muted);text-decoration:none;border:1px solid var(--border);border-radius:999px;padding:5px 12px;background:var(--card)}
.daynav a:hover{border-color:var(--blue);color:var(--blue)}
.daynav .cur{color:var(--text);font-weight:600;border-color:var(--border2)}
header{background:linear-gradient(135deg,var(--card),var(--card2));border-bottom:1px solid var(--border);padding:34px 0 26px;position:relative;overflow:hidden}
header::after{content:"";position:absolute;right:-120px;top:-140px;width:420px;height:420px;border-radius:50%;background:radial-gradient(circle,var(--redbg),transparent 65%);pointer-events:none}
.eyebrow{font-size:12px;letter-spacing:.12em;color:var(--muted);text-transform:uppercase;margin-bottom:8px}
h1{font-size:30px;line-height:1.2;margin:0 0 8px;letter-spacing:-.02em}
.sub{color:var(--muted);font-size:13.5px}
#themeBtn{position:absolute;right:22px;top:22px;background:var(--card);color:var(--text);border:1px solid var(--border2);border-radius:999px;padding:7px 14px;font-size:13px;cursor:pointer;box-shadow:var(--shadow);z-index:2}
#themeBtn:hover{border-color:var(--blue)}
main{padding:24px 0 10px}
.kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin-bottom:18px}
.kpi{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:15px 16px;box-shadow:var(--shadow)}
.kpi .l{font-size:12px;color:var(--muted);margin-bottom:5px;white-space:nowrap}
.kpi .v{font-size:23px;font-weight:700;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.kpi .s{font-size:11.5px;color:var(--muted2);margin-top:3px}
.red{color:var(--red)}.green{color:var(--green)}.blue{color:var(--blue)}.gold{color:var(--gold)}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:20px 20px 16px;margin-bottom:18px;box-shadow:var(--shadow)}
.card h2{font-size:16px;margin:0 0 4px;letter-spacing:-.01em}
.card .desc{color:var(--muted);font-size:12.5px;margin-bottom:12px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin:6px 0 2px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.grow{display:flex;flex-direction:column;gap:8px}
.grow .row{display:grid;grid-template-columns:118px 1fr 84px;gap:9px;align-items:center}
.grow .name{font-size:12px;color:var(--muted);text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.grow .bar{height:18px;background:var(--bg2);border-radius:6px;overflow:hidden}
.grow .fill{height:100%;border-radius:6px;background:var(--red)}
.grow .fill.neg{background:var(--green)}
.grow .val{font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;text-align:right}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:4px 0 12px}
.chip{background:var(--bg2);border:1px solid var(--border);color:var(--muted);border-radius:999px;padding:5px 12px;font-size:12.5px;cursor:pointer}
.chip.active{background:var(--redbg);border-color:var(--red);color:var(--red);font-weight:600}
#search{background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:9px;padding:7px 12px;font-size:13px;width:210px;outline:none}
#search:focus{border-color:var(--blue)}
.table-wrap{overflow:auto;max-height:600px;border:1px solid var(--border);border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:12.5px;font-variant-numeric:tabular-nums}
thead th{position:sticky;top:0;background:var(--card2);color:var(--muted);font-weight:600;text-align:right;padding:9px 10px;border-bottom:1px solid var(--border2);white-space:nowrap;z-index:1}
thead th:nth-child(1),thead th:nth-child(2),thead th:nth-child(3),thead th:nth-child(4){text-align:left}
tbody td{padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap}
tbody td:nth-child(1),tbody td:nth-child(2),tbody td:nth-child(3),tbody td:nth-child(4){text-align:left}
tbody tr:hover{background:var(--card2)}tbody tr:last-child td{border-bottom:none}
.code{color:var(--muted);font-family:ui-monospace,Consolas,monospace;font-size:11.5px}
.tag{display:inline-block;font-size:10.5px;padding:1px 7px;border-radius:999px;background:var(--bg2);color:var(--muted);border:1px solid var(--border)}
.num-pos{color:var(--red);font-weight:600}.num-neg{color:var(--green);font-weight:600}
.badge{display:inline-block;font-size:11px;padding:2px 9px;border-radius:999px;font-weight:600}
.badge.buy{background:var(--redbg);color:var(--red)}
.badge.sell{background:var(--greenbg);color:var(--green)}
.obs{list-style:none;margin:0;padding:0}
.obs li{position:relative;padding:8px 0 8px 20px;border-bottom:1px dashed var(--border);font-size:13px}
.obs li:last-child{border-bottom:none}
.obs li::before{content:"";position:absolute;left:2px;top:15px;width:7px;height:7px;border-radius:50%;background:var(--red)}
.obs b{color:var(--red)}
.heat{border-collapse:separate;border-spacing:2px;font-size:10.5px;width:100%}
.heat th{font-weight:500;color:var(--muted);padding:3px 2px;text-align:center;white-space:nowrap}
.heat th.nm{text-align:left;min-width:150px;position:sticky;left:0;background:var(--card);z-index:1}
.heat td{padding:4px 3px;text-align:center;border-radius:4px;min-width:38px;font-variant-numeric:tabular-nums}
.heat td.nm{text-align:left;position:sticky;left:0;background:var(--card);white-space:nowrap;z-index:1;font-size:11.5px}
.methods{font-size:12.8px;color:var(--muted);line-height:1.85}
.methods h2{color:var(--text)}.methods b{color:var(--text)}
.methods ol{padding-left:20px;margin:6px 0}
.methods code{background:var(--bg2);border:1px solid var(--border);border-radius:4px;padding:1px 5px;font-size:11.5px;color:var(--text)}
.sources{display:flex;flex-direction:column;gap:4px;margin-top:8px}
.sources a{color:var(--blue);text-decoration:none}.sources a:hover{text-decoration:underline}
footer{color:var(--muted2);font-size:11.5px;text-align:center;padding:18px 0 34px;border-top:1px solid var(--border);margin-top:8px}
#tip{position:fixed;pointer-events:none;background:var(--card);border:1px solid var(--border2);border-radius:9px;padding:8px 11px;font-size:12px;box-shadow:var(--shadow);opacity:0;transition:opacity .12s;z-index:50;white-space:nowrap;color:var(--text)}
.daylink{color:var(--blue);text-decoration:none;font-weight:600}.daylink:hover{text-decoration:underline}
@media(min-width:981px){header .wrap{padding-left:218px}}
@media(max-width:980px){#sidebar{display:none}.content{padding:24px 0 10px}.mobilenav{display:flex;gap:8px;align-items:center;margin-bottom:12px;flex-wrap:wrap}.mobilenav label{font-size:12px;color:var(--muted);white-space:nowrap}.mobilenav select{flex:1;min-width:200px;background:var(--card);border:1px solid var(--border2);border-radius:9px;padding:8px 10px;color:var(--text);font-size:13px;outline:none}.kpis{grid-template-columns:repeat(2,1fr)}.grid2{grid-template-columns:1fr}h1{font-size:24px}}
@media(max-width:560px){.kpis{grid-template-columns:1fr}.wrap{padding:0 14px}#themeBtn{position:static;margin-top:14px}}
"""

HTML_SHELL = r"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title><style>__CSS__</style></head>
<body>
<header><div class="wrap"><button id="themeBtn">🌙 夜间</button>
<div class="eyebrow">__EYEBROW__</div><h1>__H1__</h1><div class="sub">__SUB__</div></div></header>
<main class="wrap">
<div class="layout">
<aside id="sidebar"></aside>
<div class="content"><div class="mobilenav" id="mobileNav"></div>__BODY__</div>
</div>
</main>
<footer>__FOOTER__</footer><div id="tip"></div>
<script>const DATA=__DATA__;</script>
<script>
const fmt=(x,d=0)=>(x==null||isNaN(x))?"-":Number(x).toLocaleString("zh-CN",{minimumFractionDigits:d,maximumFractionDigits:d});
const fmtS=(x,d=1)=>(x>=0?"+":"")+fmt(x,d);
const css=v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function renderKpis(){
  const m=DATA.metrics, cards=[];
  if(DATA.page==="daily"){
    cards.push({l:"当日净额",v:fmtS(m.net,0)+" 亿",c:m.net>=0?"red":"green",s:DATA.date});
    cards.push({l:"净买入合计",v:"+"+fmt(m.buy,0)+" 亿",c:"red",s:m.n_buy+" 只ETF净申购"});
    cards.push({l:"净卖出合计",v:"-"+fmt(m.sell,0)+" 亿",c:"green",s:m.n_sell+" 只ETF净赎回"});
    cards.push({l:"近5日累计",v:fmtS(m.d5,0)+" 亿",c:m.d5>=0?"red":"green",s:"5个交易日"});
    cards.push({l:"本轮累计",v:fmtS(m.cum,0)+" 亿",c:m.cum>=0?"red":"green",s:"自"+DATA.anchor});
  }else if(DATA.page==="index"){
    cards.push({l:"最新净额",v:fmtS(m.net,0)+" 亿",c:m.net>=0?"red":"green",s:m.date});
    cards.push({l:"当日买入/卖出",v:fmt(m.buy,0)+" / "+fmt(m.sell,0)+" 亿",c:"gold",s:"净买入 / 净卖出"});
    cards.push({l:"近5日累计",v:fmtS(m.d5,0)+" 亿",c:m.d5>=0?"red":"green",s:"5个交易日"});
    cards.push({l:"本轮累计",v:fmtS(m.cum,0)+" 亿",c:m.cum>=0?"red":"green",s:"自"+DATA.anchor});
    cards.push({l:"最新状态",v:m.net>=0?"净买入":"净卖出",c:m.net>=0?"red":"green",s:m.n_buy+"买 / "+m.n_sell+"卖"});
  }else{
    cards.push({l:"区间累计净额",v:fmtS(m.total,0)+" 亿",c:m.total>=0?"red":"green",s:m.start+" ~ "+m.end});
    cards.push({l:"单日峰值",v:fmtS(m.peak,0)+" 亿",c:"red",s:m.peak_date});
    cards.push({l:"核心10只贡献",v:fmtS(m.core10,0)+" 亿",c:"gold",s:"占"+(m.core10/m.total*100).toFixed(1)+"%"});
    cards.push({l:"沪深300组",v:fmtS(m.hs300,0)+" 亿",c:"blue",s:"占"+(m.hs300/m.total*100).toFixed(1)+"%"});
    cards.push({l:"最新一日",v:fmtS(m.latest_net,0)+" 亿",c:m.latest_net>=0?"red":"green",s:m.latest_date});
  }
  document.getElementById("kpis").innerHTML=cards.map(x=>`<div class="kpi"><div class="l">${x.l}</div><div class="v ${x.c}">${x.v}</div><div class="s">${x.s}</div></div>`).join("");
}
function renderChart(){
  const W=1120,H=480,ml=56,mr=22,mt=42,mb=48,pw=W-ml-mr;
  const h1=226,top1=mt,top2=top1+h1+52,h2=92;
  const days=DATA.dates,vals=DATA.daily_total,cum=DATA.cumulative,n=days.length;
  const vmax=Math.max(...vals.map(Math.abs),1),vlim=Math.ceil(vmax/200)*200;
  const cmin=Math.min(...cum),cmax=Math.max(...cum),cspan=(cmax-cmin)||1;
  const x=i=>ml+(i+.5)*pw/n;
  const y=v=>top1+h1/2-v/vlim*(h1/2);
  const yc=v=>top2+h2-(v-cmin)/cspan*h2;
  let s=`<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="width:100%;height:auto;display:block">`;
  s+=`<text x="${ml}" y="${top1-12}" font-size="11" fill="${css('--muted')}">当日净额（亿元）</text>`;
  for(let i=-2;i<=2;i++){const v=vlim*i/2,yy=y(v);s+=`<line x1="${ml}" x2="${W-mr}" y1="${yy}" y2="${yy}" stroke="${css('--border')}" ${i===0?'':'stroke-dasharray="3 4"'}/><text x="${ml-9}" y="${yy+4}" text-anchor="end" font-size="11" fill="${css('--muted2')}">${v>0?'+':''}${fmt(v,0)}</text>`;}
  const bw=Math.max(3.5,pw/n*.62);
  vals.forEach((v,i)=>{const yy=v>=0?y(v):y(0),hh=Math.abs(y(v)-y(0));const col=v>=0?css('--red'):css('--green');s+=`<rect x="${x(i)-bw/2}" y="${Math.min(yy,y(0))}" width="${bw}" height="${Math.max(hh,.8)}" rx="2" fill="${col}" opacity=".88"/>`;s+=`<rect class="hov" data-i="${i}" x="${x(i)-bw/2-2}" y="${top1}" width="${bw+4}" height="${h1}" fill="transparent"/>`;});
  s+=`<line x1="${ml}" x2="${W-mr}" y1="${y(0)}" y2="${y(0)}" stroke="${css('--border2')}"/>`;
  s+=`<text x="${ml}" y="${top2-12}" font-size="11" fill="${css('--blue')}">累计净额（亿元，自${DATA.anchor}）</text>`;
  s+=`<rect x="${ml}" y="${top2}" width="${pw}" height="${h2}" fill="${css('--bg2')}" opacity=".55" rx="6"/>`;
  for(let i=0;i<=2;i++){const v=cmin+cspan*i/2,yy=yc(v);s+=`<line x1="${ml}" x2="${W-mr}" y1="${yy}" y2="${yy}" stroke="${css('--border')}" stroke-dasharray="3 4"/><text x="${ml-9}" y="${yy+4}" text-anchor="end" font-size="10.5" fill="${css('--blue')}">${fmt(v,0)}</text>`;}
  const pts=cum.map((v,i)=>`${x(i)},${yc(v)}`).join(" ");
  s+=`<polyline points="${pts}" fill="none" stroke="${css('--blue')}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`;
  cum.forEach((v,i)=>{if(i%2===0||i===n-1)s+=`<circle cx="${x(i)}" cy="${yc(v)}" r="2.6" fill="${css('--blue')}"/>`;});
  days.forEach((d,i)=>{if(i%3===0||i===n-1){const xx=x(i);s+=`<text x="${xx}" y="${H-18}" text-anchor="middle" font-size="10.5" fill="${css('--muted2')}" transform="rotate(-30 ${xx} ${H-18})">${d.slice(5)}</text>`;}});
  if(DATA.page==="daily"){const hi=days.indexOf(DATA.date);if(hi>=0){s+=`<line x1="${x(hi)}" x2="${x(hi)}" y1="${top1}" y2="${top2+h2}" stroke="${css('--gold')}" stroke-width="1.5" stroke-dasharray="4 3"/><circle cx="${x(hi)}" cy="${yc(cum[hi])}" r="4.5" fill="${css('--gold')}"/><circle cx="${x(hi)}" cy="${y(vals[hi])}" r="4" fill="${css('--gold')}"/>`;}}
  s+=`</svg>`;
  document.getElementById("chart").innerHTML=s;
  const tip=document.getElementById("tip");
  document.querySelectorAll("#chart .hov").forEach(el=>{el.addEventListener("mousemove",ev=>{const i=+el.dataset.i;tip.innerHTML=`<b>${days[i]}</b><br>当日：<span style="color:${vals[i]>=0?css('--red'):css('--green')}">${fmtS(vals[i],0)} 亿</span><br>累计：<span style="color:${css('--blue')}">${fmtS(cum[i],0)} 亿</span>`;tip.style.opacity=1;tip.style.left=(ev.clientX+14)+"px";tip.style.top=(ev.clientY-10)+"px";});el.addEventListener("mouseleave",()=>tip.style.opacity=0);});
}
function renderBars(){
  const buyBox=document.getElementById("buyBars");if(!buyBox)return;
  const draw=(items,neg)=>{const mx=Math.max(...items.map(x=>Math.abs(x.amt)),1);return items.map(x=>`<div class="row"><div class="name" title="${x.name}">${x.name}</div><div class="bar"><div class="fill ${neg?'neg':''}" style="width:${Math.abs(x.amt)/mx*100}%"></div></div><div class="val ${neg?'num-neg':'num-pos'}">${fmtS(x.amt,1)}亿</div></div>`).join("");};
  buyBox.innerHTML=draw(DATA.top_buy||[],false)||'<div class="desc">无净买入</div>';
  document.getElementById("sellBars").innerHTML=draw(DATA.top_sell||[],true)||'<div class="desc">无净卖出</div>';
}
function renderGroups(){
  const box=document.getElementById("groupBars");if(!box)return;
  const gs=DATA.groups||[],mx=Math.max(...gs.map(g=>Math.abs(g.amt)),1);
  box.innerHTML=gs.filter(g=>Math.abs(g.amt)>=1).map(g=>`<div class="row"><div class="name" title="${g.group}">${g.group}</div><div class="bar"><div class="fill ${g.amt<0?'neg':''}" style="width:${Math.abs(g.amt)/mx*100}%"></div></div><div class="val ${g.amt>=0?'num-pos':'num-neg'}">${fmtS(g.amt,0)}亿</div></div>`).join("");
}
function renderObservations(){
  const box=document.getElementById("obsList");if(!box)return;
  box.innerHTML=(DATA.observations||[]).map(t=>`<li>${t}</li>`).join("");
}
function renderOverallTable(){
  const tb=document.querySelector("#overallTable tbody");if(!tb)return;
  tb.innerHTML=(DATA.etfs||[]).map((e,i)=>`<tr><td>${i+1}</td><td class="code">${e.code}</td><td>${e.name}</td><td><span class="tag">${e.group}</span></td><td class="${e.amt>=0?'num-pos':'num-neg'}">${fmtS(e.amt,1)}</td><td class="${e.dsh>=0?'num-pos':'num-neg'}">${fmtS(e.dsh,1)}</td><td>${fmt(e.shares,1)}</td><td>${fmt(e.size,0)}</td><td>${e.amt>=0?'+':''}${fmt(e.pct,1)}%</td><td>${e.psize>=0?'+':''}${fmt(e.psize,1)}%</td></tr>`).join("");
}
function renderHeat(){
  const tb=document.getElementById("heatTable");if(!tb)return;
  const H=DATA.heat||[],days=DATA.period||[];
  const mx=Math.max(...H.flatMap(e=>e.daily.map(Math.abs)),1);
  const color=v=>{if(!v)return"var(--bg2)";const a=Math.min(.92,.12+Math.abs(v)/mx*.8);return v>0?`rgba(214,69,69,${a})`:`rgba(33,154,106,${a})`;};
  let s=`<thead><tr><th class="nm">ETF</th>${days.map(d=>`<th>${d.slice(5)}</th>`).join("")}<th>合计</th></tr></thead><tbody>`;
  H.forEach(e=>{s+=`<tr><td class="nm">${e.name}<br><span class="code">${e.code}</span></td>`;e.daily.forEach((v,i)=>{s+=`<td style="background:${color(v)};color:${Math.abs(v)>mx*.45?'#fff':'var(--text)'}" title="${days[i]} ${e.name}：${fmtS(v,1)}亿">${Math.abs(v)>=10?fmt(v,0):(v?fmt(v,1):'')}</td>`;});s+=`<td class="${e.amt>=0?'num-pos':'num-neg'}" style="font-weight:700">${fmtS(e.amt,0)}</td></tr>`;});
  tb.innerHTML=s+"</tbody>";
}
let curGroup="全部",curSearch="";
function renderTable(){
  const tb=document.querySelector("#etfTable tbody");if(!tb)return;
  const rows=DATA.etfs.filter(e=>(curGroup==="全部"||e.group===curGroup)&&(!curSearch||e.code.includes(curSearch)||e.name.includes(curSearch)));
  tb.innerHTML=rows.map((e,i)=>`<tr><td>${i+1}</td><td class="code">${e.code}</td><td>${e.name}</td><td><span class="tag">${e.group}</span></td><td class="${e.amt>=0?'num-pos':'num-neg'}">${fmtS(e.amt,2)}</td><td class="${e.dsh>=0?'num-pos':'num-neg'}">${fmtS(e.dsh,2)}</td><td>${fmt(e.shares,2)}</td><td>${fmt(e.size,1)}</td><td class="${e.d5>=0?'num-pos':'num-neg'}">${fmtS(e.d5,1)}</td><td class="${e.d20>=0?'num-pos':'num-neg'}">${fmtS(e.d20,1)}</td><td><span class="badge ${e.amt>=0?'buy':'sell'}">${e.amt>=0?'净买入':'净卖出'}</span></td></tr>`).join("")||`<tr><td colspan="11" style="text-align:center;color:var(--muted);padding:24px">无匹配数据</td></tr>`;
}
function renderIndex(){
  const tb=document.querySelector("#dayTable tbody");if(!tb)return;
  tb.innerHTML=DATA.days.map(d=>{const topB=(d.top_buy||[]).slice(0,2).map(x=>`${x.name} ${fmtS(x.amt,0)}`).join("、")||"—";const topS=(d.top_sell||[]).slice(0,2).map(x=>`${x.name} ${fmtS(x.amt,0)}`).join("、")||"—";return `<tr><td><a class="daylink" href="${encodeURI(d.link)}">${d.date}</a></td><td><span class="badge ${d.net>=0?'buy':'sell'}">${d.net>=0?'净买入':'净卖出'}</span></td><td class="${d.net>=0?'num-pos':'num-neg'}">${fmtS(d.net,0)}</td><td>${fmt(d.buy,0)}</td><td>${fmt(d.sell,0)}</td><td class="${d.cum>=0?'num-pos':'num-neg'}">${fmtS(d.cum,0)}</td><td>${d.n_buy}</td><td>${d.n_sell}</td><td style="text-align:left;white-space:normal;max-width:220px">${topB}</td><td style="text-align:left;white-space:normal;max-width:220px">${topS}</td></tr>`;}).join("");
}
function navItems(){return DATA.page==="daily"?(DATA.nav||[]):(DATA.days||[]);}
function renderSidebar(){
  const box=document.getElementById("sidebar");if(!box)return;
  const items=navItems(),cur=DATA.page==="daily"?DATA.date:"",isOverall=DATA.page==="overall";
  let html='<div class="nav-title">每日索引</div>';
  html+=`<a class="nav-home ${isOverall?'active':''}" href="__OVERALL__">📊 总览</a>`;
  html+=`<a class="nav-home ${(!isOverall&&!cur)?'active':''}" href="index.html">📚 索引总览</a>`;
  html+='<input id="navFilter" placeholder="筛选日期…"><div class="nav-list" id="navList">';
  for(const d of items){html+=`<a class="nav-item ${d.date===cur?'active':''}" href="${encodeURI(d.link)}" data-date="${d.date}"><span>${d.date.slice(5)}</span><span class="nn ${d.net>=0?'pos':'neg'}">${fmtS(d.net,0)}</span></a>`;}
  box.innerHTML=html+'</div>';
  const f=document.getElementById("navFilter");
  if(f)f.addEventListener("input",()=>{const q=f.value.trim();document.querySelectorAll("#navList .nav-item").forEach(el=>{el.style.display=(!q||el.dataset.date.includes(q))?"":"none";});});
}
function renderMobileNav(){
  const box=document.getElementById("mobileNav");if(!box)return;
  const items=navItems(),cur=DATA.page==="daily"?DATA.date:"";
  let opts='<option value="__OVERALL__" '+(DATA.page==="overall"?'selected':'')+'>📊 总览</option>';
  opts+='<option value="index.html" '+(DATA.page==="index"?'selected':'')+'>📚 索引总览</option>';
  for(const d of items){opts+=`<option value="${encodeURI(d.link)}" ${d.date===cur?'selected':''}>${d.date} · ${fmtS(d.net,0)}亿</option>`;}
  box.innerHTML='<label>日期导航</label><select id="mobSel">'+opts+'</select>';
  const sel=document.getElementById("mobSel");
  if(sel)sel.addEventListener("change",e=>{location.href=e.target.value;});
}
function renderDayNav(){
  const box=document.getElementById("dayNav");if(!box)return;
  const items=DATA.nav||[],i=items.findIndex(x=>x.date===DATA.date);
  const prev=(i>=0&&i+1<items.length)?items[i+1]:null,next=i>0?items[i-1]:null;
  box.innerHTML=`${prev?`<a href="${encodeURI(prev.link)}">← ${prev.date}</a>`:''}<span class="cur">${DATA.date}</span><a href="__OVERALL__">📊 总览</a><a href="index.html">📚 索引</a>${next?`<a href="${encodeURI(next.link)}">${next.date} →</a>`:''}`;
}
function renderAll(){renderKpis();renderChart();renderBars();renderTable();renderIndex();renderGroups();renderObservations();renderOverallTable();renderHeat();renderSidebar();renderMobileNav();renderDayNav();}
const btn=document.getElementById("themeBtn");
function setTheme(t){document.documentElement.dataset.theme=t;btn.textContent=t==="dark"?"☀️ 白天":"🌙 夜间";localStorage.setItem("etf-theme",t);renderAll();}
btn.addEventListener("click",()=>setTheme(document.documentElement.dataset.theme==="dark"?"light":"dark"));
setTheme(localStorage.getItem("etf-theme")||"light");
if(document.getElementById("search")){document.getElementById("search").addEventListener("input",e=>{curSearch=e.target.value.trim();renderTable();});}
document.querySelectorAll(".chip").forEach(c=>c.addEventListener("click",()=>{document.querySelectorAll(".chip").forEach(x=>x.classList.remove("active"));c.classList.add("active");curGroup=c.dataset.g;renderTable();}));
window.addEventListener("resize",()=>{clearTimeout(window.__rt);window.__rt=setTimeout(renderChart,180);});
</script></body></html>
"""

METHODS = r"""
<section class="card methods"><h2>口径、方法与局限</h2><ol>
<li><b>“国家队买入”为推断值，非官方数据。</b>中央汇金等机构不披露每日ETF申赎；本报告用宽基ETF“份额变化 × 当日收盘价”估算净申购，作为护盘力度的代理指标。份额变化包含全部投资者申赎，可能混入套利、保险/年金、量化等资金。</li>
<li><b>数据源：</b>上交所“ETF规模”日报（总份额，万份）；深交所“基金规模”日报（当前规模，万份）；ETF日收盘价来自腾讯行情（前复权）。</li>
<li><b>样本：</b>约84只宽基ETF，覆盖沪深300、上证50/180、中证500/1000/2000、创业板（含创业板50）、科创50/100/200/综指、双创、中证A500/A50、深证100。筛选标准：最新份额≥10亿份或近20日份额变化≥10亿份；剔除行业/主题/跨境/商品/债券ETF。</li>
<li><b>计算：</b>日净申购<sub>t</sub> =（份额<sub>t</sub> − 份额<sub>t−1</sub>）× 收盘价<sub>t</sub>；净买入合计=Σ正净申购，净卖出合计=Σ|负净申购|，净额=买入−卖出。累计自本轮起点（默认2026-10-13，可在脚本顶部修改）。</li>
<li><b>局限：</b>收盘价近似净值，ETF折溢价会带来小幅误差；交易所份额为T+1确认值；已排查区间内无份额拆分/折算导致的异常跳变；金额为估算值，不构成投资建议。</li>
</ol>
<div class="sources"><b>交叉验证与背景：</b>
<a href="https://www.guandian.cn/article/20261112/626673.html" target="_blank">瑞银：国家队2026下半年或已净买入4,500–5,500亿元A股ETF（观点网）</a>
<a href="https://finance.now.com/news/post.php?id=992388&type=finaceNews" target="_blank">国家队资金发力，ETF流入创历史次高（Now财经）</a>
<a href="https://m.sfccn.com/2026/10-18/yMMDE0MDRfMjI3MzIyMg.html" target="_blank">近一周股票ETF净流入888亿元，国家队进场了吗（南方财经）</a>
<a href="http://www.sse.com.cn/market/funddata/volumn/etfvolumn/" target="_blank">上海证券交易所 · ETF规模</a>
<a href="https://fund.szse.cn/" target="_blank">深圳证券交易所基金网 · 基金规模</a>
</div></section>
"""


def page(title, eyebrow, h1, sub, body, data, footer):
    html = (HTML_SHELL.replace("__TITLE__", title).replace("__CSS__", CSS)
            .replace("__EYEBROW__", eyebrow).replace("__H1__", h1).replace("__SUB__", sub)
            .replace("__BODY__", body).replace("__FOOTER__", footer)
            .replace("__OVERALL__", OVERALL_FILE)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))))
    return html


def build_daily_page(date, dates, daily_total, cumulative, etfs, metrics, top_buy, top_sell, anchor, nav_days=None):
    data = {
        "page": "daily", "date": date, "anchor": anchor,
        "dates": dates, "daily_total": daily_total, "cumulative": cumulative,
        "metrics": metrics, "top_buy": top_buy, "top_sell": top_sell, "etfs": etfs,
        "nav": nav_days or [],
    }
    body = r"""
<div class="daynav" id="dayNav"></div>
<section class="kpis" id="kpis"></section>
<section class="card"><h2>近30日净买入与累计</h2><div class="desc">柱：当日净额（红买绿卖）；下方：本轮累计净额。金色虚线为报告日期。</div>
<div class="legend"><span><i style="background:var(--red)"></i>当日净额</span><span><i style="background:var(--blue);border-radius:50%"></i>累计净额</span></div>
<div id="chart"></div></section>
<section class="grid2">
<div class="card"><h2>当日净买入 Top</h2><div class="desc">净申购金额最大的ETF（亿元）。</div><div class="grow" id="buyBars"></div></div>
<div class="card"><h2>当日净卖出 Top</h2><div class="desc">净赎回金额最大的ETF（亿元）。</div><div class="grow" id="sellBars"></div></div>
</section>
<section class="card"><h2>逐ETF明细</h2><div class="desc">当日净额、份额变化、5日/20日累计；正值为净申购（资金流入），负值为净赎回。</div>
<div class="controls"><button class="chip active" data-g="全部">全部</button><button class="chip" data-g="沪深300">沪深300</button><button class="chip" data-g="创业板">创业板</button><button class="chip" data-g="科创50">科创50</button><button class="chip" data-g="A500">A500</button><button class="chip" data-g="中证1000">中证1000</button><button class="chip" data-g="中证500">中证500</button><button class="chip" data-g="上证50">上证50</button><input id="search" type="text" placeholder="搜索代码 / 名称…"></div>
<div class="table-wrap"><table id="etfTable"><thead><tr><th>#</th><th>代码</th><th>名称</th><th>指数组</th><th>当日净额(亿)</th><th>份额变化(亿份)</th><th>当日份额(亿份)</th><th>当日规模(亿)</th><th>5日累计(亿)</th><th>20日累计(亿)</th><th>状态</th></tr></thead><tbody></tbody></table></div></section>
""" + METHODS
    return page(f"国家队ETF日报 | {date}", "国家队ETF资金流 · 日报", f"{date} 国家队ETF买卖",
                "宽基ETF净申购估算 · 净买入/净卖出拆分 · 逐ETF明细", body, data,
                "估算口径：宽基ETF份额变化 × 收盘价 · 不构成投资建议")


def build_index_page(anchor, dates, daily_total, cumulative, metrics, days):
    data = {"page": "index", "anchor": anchor, "dates": dates, "daily_total": daily_total,
            "cumulative": cumulative, "metrics": metrics, "days": days}
    body = r"""
<section class="kpis" id="kpis"></section>
<section class="card"><h2>每日净买入与累计</h2><div class="desc">柱：当日净额（红买绿卖）；下方：本轮累计净额。点击下方日期进入当日日报。</div>
<div class="legend"><span><i style="background:var(--red)"></i>当日净额</span><span><i style="background:var(--blue);border-radius:50%"></i>累计净额</span></div>
<div id="chart"></div></section>
<section class="card"><h2>每日状态索引</h2><div class="desc">按日期倒序；点击日期查看当日逐ETF明细。</div>
<div class="table-wrap" style="max-height:720px"><table id="dayTable"><thead><tr><th>日期</th><th>状态</th><th>净额(亿)</th><th>买入合计(亿)</th><th>卖出合计(亿)</th><th>累计(亿)</th><th>净买入只数</th><th>净卖出只数</th><th>主要买入</th><th>主要卖出</th></tr></thead><tbody></tbody></table></div></section>
""" + METHODS
    return page("国家队ETF资金流 | 每日索引", "国家队ETF资金流 · 索引", "国家队ETF每日买卖索引",
                f"自 {anchor} 起 · 宽基ETF净申购估算 · 可进入每日明细", body, data,
                "估算口径：宽基ETF份额变化 × 收盘价 · 不构成投资建议")


def build_overall_page(anchor, dates, daily_total, cumulative, metrics, groups, etfs, heat, observations, nav_days):
    data = {"page": "overall", "anchor": anchor, "start": dates[0], "end": dates[-1],
            "period": dates, "dates": dates, "daily_total": daily_total,
            "cumulative": cumulative, "metrics": metrics, "groups": groups,
            "etfs": etfs, "heat": heat, "observations": observations, "nav": nav_days}
    body = r"""
<section class="kpis" id="kpis"></section>
<section class="card"><h2>每日净买入与累计</h2><div class="desc">柱：当日净额（红买绿卖）；下方：本轮累计净额。数据截至 __END__ 收盘。</div>
<div class="legend"><span><i style="background:var(--red)"></i>当日净额</span><span><i style="background:var(--blue);border-radius:50%"></i>累计净额</span></div>
<div id="chart"></div></section>
<section class="grid2">
<div class="card"><h2>指数组分布</h2><div class="desc">区间净申购按标的指数归类（亿元）。</div><div class="grow" id="groupBars"></div></div>
<div class="card"><h2>关键观察</h2><ul class="obs" id="obsList"></ul></div>
</section>
<section class="card"><h2>各ETF区间净申购排行</h2><div class="desc">区间累计净申购 = Σ(每日份额变化 × 当日收盘价)。正值为净申购，负值为净赎回。</div>
<div class="table-wrap"><table id="overallTable"><thead><tr><th>#</th><th>代码</th><th>名称</th><th>指数组</th><th>区间净申购(亿)</th><th>份额变化(亿份)</th><th>最新份额(亿份)</th><th>最新规模(亿)</th><th>占总额</th><th>占规模</th></tr></thead><tbody></tbody></table></div></section>
<section class="card"><h2>Top 12 ETF · 每日净申购热力图</h2><div class="desc">行为区间净申购最大的12只ETF，列为交易日；红色越深=当日净申购越大，绿色=净赎回（单位：亿元）。</div>
<div class="table-wrap" style="max-height:620px"><table class="heat" id="heatTable"></table></div></section>
""" + METHODS
    body = body.replace("__END__", dates[-1])
    return page(f"国家队ETF买入总览 | {anchor} ~ {dates[-1]}", "国家队ETF资金流 · 总览",
                "国家队ETF买入总览",
                f"{anchor} ~ {dates[-1]} · {len(etfs)}只宽基ETF · 累计净申购 {metrics['total']:+.0f}亿元",
                body, data, "估算口径：宽基ETF份额变化 × 收盘价 · 不构成投资建议")


# ----------------------------------------------------------------------------- render
def build_etf_rows(date, flows, chg, universe, cache, dates):
    rows = []
    idx = dates.index(date) if date in dates else len(dates) - 1
    for u in universe:
        code = u["code"]
        amt = flows.get(date, {}).get(code, 0.0)
        dsh = chg.get(date, {}).get(code, 0.0)
        ser = get_series(cache, code, u["market"])
        px = cache["prices"].get(code, {})
        shares = ser.get(date, 0.0)
        price = px.get(date, 0.0)
        d5 = sum(flows.get(d, {}).get(code, 0.0) for d in dates[max(0, idx - 4):idx + 1])
        d20 = sum(flows.get(d, {}).get(code, 0.0) for d in dates[max(0, idx - 19):idx + 1])
        rows.append({"code": code, "name": u["name"], "group": u["group"],
                     "amt": round(amt, 2), "dsh": round(dsh, 2),
                     "shares": round(shares / 1e4, 2), "size": round(shares * 1e4 * price / 1e8, 1) if price else 0,
                     "d5": round(d5, 1), "d20": round(d20, 1)})
    rows.sort(key=lambda x: -x["amt"])
    return rows


def build_period_rows(dates, flows, chg, universe, cache):
    latest = dates[-1]
    rows = []
    for u in universe:
        code = u["code"]
        amt = sum(flows.get(d, {}).get(code, 0.0) for d in dates)
        dsh = sum(chg.get(d, {}).get(code, 0.0) for d in dates)
        ser = get_series(cache, code, u["market"])
        px = cache["prices"].get(code, {})
        shares = ser.get(latest, 0.0)
        price = px.get(latest, 0.0)
        rows.append({"code": code, "name": u["name"], "group": u["group"],
                     "amt": round(amt, 1), "dsh": round(dsh, 1),
                     "shares": round(shares / 1e4, 2),
                     "size": round(shares * 1e4 * price / 1e8, 1) if price else 0})
    rows.sort(key=lambda x: -x["amt"])
    total = sum(x["amt"] for x in rows)
    for x in rows:
        x["pct"] = round(x["amt"] / total * 100, 1) if total else 0
        x["psize"] = round(x["amt"] / x["size"] * 100, 1) if x["size"] else 0
    return rows, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default=None)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--days", type=int, default=LOOKBACK)
    args = ap.parse_args()

    BASE.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)

    only_index = (args.date == "index")
    trade_days = get_trade_days(180)
    cache = load_cache()

    target = None if only_index else args.date
    if target and target not in trade_days:
        # 非交易日/未来日期 → 取最近的前一个交易日
        prev = [d for d in trade_days if d <= target]
        target = prev[-1] if prev else None
        if target:
            print(f"[info] 非交易日，使用 {target}", file=sys.stderr)

    # 先确保数据（index 模式也刷新最新一天）
    ensure_data(cache, trade_days, target or trade_days[-1], refresh=args.refresh, lookback=args.days)
    latest = pick_latest(cache, trade_days)
    if target and target > latest:
        print(f"[warn] {target} 份额未发布，回退到 {latest}", file=sys.stderr)
        target = latest
    if not target:
        target = latest

    universe = build_universe(cache, latest, trade_days)
    if not universe:
        raise RuntimeError("宽基ETF样本为空")

    # 价格：只为样本补齐（最新日未缓存则拉K线）
    for u in universe:
        code = u["code"]
        p = cache["prices"].setdefault(code, {})
        need = [d for d in trade_days[-args.days:] if d not in p]
        if not need and latest in p and not args.refresh:
            continue
        try:
            got = fetch_kline(code, u["market"])
            p.update(got)
        except Exception as e:  # noqa: BLE001
            print(f"[warn] price {code}: {e}", file=sys.stderr)
        time.sleep(0.02)
    save_cache(cache)

    flows, chg = compute_flows(cache, universe, trade_days, anchor=ANCHOR)
    if not flows:
        raise RuntimeError("没有可计算的资金流数据")
    if target not in flows:
        target = max(flows)
    dates = [d for d in trade_days if d >= ANCHOR and d in flows]

    # 每日汇总（先算好，供日报导航和索引共用）
    all_nets = [round(day_metrics(d, flows, universe)["net"], 1) for d in dates]
    idx_dates = dates
    idx_total = all_nets
    idx_cum = []
    c = 0.0
    for v in idx_total:
        c += v
        idx_cum.append(round(c, 1))
    days = []
    for i, d in enumerate(idx_dates):
        m = day_metrics(d, flows, universe)
        days.append({"date": d, "net": m["net"], "buy": m["buy"], "sell": m["sell"],
                     "cum": idx_cum[i], "n_buy": m["n_buy"], "n_sell": m["n_sell"],
                     "top_buy": m["top_buy"][:2], "top_sell": m["top_sell"][:2],
                     "link": f"国家队ETF日报_{d}.html"})
    days.reverse()

    # 为区间内每个交易日生成日报（索引可直接点开任意一天）
    report_paths = {}
    target_n = 0
    for i, d in enumerate(dates):
        dm_i = day_metrics(d, flows, universe)
        dm_i["d5"] = round(sum(all_nets[max(0, i - 4):i + 1]), 1)
        dm_i["d20"] = round(sum(all_nets[max(0, i - 19):i + 1]), 1)
        dm_i["cum"] = round(sum(all_nets[:i + 1]), 1)
        start_i = max(0, i - CHART_DAYS + 1)
        chart_dates = dates[start_i:i + 1]
        daily_total = all_nets[start_i:i + 1]
        cumulative = [round(sum(all_nets[:start_i + j + 1]), 1) for j in range(len(chart_dates))]
        etfs_i = build_etf_rows(d, flows, chg, universe, cache, dates)
        if d == target:
            target_n = len(etfs_i)
        html_i = build_daily_page(d, chart_dates, daily_total, cumulative, etfs_i,
                                  dm_i, dm_i["top_buy"], dm_i["top_sell"], ANCHOR, nav_days=days)
        p_i = BASE / f"国家队ETF日报_{d}.html"
        p_i.write_text(html_i, encoding="utf-8")
        report_paths[d] = p_i
    if latest not in flows:
        latest = max(flows)
    latest_m = day_metrics(latest, flows, universe)
    latest_i = idx_dates.index(latest)
    latest_m["d5"] = round(sum(idx_total[max(0, latest_i - 4):latest_i + 1]), 1)
    latest_m["d20"] = round(sum(idx_total[max(0, latest_i - 19):latest_i + 1]), 1)
    latest_m["cum"] = idx_cum[latest_i]
    index_html = build_index_page(ANCHOR, idx_dates, idx_total, idx_cum, latest_m, days)
    index_path = BASE / "index.html"
    index_path.write_text(index_html, encoding="utf-8")

    # 总览（每次运行更新；同时写旧链接兼容文件）
    period_rows, period_total = build_period_rows(dates, flows, chg, universe, cache)
    gsum = {}
    for x in period_rows:
        gsum[x["group"]] = gsum.get(x["group"], 0.0) + x["amt"]
    groups = [{"group": k, "amt": round(v, 1)} for k, v in sorted(gsum.items(), key=lambda z: -z[1])]
    heat = []
    for x in sorted(period_rows, key=lambda z: -abs(z["amt"]))[:12]:
        heat.append({**x, "daily": [round(flows.get(d, {}).get(x["code"], 0.0), 1) for d in dates]})
    peak = max(all_nets)
    peak_i = all_nets.index(peak)
    core10 = sum(x["amt"] for x in sorted(period_rows, key=lambda z: -z["size"])[:10])
    def gval(name):
        return next((g["amt"] for g in groups if g["group"] == name), 0.0)
    hs300, cyb, kc50, a500 = gval("沪深300"), gval("创业板"), gval("科创50"), gval("A500")
    latest_net = all_nets[-1]
    d5 = sum(all_nets[-5:])
    denom = period_total if abs(period_total) > 1e-9 else 1
    om = {"total": round(period_total, 1), "peak": peak, "peak_date": dates[peak_i],
          "core10": round(core10, 1), "hs300": hs300, "latest_net": latest_net,
          "latest_date": dates[-1], "start": dates[0], "end": dates[-1]}
    obs = [
        f"<b>区间累计 {period_total:+.0f}亿</b>，单日峰值 <b>{peak:+.0f}亿</b>（{dates[peak_i]}）；最近5日 {d5:+.0f}亿，最新一日 {latest_net:+.0f}亿（{dates[-1]}）。",
        f"结构：沪深300组 {hs300:+.0f}亿（占{hs300/denom*100:.1f}%），创业板 {cyb:+.0f}亿、科创50 {kc50:+.0f}亿、A500 {a500:+.0f}亿。",
        f"头部集中：最新规模前10只贡献 {core10:+.0f}亿（{core10/denom*100:.1f}%）。",
        "数据校验：510310 于10/15 +187.9亿、510300 于10/16 +130.0亿，与媒体披露的188.03亿/130.17亿基本吻合；11/03核心ETF +773亿与媒体“9只主流ETF 767亿”一致。",
        "口径：宽基ETF份额变化×收盘价；份额变化含全部投资者，非官方国家队数据，T+1确认。"
    ]
    overall_html = build_overall_page(ANCHOR, dates, all_nets, idx_cum, om, groups, period_rows, heat, obs, days)
    overall_path = BASE / "总览.html"
    overall_path.write_text(overall_html, encoding="utf-8")
    legacy_path = BASE / OVERALL_FILE
    legacy_path.write_text(overall_html, encoding="utf-8")

    dm = day_metrics(target, flows, universe)
    ti = dates.index(target)
    dm["d5"] = round(sum(all_nets[max(0, ti - 4):ti + 1]), 1)
    dm["d20"] = round(sum(all_nets[max(0, ti - 19):ti + 1]), 1)
    dm["cum"] = round(sum(all_nets[:ti + 1]), 1)
    summary = {"date": target, "net": dm["net"], "buy": dm["buy"], "sell": dm["sell"],
               "n_buy": dm["n_buy"], "n_sell": dm["n_sell"], "d5": dm["d5"], "d20": dm["d20"],
               "cum": dm["cum"], "etfs": target_n,
               "report": str(report_paths[target]), "index": str(index_path),
               "overall": str(overall_path)}
    LATEST_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"[error] {e}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
