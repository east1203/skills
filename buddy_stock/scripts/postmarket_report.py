#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A股盘后简报生成器（静态 HTML，可离线打开）
用法：
  py postmarket_report.py                 # 生成最近交易日
  py postmarket_report.py 2026-11-02      # 生成指定交易日
  py postmarket_report.py 2026-10-30 2026-11-02   # 批量（按顺序生成，便于复盘）
输出：
  C:\\Users\\dongyongkang\\OneDrive\\2. 学习\\ai_agent\\stock_platform\\报告\\A股盘后简报\\YYYY-MM-DD.html
  .../index.html, reports.json, predictions/YYYY-MM-DD.json
"""
import sys, os, json, math, re, time, hashlib, html as html_mod
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter
import requests

OUT = Path(r"C:\Users\dongyongkang\OneDrive\2. 学习\ai_agent\stock_platform\报告\A股盘后简报")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

INDEXES = [
    ("1.000001", "上证指数", "sh000001"),
    ("0.399001", "深证成指", "sz399001"),
    ("0.399006", "创业板指", "sz399006"),
    ("1.000688", "科创50", "sh000688"),
    ("0.899050", "北证50", "bj899050"),
    ("1.000300", "沪深300", "sh000300"),
]
INDEX_SERIES = {}
DATA_VERSION = 17

HOLDINGS = OUT.parent / "持仓追踪" / "holdings.json"  # 权威持仓（交割单重放后由台账引擎维护）


def load_holdings():
    try:
        h = json.loads(HOLDINGS.read_text(encoding="utf-8"))
        return h if isinstance(h, list) else []
    except Exception:
        return []


def load_pool():
    """跟踪池 = holdings.json(持仓·权威) + pool.json(关注/近期分析)。
    pool.json 只维护关注/研究清单；持仓组的名称/成本/股数/行业一律以 holdings.json 为准。
    pool.json 中已不在 holdings.json 的旧持仓自动降级为关注（成本置空），避免用过期成本算浮盈。
    """
    pool = []
    fp = OUT / "pool.json"
    if fp.exists():
        try:
            p = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(p, list):
                pool = p
        except Exception:
            pool = []
    holds = load_holdings()
    if holds:
        by_code = {str(x.get("code")): x for x in pool}
        merged, seen = [], set()
        # 1) 持仓：holdings.json 覆盖 pool 中同代码条目
        for h in holds:
            code = str(h.get("code") or "")
            if not code:
                continue
            old = by_code.get(code) or {}
            merged.append({
                "code": code,
                "name": h.get("name") or old.get("name") or code,
                "group": "持仓",
                "sector": h.get("sector") or old.get("sector") or "",
                "cost": h.get("cost", old.get("cost")),
                "shares": h.get("shares", old.get("shares")),
                "hk": bool(h.get("hk") or len(code) == 5),
            })
            seen.add(code)
        # 2) 其余：关注/近期分析原样保留；旧持仓降级为关注
        for x in pool:
            code = str(x.get("code") or "")
            if not code or code in seen:
                continue
            x = dict(x)
            if x.get("group") == "持仓":
                x["group"] = "关注"
                x["cost"] = None
                sec = x.get("sector") or ""
                x["sector"] = (sec + "（已退出持仓）") if sec else "已退出持仓"
            merged.append(x)
            seen.add(code)
        return merged
    if pool:
        return pool
    return [{"code": c, "name": n, "group": "观察", "sector": "", "cost": None} for c, n in CORE]

CORE = [
    ("002192", "融捷股份"),
    ("002493", "荣盛石化"), ("600346", "恒力石化"), ("601233", "桐昆股份"), ("000703", "恒逸石化"),
    ("002648", "卫星化学"), ("600426", "华鲁恒升"), ("600188", "兖矿能源"), ("688331", "荣昌生物"),
    ("600150", "中国船舶"), ("000887", "中鼎股份"),
    ("600660", "福耀玻璃"), ("300760", "迈瑞医疗"), ("002415", "海康威视"),
    ("300124", "汇川技术"), ("000977", "浪潮信息"), ("000938", "紫光股份"), ("300850", "新强联"),
    ("300596", "利安隆"), ("603979", "金诚信"),
]

def sess():
    s = requests.Session()
    s.headers.update(UA)
    return s

S = sess()

_EM_PUSH_DOWN = False  # 东财 push2/push2his 在本机直连被断：熔断后直接走腾讯/新浪兜底

def get_json(url, params=None, timeout=25):
    global _EM_PUSH_DOWN
    fast = isinstance(url, str) and ("push2.eastmoney.com" in url or "push2his.eastmoney.com" in url)
    if fast and _EM_PUSH_DOWN:
        raise RuntimeError("eastmoney push2 disabled (host blocked)")
    last = None
    for i in range(1 if fast else 3):
        try:
            r = S.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last = e
            if fast:
                _EM_PUSH_DOWN = True
                break
            time.sleep(0.6 * (i + 1))
    raise last

def num(v, d=0.0):
    try:
        return float(v)
    except Exception:
        return d

DEFAULT_WEIGHTS = {"direction": 2.0, "range": 1.0, "level": 1.0, "sector": 1.0, "stock": 1.0}

def load_weights():
    fp = OUT / "weights.json"
    if fp.exists():
        try:
            w = json.loads(fp.read_text(encoding="utf-8"))
            out = dict(DEFAULT_WEIGHTS)
            for k in out:
                if k in w:
                    out[k] = float(w[k])
            return out
        except Exception:
            pass
    return dict(DEFAULT_WEIGHTS)

def opt_num(v):
    try:
        f = float(v)
        return f if f != 0 else None
    except Exception:
        return None

def em_secid(code):
    c = str(code)
    if len(c) == 5:  # 港股：东财 secid 前缀 116
        return "116." + c
    if c.startswith(("60", "68", "90", "5")):  # 沪市A股/科创/B股 + 沪市ETF(5xxxxx)
        return "1." + c
    return "0." + c

def tx_kline(secid, days=140):
    """腾讯日K备用源（东财限流/被代理拦截时兜底）。
    newfqkline 含成交额(第8列，万元→元)；kline 端点仅价格。直连失败时再走系统代理。
    港股走 hkfqkline（hk 前缀）；沪市ETF(5xxxxx)走 sh 前缀。"""
    if secid.startswith("90."):
        return []
    num = secid.split(".")[-1]
    if secid.startswith("116."):
        code = "hk" + num
    elif secid.startswith("1."):
        code = "sh" + num
    elif num.startswith("899"):
        code = "bj" + num
    else:
        code = "sz" + num
    endpoints = [
        ("https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get", f"{code},day,,,{days},qfq"),
        ("https://web.ifzq.gtimg.cn/appstock/app/kline/kline", f"{code},day,,,{days}"),
    ]
    if secid.startswith("116."):
        endpoints.insert(0, ("https://web.ifzq.gtimg.cn/appstock/app/hkfqkline/get", f"{code},day,,,{days},qfq"))
    for trust in (False, True):
        s = requests.Session(); s.trust_env = trust
        for url, param in endpoints:
            try:
                r = s.get(url, params={"param": param}, headers=UA, timeout=15)
                node = (r.json().get("data") or {}).get(code) or {}
                k = node.get("day") or node.get("qfqday") or []
            except Exception:
                k = []
            out = []
            for a in k:
                if len(a) < 6:
                    continue
                try:
                    amt = 0.0
                    if len(a) > 8 and a[8] not in (None, ""):
                        try:
                            amt = float(a[8]) * 1e4  # 万元 -> 元
                        except Exception:
                            amt = 0.0
                    out.append({"date": a[0], "open": float(a[1]), "close": float(a[2]),
                                "high": float(a[3]), "low": float(a[4]), "vol": float(a[5]),
                                "amount": amt})
                except Exception:
                    pass
            if out:
                return out
    return []

def em_kline(secid, days=140):
    try:
        u = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
        p = {"secid": secid, "klt": "101", "fqt": "1", "lmt": str(days),
             "end": "20500101", "fields1": "f1,f2,f3,f4,f5,f6",
             "fields2": "f51,f52,f53,f54,f55,f56,f57"}
        d = get_json(u, p)
        k = (d.get("data") or {}).get("klines") or []
    except Exception:
        return tx_kline(secid, days)
    out = []
    for row in k:
        a = row.split(",")
        if len(a) < 7:
            continue
        try:
            out.append({"date": a[0], "open": float(a[1]), "close": float(a[2]),
                        "high": float(a[3]), "low": float(a[4]), "vol": float(a[5]),
                        "amount": float(a[6])})
        except Exception:
            pass
    if not out and not secid.startswith("90."):
        return tx_kline(secid, days)
    return out

def em_boards():
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    rows = []
    for pn in range(1, 6):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f3", "fs": "m:90+t:2",
             "fields": "f2,f3,f9,f12,f14,f20,f62,f104,f105,f128,f136"}
        try:
            d = get_json(u, p)
        except Exception:
            break  # 本机代理拦截东财 clist 时降级：板块数据留空，不阻断报告
        diff = (d.get("data") or {}).get("diff") or []
        if not diff:
            break
        rows.extend(diff)
    # 去重
    seen, out = set(), []
    for x in rows:
        c = x.get("f12")
        if c and c not in seen:
            seen.add(c); out.append(x)
    out.sort(key=lambda x: (x.get("f20") or 0), reverse=True)
    return out

# ------------------------------------------------------------------ 同花顺板块（东财 clist 被拦截时的替代源）
THS_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
          "Referer": "http://q.10jqka.com.cn/"}
SECTOR_SOURCE = "em"


def _ths_num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except Exception:
        return None


def ths_boards():
    """同花顺行业板块（约 90 个）：涨跌幅 / 成交额 / 净流入 / 上涨下跌家数 / 领涨股。"""
    rows = []
    seen = set()
    for page in (1, 2):
        u = f"https://q.10jqka.com.cn/thshy/index/field/199112/order/desc/page/{page}/"
        try:
            r = requests.get(u, headers=THS_UA, timeout=20, proxies={"http": None, "https": None})
            r.encoding = "gbk"
            t = r.text
        except Exception:
            continue
        for m in re.finditer(
                r"<tr>\s*<td>(\d+)</td>\s*<td><a[^>]*code/(\d{6})/[^>]*>([^<]+)</a></td>(.*?)</tr>",
                t, re.S):
            code = m.group(2)
            if code in seen:
                continue
            tds = [html_mod.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                   for x in re.findall(r"<td[^>]*>(.*?)</td>", m.group(4), re.S)]
            if len(tds) < 9:
                continue
            seen.add(code)
            up = int(_ths_num(tds[4]) or 0)
            dn = int(_ths_num(tds[5]) or 0)
            # 列序：涨跌幅, 总成交量(万手), 总成交额(亿), 净流入(亿), 上涨家数, 下跌家数, ?, 领涨股, 最新价, 涨跌幅
            rows.append({
                "f12": code, "f14": html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip(),
                "f2": None, "f3": _ths_num(tds[0]), "f9": None,
                # 无板块市值字段：用成分股数作为规模代理，供热力图面积使用
                "f20": (up + dn) * 1e8,
                "f62": (_ths_num(tds[3]) or 0) * 1e8,   # 净流入（亿元→元）
                "f104": up, "f105": dn,
                "f128": tds[7] or None, "f136": _ths_num(tds[9]),  # 领涨股涨跌幅
                "amount_yi": _ths_num(tds[2]),           # 总成交额（亿元）
            })
    return rows


def ths_board_kline(code, days=160):
    """同花顺板块日线（last.js 约 140 天，不足时回退 all.js）。带重试，避免 WAF 瞬断导致整页板块缺失。"""
    for tail in ("last", "all"):
        u = f"https://d.10jqka.com.cn/v6/line/bk_{code}/01/{tail}.js"
        for attempt in (0, 1):
            try:
                r = requests.get(u, headers=THS_UA, timeout=20, proxies={"http": None, "https": None})
                txt = r.text
                j = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
                data = j.get("data") or ""
                out = []
                for row in data.split(";"):
                    a = row.split(",")
                    if len(a) < 7:
                        continue
                    d = a[0]
                    if len(d) != 8 or not d.isdigit():
                        continue
                    out.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:8]}",
                                "open": float(a[1]), "high": float(a[2]), "low": float(a[3]),
                                "close": float(a[4]), "vol": float(a[5]), "amount": float(a[6])})
                if len(out) >= min(25, days):
                    return out[-days:]
                break  # 数据不足，换下一个端点
            except Exception:
                if attempt == 0:
                    time.sleep(0.5)
                else:
                    break
    return []


def em_market_all():
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    rows = []
    total = None
    for pn in range(1, 80):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f3", "fs": "m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23",
             "fields": "f2,f3,f6,f8,f9,f12,f14,f15,f16,f18,f20,f62,f100"}
        d = get_json(u, p)
        data = d.get("data") or {}
        total = data.get("total")
        diff = data.get("diff") or []
        if not diff:
            break
        rows.extend(diff)
        if total and len(rows) >= total:
            break
    return rows

def sina_market_all():
    """新浪全A兜底（东财 clist 被断时）。限定 20s / 40 页，避免平台直连被限速时卡死；
    取不足则调用方回退“核心池广度”。默认代码序（非成交额序），保证部分样本的代表性。"""
    import json as _json
    import time as _t
    u = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
    ss = requests.Session(); ss.trust_env = True
    rows, page, t0 = [], 1, _t.time()
    while page <= 40 and (_t.time() - t0) < 20:
        p = {"page": page, "num": 100, "node": "hs_a", "symbol": "", "_s_r_a": "page"}
        try:
            r = ss.get(u, params=p, headers={**UA, "Referer": "https://finance.sina.com.cn/"}, timeout=8)
            txt = r.text.strip()
            try:
                data = _json.loads(txt)
            except Exception:
                data = _json.loads(txt.replace("'", '"')) if txt.startswith("[") else []
        except Exception:
            break
        if not data:
            break
        rows.extend(data)
        if len(data) < 100:
            break
        page += 1
    out = []
    for x in rows:
        try:
            code = (str(x.get("symbol", "")) or "")[2:]
            out.append({"f12": code, "f14": x.get("name"),
                        "f2": x.get("trade"), "f3": float(x.get("changepercent") or 0),
                        "f6": float(x.get("amount") or 0), "f8": x.get("turnoverratio"),
                        "f9": x.get("per"), "f20": x.get("mktcap"), "f62": 0, "f100": ""})
        except Exception:
            pass
    return out


def ths_pool(date, kind="zt"):
    """同花顺涨停池/炸板池兜底（东财 push2ex 对历史日间歇性 rc:204）。返回东财口径字段。"""
    base = "https://data.10jqka.com.cn/dataapi/limit_up/" + ("limit_up_pool" if kind == "zt" else "open_limit_pool")
    field = "199112,10,9001,330323,330324,330325,9002,330329,133971,133970,1968584,3475914,9003,9004"
    p = {"page": "1", "limit": "200", "field": field, "filter": "HS,GEM2STAR",
         "order_field": "330324", "order_type": "0", "date": date.replace("-", "")}
    try:
        r = S.get(base, params=p, headers={"Referer": "https://data.10jqka.com.cn/"}, timeout=20)
        info = ((r.json().get("data") or {}).get("info")) or []
    except Exception:
        return []
    out = []
    for x in info:
        try:
            ts = x.get("first_limit_up_time")
            fbt = int(datetime.fromtimestamp(float(ts)).strftime("%H%M%S")) if ts else 0
        except Exception:
            fbt = 0
        hd = x.get("high_days") or ""
        m = re.search(r"(\d+)板", hd)
        lbc = int(m.group(1)) if m else 1
        reason = x.get("reason_type") or ""
        out.append({"c": x.get("code"), "n": x.get("name"),
                    "zdp": num(x.get("change_rate")), "lbc": lbc, "fbt": fbt,
                    "zbc": int(num(x.get("open_num"))),
                    "hybk": (reason.split("+")[0] if reason else "其他"),
                    "reason": reason,
                    "amount": num(x.get("order_amount"))})
    return out

def em_pool(ep, date):
    u = f"https://push2ex.eastmoney.com/{ep}"
    p = {"ut": "7eea3edcaed734bea9cbfc24409ed989", "dpt": "wz.ztzt",
         "Pageindex": "0", "pagesize": "300",
         "sort": ("fund:asc" if "DTPool" in ep else "fbt:asc"),
         "date": date.replace("-", ""), "_": "1"}
    pool = []
    try:
        d = get_json(u, p, timeout=20)
        pool = (d.get("data") or {}).get("pool") or []
    except Exception:
        pool = []
    if not pool and "DTPool" not in ep:
        p2 = dict(p); p2["sort"] = "fund:asc"
        try:
            d = get_json(u, p2, timeout=20)
            pool = (d.get("data") or {}).get("pool") or []
        except Exception:
            pool = []
    if not pool:
        if "ZTPool" in ep:
            pool = ths_pool(date, "zt")
        elif "ZBPool" in ep:
            pool = ths_pool(date, "zb")
    return pool

def em_news_all(date):
    """当日东财快讯全量（盘后热点过滤用）；em_news 只取前 10 条保持原行为。"""
    u = "https://np-listapi.eastmoney.com/comm/web/getNewsByColumns"
    out, seen = [], set()
    for col in ("350", "354"):
        for page in range(1, 6):
            p = {"client": "web", "biz": "web_news_col", "column": col, "order": "1",
                 "page_index": str(page), "page_size": "30", "req_trace": "1",
                 "fields": "code,showTime,title,mediaName,summary,url"}
            try:
                j = get_json(u, p, timeout=15)
                lst = (j.get("data") or {}).get("list") or []
            except Exception:
                break
            if not lst:
                break
            old = False
            for x in lst:
                ts = x.get("showTime") or ""
                if not ts.startswith(date):
                    if ts[:10] < date:
                        old = True
                    continue
                title = x.get("title") or ""
                if not title or title in seen:
                    continue
                seen.add(title)
                if any(k in title for k in ("央行", "证监会", "国务院", "财政部", "发改委", "降准", "降息", "回购")):
                    tag, w = "政策", 3
                elif any(k in title for k in ("AI", "芯片", "算力", "机器人", "新能源", "光伏", "锂", "半导体")):
                    tag, w = "产业", 2
                else:
                    tag, w = "市场", 1
                out.append({"title": title, "src": x.get("mediaName") or "东方财富",
                            "time": ts[11:16], "tag": tag, "w": w,
                            "effect": (x.get("summary") or "")[:80]})
            if old:
                break
    out.sort(key=lambda x: (-x["w"], x["time"]))
    return out

def em_news(date):
    return em_news_all(date)[:10]

def ann_classify(title):
    """公告分类：异常波动/停复牌/增减持/异动风险/业绩/回购订单/重组并购/分红。"""
    if "异常波动" in title:
        return "异常波动", "异动", 4
    if "停牌" in title or "复牌" in title:
        return "停复牌", "停复牌", 4
    if "增持" in title:
        return "增减持", "增持", 3
    if any(k in title for k in ("减持", "权益变动", "协议转让", "要约收购")):
        return "增减持", "减持", 3
    if "问询" in title and "回复" in title:
        return "重组并购", "重组", 3
    if any(k in title for k in ("立案", "处罚", "问询", "监管", "风险提示", "澄清", "终止上市", "退市")):
        return "异动风险", "风险", 4
    if any(k in title for k in ("业绩", "预增", "预减", "扭亏")):
        return "业绩", "业绩", 3
    if any(k in title for k in ("回购", "中标", "合同", "签署")):
        return "回购/订单", "利好", 3
    if any(k in title for k in ("重组", "收购", "兼并")):
        return "重组并购", "重组", 3
    if "分红" in title:
        return "分红", "分红", 2
    return "其他", "公告", 1

def em_announcements(date, pages=3):
    url = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
    hdr = {"User-Agent": "Mozilla/5.0", "Referer": "http://www.cninfo.com.cn/"}
    rows = []
    for col in ("szse", "sse"):
        for page in range(1, pages + 1):
            try:
                r = S.post(url, data={"pageNum": str(page), "pageSize": "30", "column": col,
                                      "tabName": "fulltext", "plate": "", "stock": "", "searchkey": "",
                                      "secDate": "", "tdate": "", "type": "", "isHLtitle": "true",
                                      "seDate": f"{date}~{date}"}, headers=hdr, timeout=20)
                anns = r.json().get("announcements") or []
            except Exception:
                break
            if not anns:
                break
            rows.extend(anns)
            time.sleep(0.15)
    bad = ("法律意见书", "股东大会决议", "翌日披露", "募集说明书",
           "会计师事务所", "评估有限公司", "专项核查意见", "专项说明")
    seen, out = set(), []
    for a in rows:
        title = a.get("announcementTitle") or ""
        if any(b in title for b in bad):
            continue
        key = (a.get("secCode"), title)
        if key in seen:
            continue
        seen.add(key)
        cat, tag, w = ann_classify(title)
        if w < 2:
            continue
        ts = a.get("announcementTime")
        try:
            tm = datetime.fromtimestamp(ts / 1000).strftime("%H:%M") if ts else ""
        except Exception:
            tm = ""
        out.append({"name": a.get("secName"), "code": a.get("secCode"),
                    "title": title, "time": tm, "tag": tag, "w": w, "cat": cat})
    cat_pri = {"异常波动": 0, "停复牌": 1, "增减持": 2, "异动风险": 3, "业绩": 4,
               "回购/订单": 5, "重组并购": 6, "分红": 7, "其他": 8}
    out.sort(key=lambda x: (cat_pri.get(x.get("cat"), 9), -x["w"], x["time"]))
    # 同一股票同一分类最多保留 2 条，避免重组草案/回购系列刷屏
    capped, cnt = [], {}
    for x in out:
        k = (x.get("code"), x.get("cat"))
        if cnt.get(k, 0) >= 2:
            continue
        cnt[k] = cnt.get(k, 0) + 1
        capped.append(x)
    return capped[:30]

def em_index_constituents():
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    rows = []
    for pn in range(1, 5):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f12", "fs": "b:BK0500", "fields": "f12,f14,f20"}
        try:
            d = get_json(u, p, timeout=15)
            rows.extend((d.get("data") or {}).get("diff") or [])
        except Exception:
            break
    seen, out = set(), []
    for x in sorted(rows, key=lambda z: z.get("f12") or ""):
        c = x.get("f12")
        if c and c not in seen:
            seen.add(c); out.append((c, x.get("f14")))
    return out

def sina_index_constituents():
    """沪深300成分清单（新浪行情中心兜底；东财 push2 clist 被本机代理拦截时使用）。"""
    u = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
    rows = []
    for page in range(1, 5):
        p = {"page": str(page), "num": "100", "sort": "symbol", "asc": "1",
             "node": "hs300", "_s_r_a": "page"}
        try:
            r = requests.get(u, params=p, headers={**THS_UA, "Referer": "https://finance.sina.com.cn/"}, timeout=15)
            txt = r.text.strip()
            arr = json.loads(txt) if txt.startswith("[") else []
        except Exception:
            break
        if not arr:
            break
        rows.extend(arr)
        if len(arr) < 100:
            break
    seen, out = set(), []
    for x in rows:
        c = str(x.get("code") or "")
        if c and c not in seen:
            seen.add(c); out.append((c, x.get("name")))
    return out

def index_breadth_quotes(codes):
    q = tencent_batch_quotes([c for c, _ in codes])
    up = sum(1 for v in q.values() if (v.get("pct") or 0) > 0)
    dn = sum(1 for v in q.values() if (v.get("pct") or 0) < 0)
    return {"name": "沪深300", "up": up, "down": dn, "total": len(q)} if q else None

def sample_breadth(date, hist):
    up = down = total = 0
    for s in hist.values():
        idx = find_row(s, date)
        if idx is None:
            continue
        total += 1
        r = pct_change(s, idx)
        if r > 0: up += 1
        elif r < 0: down += 1
    return {"name": "沪深300样本50", "up": up, "down": down, "total": total} if total else None

def em_index_breadth(board="BK0500", name="沪深300"):
    u = "https://push2.eastmoney.com/api/qt/clist/get"
    up = down = total = 0
    for pn in range(1, 5):
        p = {"pn": str(pn), "pz": "100", "po": "1", "np": "1", "fltt": "2", "invt": "2",
             "fid": "f3", "fs": f"b:{board}", "fields": "f3,f12,f14"}
        try:
            d = get_json(u, p, timeout=15)
            rows = (d.get("data") or {}).get("diff") or []
        except Exception:
            break
        if not rows:
            break
        total = (d.get("data") or {}).get("total") or total
        up += sum(1 for x in rows if num(x.get("f3")) > 0)
        down += sum(1 for x in rows if num(x.get("f3")) < 0)
        if total and pn * 100 >= total:
            break
    return {"name": name, "up": up, "down": down, "total": total} if total else None

def em_lhb_inst(date):
    """机构席位：按个股聚合净买卖 + 机构合计买卖。"""
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPT_ORGANIZATION_TRADE_DETAILS", "columns": "ALL",
         "filter": f"(TRADE_DATE='{date}')", "pageNumber": "1", "pageSize": "100",
         "sortColumns": "TRADE_DATE,NET_BUY_AMT", "sortTypes": "-1,-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if not rows:
        return None
    total_buy = sum(num(x.get("BUY_AMT")) for x in rows)
    total_sell = sum(num(x.get("SELL_AMT")) for x in rows)
    total_net = sum(num(x.get("NET_BUY_AMT")) for x in rows)
    agg = {}
    for x in rows:
        c = x.get("SECURITY_CODE")
        if not c:
            continue
        a = agg.setdefault(c, {"name": x.get("SECURITY_NAME_ABBR"), "code": c,
                               "net": 0.0, "pct": num(x.get("CHANGE_RATE"))})
        a["net"] += num(x.get("NET_BUY_AMT"))
    top = sorted(agg.values(), key=lambda x: x["net"], reverse=True)[:5]
    sell = sorted([x for x in agg.values() if x["net"] < 0], key=lambda x: x["net"])[:3]
    return {"count": len(agg), "rows": len(rows), "total_buy": total_buy,
            "total_sell": total_sell, "total_net": total_net, "top": top, "sell": sell}

SEAT_NICKS = [
    ("华鑫证券有限责任公司上海分公司", "章盟主/量化"),
    ("华鑫证券有限责任公司上海红宝石路", "赵老哥"),
    ("中国银河证券股份有限公司绍兴", "赵老哥"),
    ("国泰君安证券股份有限公司上海江苏路", "炒股养家系"),
    ("国盛证券有限责任公司宁波桑田路", "桑田路"),
    ("财通证券股份有限公司杭州上塘路", "上塘路"),
    ("中国银河证券股份有限公司北京中关村大街", "中关村"),
    ("东方财富证券股份有限公司拉萨团结路", "拉萨天团"),
    ("东方财富证券股份有限公司拉萨东环路", "拉萨天团"),
    ("国泰君安证券股份有限公司南京太平南路", "南京太平南路"),
    ("华泰证券股份有限公司深圳益田路荣超商务中心", "益田路"),
]

def seat_nick(name):
    for k, v in SEAT_NICKS:
        if k in (name or ""):
            return v
    return ""

def em_lhb_seats(date):
    """活跃营业部（游资通道）：净买入前列 + 净卖出前列。"""
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPT_OPERATEDEPT_ACTIVE", "columns": "ALL",
         "filter": f"(ONLIST_DATE='{date}')", "pageNumber": "1", "pageSize": "60",
         "sortColumns": "TOTAL_NETAMT", "sortTypes": "-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if not rows:
        return None
    def pack(x):
        name = x.get("OPERATEDEPT_NAME") or x.get("ORG_NAME_ABBR") or ""
        names = (x.get("SECURITY_NAME_ABBR") or "").split()
        return {"name": name, "nick": seat_nick(name),
                "buy": num(x.get("TOTAL_BUYAMT")), "sell": num(x.get("TOTAL_SELLAMT")),
                "net": num(x.get("TOTAL_NETAMT")),
                "appear_buy": int(num(x.get("BUYER_APPEAR_NUM"))),
                "appear_sell": int(num(x.get("SELLER_APPEAR_NUM"))),
                "stocks": names[:8]}
    top = [pack(x) for x in rows[:6]]
    sell_rows = [x for x in rows if num(x.get("TOTAL_NETAMT")) < 0][-3:][::-1]
    return {"count": len(rows), "top": top, "sell": [pack(x) for x in sell_rows]}

def ths_new_highs(limit=30):
    """同花顺「创历史新高」榜（服务端渲染页，前 50 条）。仅最新交易日收盘后有意义；盘前页面会清空。"""
    pat = (r'<tr[^>]*>\s*<td[^>]*class="first tc">(\d+)</td>.*?stockpage\.10jqka\.com\.cn/(\d{6})/"[^>]*>.*?</a></td>\s*'
           r'<td class="tc"><a[^>]*>([^<]+)</a></td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)</td>\s*'
           r'<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*>([^<]*)</td>')
    def f(v):
        try:
            return round(float(str(v).replace("%", "").strip()), 2)
        except Exception:
            return None
    for attempt in range(2):
        try:
            r = S.get("http://data.10jqka.com.cn/rank/cxg/",
                      headers={"Referer": "http://data.10jqka.com.cn/"}, timeout=20)
            r.encoding = "gbk"
            rows = re.findall(pat, r.text, re.S)
            items = [{"rank": int(x[0]), "code": x[1], "name": x[2], "pct": f(x[3]),
                      "turnover": f(x[4]), "price": f(x[5]), "prev_high": f(x[6]),
                      "prev_date": x[7]} for x in rows]
            if items:
                return {"count": len(items), "items": items[:limit], "source": "同花顺",
                        "note": "创历史新高榜（同花顺行情口径，前50条；生成时快照，盘前为空）"}
        except Exception:
            pass
        time.sleep(1.0)
    return None

def ths_hot_map():
    """同花顺热榜标签：code -> 概念标签/人气标签/热度。"""
    try:
        r = S.get("https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock",
                  params={"stock_type": "a", "type": "day", "list_type": "normal"}, timeout=15)
        lst = ((r.json().get("data") or {}).get("stock_list")) or []
        out = {}
        for x in lst:
            code = str(x.get("code") or "")
            if not code:
                continue
            tag = x.get("tag") or {}
            out[code] = {"tags": (tag.get("concept_tag") or [])[:3],
                         "pop": tag.get("popularity_tag") or "",
                         "hot_value": num(x.get("rate")), "order": x.get("order")}
        return out
    except Exception:
        return {}

def prev_hot_ranks(date):
    """上一份数据包的人气榜排名（用于计算排名变动）。"""
    try:
        files = sorted([p for p in (OUT / "data").glob("20*.json") if p.stem < date], reverse=True)
        if not files:
            return {}
        d = json.loads(files[0].read_text(encoding="utf-8"))
        hr = d.get("hot_rank") or {}
        return {x.get("code"): x.get("rank") for x in (hr.get("items") or []) if x.get("code")}
    except Exception:
        return {}

def em_hot_rank(date=None):
    """东财股吧人气榜 Top12 + 同花顺概念标签 + 较上一份报告的排名变动。"""
    try:
        r = S.post("https://emappdata.eastmoney.com/stockrank/getAllCurrentList",
                   json={"appId": "appId01", "globalId": "786e4c21-70dc-435a-93bb-38",
                         "marketType": "", "pageNo": 1, "pageSize": 100}, timeout=15)
        lst = (r.json().get("data")) or []
    except Exception:
        return None
    if not lst:
        return None
    total = len(lst)
    lst = lst[:12]
    codes = [re.sub(r"^(SH|SZ|BJ)", "", x.get("sc") or "") for x in lst]
    quotes = tencent_batch_quotes([c for c in codes if c])
    ths = ths_hot_map()
    prev = prev_hot_ranks(date) if date else {}
    items = []
    for x in lst:
        code = re.sub(r"^(SH|SZ|BJ)", "", x.get("sc") or "")
        q = quotes.get(code) or {}
        t = ths.get(code) or {}
        pr = prev.get(code)
        items.append({"rank": x.get("rk"), "code": code,
                      "name": q.get("name") or "",
                      "price": q.get("price"), "pct": q.get("pct"),
                      "tags": t.get("tags") or [], "pop": t.get("pop") or "",
                      "prev_rank": pr,
                      "change": (pr - x.get("rk")) if (pr and x.get("rk")) else None})
    return {"items": items, "source": "东方财富人气榜（股吧）＋同花顺概念标签",
            "total": total}

def tencent_batch_quotes(codes):
    out = {}
    if not codes:
        return out
    def qc(c):
        c = str(c)
        if len(c) == 5:  # 港股
            return "hk" + c
        if c.startswith(("6", "9", "5")):  # 沪市股票/ETF(5xxxxx)
            return "sh" + c
        if c.startswith(("8", "4")):
            return "bj" + c
        return "sz" + c
    for i in range(0, len(codes), 40):
        chunk = codes[i:i + 40]
        try:
            r = S.get("https://qt.gtimg.cn/q=" + ",".join(qc(c) for c in chunk), timeout=15)
            r.encoding = "gbk"
            for line in r.text.strip().split(";"):
                if "~" not in line:
                    continue
                p = line.split("~")
                if len(p) < 50:
                    continue
                code = p[2]
                out[code] = {"name": p[1], "price": num(p[3]), "pct": num(p[32]), "amount": num(p[37]) * 1e4,
                             "turnover": opt_num(p[38]), "pe": opt_num(p[39]),
                             "float_cap": num(p[44]) * 1e8, "mcap": num(p[45]) * 1e8,
                             "pb": opt_num(p[46]), "vol_ratio": opt_num(p[49])}
        except Exception:
            continue
    return out

def csindex_pe_stats(index_code="000300", date=None):
    u = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
    try:
        r = S.get(u, params={"indexCode": index_code, "startDate": "20150101", "endDate": datetime.now().strftime("%Y%m%d")}, timeout=30)
        j = r.json()
        rows = j.get("data") or []
        cutoff = (date or datetime.now().strftime("%Y-%m-%d")).replace("-", "")
        rows = [x for x in rows if str(x.get("tradeDate", "")) <= cutoff]
        pes = [float(x["peg"]) for x in rows if x.get("peg") not in (None, "", "-") and float(x["peg"]) > 0]
        if not pes:
            return None
        cur = pes[-1]
        pct = sum(1 for x in pes if x <= cur) / len(pes) * 100
        return {"current": round(cur, 2), "percentile": round(pct, 1), "min": round(min(pes), 2),
                "max": round(max(pes), 2), "median": round(sorted(pes)[len(pes)//2], 2), "n": len(pes)}
    except Exception:
        return None

def macro_pmi(date=None):
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPT_ECONOMY_PMI", "columns": "ALL", "pageNumber": "1",
         "pageSize": "36", "sortColumns": "REPORT_DATE", "sortTypes": "-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=15)
        rows = (d.get("result") or {}).get("data") or []
        if date:
            rows = [x for x in rows if str(x.get("REPORT_DATE", ""))[:10] <= date]
        if not rows:
            return None
        r = rows[0]
        return {"date": str(r.get("REPORT_DATE"))[:10], "make": num(r.get("MAKE_INDEX")),
                "nonmake": num(r.get("NMAKE_INDEX"))}
    except Exception:
        return None

def index_pe():
    out = {}
    for code, name in (("sh000001", "上证指数"), ("sh000300", "沪深300"),
                       ("sz399006", "创业板指"), ("sh000688", "科创50")):
        try:
            r = S.get(f"https://qt.gtimg.cn/q={code}", timeout=10)
            r.encoding = "gbk"
            a = r.text.split('"')[1].split("~")
            pe = float(a[39]) if len(a) > 39 and a[39] not in ("", "-") else None
            if pe:
                out[name] = round(pe, 2)
        except Exception:
            continue
    return out

def compute_market_strategy(data):
    ind = next((x for x in data.get("indices", []) if x["code"] == "1.000001"), None)
    if not ind:
        return None
    pe_map = data.get("index_pe") or {}
    ps = data.get("pe_stats") or {}
    pe = pe_map.get("沪深300") or pe_map.get("上证指数")
    pct = ps.get("percentile")
    if pct is not None:
        if pct < 20: vscore = 90
        elif pct < 40: vscore = 75
        elif pct < 60: vscore = 55
        elif pct < 80: vscore = 35
        else: vscore = 15
    elif pe:
        if pe < 10: vscore = 90
        elif pe < 12: vscore = 75
        elif pe < 15: vscore = 55
        elif pe < 18: vscore = 35
        else: vscore = 15
    else:
        vscore = 50
    b = data.get("breadth", {})
    up, dn = b.get("up") or 0, b.get("down") or 0
    br = (up / max(up + dn, 1)) * 100
    zt, dt = b.get("zt"), b.get("dt")
    zt_s = 50 if zt is None else min(100, 50 + (zt - (dt or 0)) * 1.2)
    ft = data.get("followthrough") or {}
    promo = ft.get("promotion_rate")
    mg = data.get("margin") or {}
    heat = 0.30 * (data.get("amount_percentile") or 50) + 0.25 * br + 0.20 * zt_s + 0.15 * (promo if promo is not None else 50) + 0.10 * (50 + (mg.get("zdf") or 0) * 10)
    heat = max(0, min(100, heat))
    sscore = heat if heat <= 85 else max(20, 100 - (heat - 85) * 2)
    auto = data.get("auto_news") or []
    try:
        nf = OUT / "news" / f"{data.get('date')}.json"
        manual = json.loads(nf.read_text(encoding="utf-8")) if nf.exists() else []
    except Exception:
        manual = []
    pnews = manual + auto
    pc = sum(1 for n in pnews if n.get("tag") == "政策")
    neg = sum(1 for n in pnews if any(k in (n.get("title") or "") for k in ("收紧", "加息", "处罚", "监管从严")))
    pscore = max(10, min(95, 45 + pc * 12 - neg * 10))
    secs = data.get("sectors", {}).get("all", [])
    pos5 = sum(1 for x in secs if (x.get("ret5") or 0) > 0) / max(len(secs), 1) * 100
    pos20 = sum(1 for x in secs if (x.get("ret20") or 0) > 0) / max(len(secs), 1) * 100
    top5 = sum((x.get("ret5") or 0) for x in secs[:10]) / max(len(secs[:10]), 1)
    pmi = data.get("macro") or {}
    pmi_s = max(0, min(100, 50 + (pmi.get("make", 50) - 50) * 8)) if pmi else 50
    prscore = max(0, min(100, 0.4 * pmi_s + 0.3 * pos5 + 0.2 * pos20 + 0.1 * max(0, min(100, 50 + top5 * 4))))
    ret20 = (ind["close"] / ind["hist"][-21] - 1) * 100 if len(ind.get("hist", [])) >= 21 else 0
    tscore = 50 + (20 if ind["close"] >= ind["ma20"] else -20) + (15 if ind["close"] >= ind["ma60"] else -15)
    tscore += max(-15, min(15, ret20 * 2))
    tscore = max(0, min(100, tscore))
    weights = {"估值": 0.25, "情绪": 0.25, "政策": 0.15, "景气": 0.20, "趋势": 0.15}
    scores = {"估值": vscore, "情绪": sscore, "政策": pscore, "景气": prscore, "趋势": tscore}
    total = sum(scores[k] * weights[k] for k in weights)
    if total >= 80:
        pos, cash, action = "75%–85%", "15%–25%", "积极加仓 / 持有"
    elif total >= 65:
        pos, cash, action = "60%–75%", "25%–40%", "逢低加仓 / 持有"
    elif total >= 50:
        pos, cash, action = "45%–60%", "40%–55%", "持有 / 均衡"
    elif total >= 35:
        pos, cash, action = "30%–45%", "55%–70%", "减仓 / 谨慎"
    else:
        pos, cash, action = "15%–30%", "70%–85%", "持币观望"
    if tscore < 35 and vscore >= 65:
        cycle = "熊末 / 筑底" if ind.get("drawdown", 0) <= -20 else "回调 / 震荡偏弱"
    elif tscore < 45 and vscore >= 65: cycle = "复苏初期"
    elif tscore < 45: cycle = "震荡偏弱"
    elif tscore >= 60 and heat < 80: cycle = "主升"
    elif heat >= 80 and vscore < 40: cycle = "过热"
    elif tscore < 45 and heat >= 65: cycle = "退潮"
    else: cycle = "震荡"
    def _rank20(y):
        v = y.get("ret20")
        return v if isinstance(v, (int, float)) else (y.get("ret") or 0)

    def _sec_reason(x):
        r20, r5 = x.get("ret20"), x.get("ret5")
        if isinstance(r20, (int, float)):
            return f"20日{r20:+.1f}% · 5日{(r5 if isinstance(r5, (int, float)) else 0):+.1f}%"
        return f"当日{(x.get('ret') or 0):+.1f}%（5/20日K线缺失）"

    over, under = [], []
    for x in sorted([y for y in secs if _rank20(y) > 0], key=_rank20, reverse=True)[:5]:
        over.append({"name": x["name"], "reason": _sec_reason(x)})
    for x in sorted(secs, key=_rank20)[:5]:
        under.append({"name": x["name"], "reason": _sec_reason(x)})
    analogies = [
        {"period": "2005–2007", "driver": "股改+汇改+经济高增", "valuation": "沪深300 PE 12→50x", "outcome": "上证998→6124，随后−72%"},
        {"period": "2008", "driver": "全球金融危机", "valuation": "PE 15→12x", "outcome": "单边下跌，政策底后仍磨底"},
        {"period": "2014–2015", "driver": "杠杆牛+互联网+", "valuation": "创业板 PE 60→140x", "outcome": "创业板+400%，随后−70%"},
        {"period": "2019–2021", "driver": "核心资产+新能源", "valuation": "沪深300 PE 12→18x", "outcome": "结构牛，2021见顶后−40%"},
        {"period": "2022–2024", "driver": "地产/外需/信心", "valuation": "沪深300 PE 10–13x", "outcome": "震荡下行，2024-09政策底"},
    ]
    supports = [x for x in [ind.get("low"), ind.get("ma20"), ind.get("ma60")] if x and x < ind["close"]]
    add_px = max(supports) * 0.995 if supports else ind["close"] * 0.97
    resists = [x for x in [ind.get("high"), ind.get("ma20"), ind.get("ma60")] if x and x > ind["close"]]
    red_px = min(resists) if resists else ind["close"] * 1.05
    inv_px = min([x for x in [ind.get("ma60"), ind.get("low")] if x] or [ind["close"] * 0.95])
    ap = data.get("amount_percentile")
    dd = ind.get("drawdown")
    # 按当前估值/趋势/情绪选择最接近的历史阶段，并给出“不同点”，避免固定文案
    if heat >= 82 and (pct is None or pct >= 70):
        apick = {"period": "2015H1", "market": "杠杆牛加速期",
                 "similar": "情绪与成交额高位、估值偏贵、赚钱效应强",
                 "outcome": "急涨后监管降温，指数回撤30%+",
                 "diff": "当前两融与场外杠杆水平不同，需盯成交额分位与监管口径，而非简单类比顶部"}
    elif pct is not None and pct <= 25 and (dd or 0) <= -15:
        apick = {"period": "2018Q4 / 2024-09", "market": "政策底附近",
                 "similar": "估值低位+政策转向+情绪冰点",
                 "outcome": "先震荡磨底，后在政策与增量资金推动下结构修复",
                 "diff": "本轮盈利周期更弱，修复速度取决于政策落地与中长期资金入市节奏"}
    elif tscore >= 58 and heat < 75:
        apick = {"period": "2019年初", "market": "估值修复期",
                 "similar": "估值中位偏低+政策友好+成交温和放大",
                 "outcome": "主线轮动扩散，回踩MA60不破则延续",
                 "diff": "当前AI主线集中度更高，指数弹性弱于结构，需防单一赛道拥挤"}
    elif tscore < 42 and (pct is None or pct < 50):
        apick = {"period": "2022-04 / 2023-10", "market": "弱趋势磨底",
                 "similar": "趋势偏弱+估值不高+量能萎缩",
                 "outcome": "底部反复，等放量与政策共振才确认右侧",
                 "diff": "当前政策托底更强，但盈利弹性不足，磨底时间可能拉长"}
    else:
        apick = {"period": "2019初 / 2024-09后", "market": "震荡修复期",
                 "similar": "估值中位+政策积极+景气偏弱",
                 "outcome": "震荡抬升，结构行情为主",
                 "diff": "AI主线独立性强、轮动快，追高易被套，回踩关键均线更重要"}
    analogy_note = (f"当前更像 {apick['period']}（{apick['market']}）：{apick['similar']}；"
                    f"当时路径：{apick['outcome']}。不同点：{apick['diff']}。"
                    f"当前读数：沪深300 PE {pe or '—'}（2015年来分位 {pct if pct is not None else '—'}%）、"
                    f"成交额分位 P{ap if ap is not None else '—'}、上证距区间高点 {dd if dd is not None else '—'}%、"
                    f"情绪热度 {heat:.0f}/100。")
    summary = f"综合评分 {total:.0f}，{cycle}；建议权益仓位 {pos}、现金 {cash}，操作：{action}。"
    cash_watch = "是（现金为主）" if total < 50 else "否"
    return {"score": round(total, 1), "cycle": cycle, "position": pos, "cash": cash,
            "action": action, "cash_watch": cash_watch, "analogy_note": analogy_note,
            "analogy_pick": apick, "valuation_percentile": pct, "drawdown": dd,
            "confidence": round(min(0.8, 0.45 + abs(total - 50) / 100), 2),
            "factors": [{"name": k, "score": round(scores[k], 1), "weight": weights[k]} for k in weights],
            "heat": round(heat, 1), "triggers": {
                "add": [f"上证回踩 {add_px:.0f} 附近且成交额缩至20日均量0.8倍以下（缩量回踩）",
                        f"沪深300 PE 分位回落至 30% 下方，或政策端出现增量资金安排"],
                "reduce": [f"上证冲高 {red_px:.0f} 附近且量能背离（价涨量缩/长上影）",
                           "成交额分位 >90% 且涨停数骤降、炸板率 >35%"],
                "invalidation": f"上证收盘跌破 {inv_px * 0.99:.0f}（60日线/前低下方）且成交额≥20日均量1.2倍，视为本轮反弹失效"},
            "sectors": {"over": over, "under": under}, "analogies": analogies,
            "summary": summary, "pe": pe_map}

GLOBAL_TX = [
    ("hkHSI", "恒生指数", "asia"), ("hkHSCEI", "国企指数", "asia"), ("hkHSTECH", "恒生科技", "asia"),
    ("usDJI", "道琼斯", "us"), ("usIXIC", "纳斯达克", "us"), ("usINX", "标普500", "us"),
    ("hf_GC", "COMEX黄金", "commodity"), ("hf_SI", "COMEX白银", "commodity"),
    ("hf_CAD", "LME铜", "commodity"), ("hf_OIL", "布伦特原油", "commodity"), ("hf_CL", "WTI原油", "commodity"),
]

def tencent_global():
    out = []
    meta = {c: (n, g) for c, n, g in GLOBAL_TX}
    try:
        r = S.get("https://qt.gtimg.cn/q=" + ",".join(c for c, _, _ in GLOBAL_TX), timeout=15)
        r.encoding = "gbk"
        for line in r.text.strip().split(";"):
            m = re.search(r'v_([A-Za-z0-9_]+)="([^"]*)"', line)
            if not m or m.group(1) not in meta or not m.group(2):
                continue
            key, body = m.group(1), m.group(2)
            name, group = meta[key]
            try:
                if key.startswith("hf_"):
                    a = body.split(",")
                    price, pct = float(a[0]), float(a[1])
                else:
                    a = body.split("~")
                    price, pct = float(a[3]), float(a[32])
            except Exception:
                continue
            out.append({"name": name, "price": price, "pct": round(pct, 2), "group": group})
    except Exception:
        pass
    return out

def sina_global():
    """新浪全球指数/汇率：日经225、英国富时100、美元指数、离岸人民币。"""
    idx = {"b_NKY": ("日经225", "asia"), "int_ftse": ("英国富时100", "eu"),
           "DINIW": ("美元指数", "fx"), "fx_susdcnh": ("离岸人民币", "fx")}
    out = []
    try:
        r = S.get("https://hq.sinajs.cn/list=" + ",".join(idx),
                  headers={"Referer": "https://finance.sina.com.cn/"}, timeout=15)
        r.encoding = "gbk"
        for line in r.text.strip().split(";"):
            m = re.search(r'var hq_str_([A-Za-z0-9_]+)="(.*?)"', line)
            if not m or m.group(1) not in idx or not m.group(2):
                continue
            code, body = m.group(1), m.group(2)
            name, group = idx[code]
            a = body.split(",")
            try:
                if code in ("b_NKY", "int_ftse") and len(a) >= 4:
                    price, pct = float(a[1]), float(a[3])
                elif code in ("DINIW", "fx_susdcnh") and len(a) >= 9:
                    price, prev = float(a[8]), float(a[5])
                    pct = (price / prev - 1) * 100 if prev else None
                else:
                    continue
            except Exception:
                continue
            out.append({"name": name, "price": price,
                        "pct": round(pct, 2) if pct is not None else None, "group": group})
    except Exception:
        pass
    return out

def build_limit_dist(zt_pool):
    """涨停分布：行业 Top8 / 首封时间 / 连板高度 / 涨跌幅制度。"""
    industries = Counter()
    buckets = {"竞价/秒板": 0, "早盘": 0, "上午": 0, "午后": 0, "尾盘": 0, "未知": 0}
    boards = Counter()
    limits = Counter()
    for p in zt_pool:
        ind = re.sub(r"[ⅡⅢⅣIV]+$", "", (p.get("hybk") or "其他").strip()) or "其他"
        industries[ind] += 1
        code = str(p.get("c") or "")
        name = p.get("n") or ""
        try:
            fbt = int(p.get("fbt") or 0)
        except Exception:
            fbt = 0
        if fbt <= 0:
            buckets["未知"] += 1
        else:
            hm = (fbt // 10000) * 60 + (fbt // 100) % 100
            if hm <= 9 * 60 + 30:
                buckets["竞价/秒板"] += 1
            elif hm <= 10 * 60 + 30:
                buckets["早盘"] += 1
            elif hm <= 11 * 60 + 30:
                buckets["上午"] += 1
            elif hm <= 14 * 60:
                buckets["午后"] += 1
            else:
                buckets["尾盘"] += 1
        try:
            lbc = int(p.get("lbc") or 1)
        except Exception:
            lbc = 1
        boards["6板+" if lbc >= 6 else f"{lbc}板"] += 1
        if "ST" in name:
            limits["5%"] += 1
        elif code.startswith(("30", "688")):
            limits["20%"] += 1
        elif code.startswith(("8", "4")):
            limits["30%"] += 1
        else:
            limits["10%"] += 1
    def pack(c):
        return [{"name": k, "count": v} for k, v in c.items() if v]
    bkeys = sorted((k for k in buckets if buckets[k]),
                   key=lambda k: (["竞价/秒板", "早盘", "上午", "午后", "尾盘", "未知"].index(k)))
    return {"by_industry": [{"name": k, "count": v} for k, v in industries.most_common(8)],
            "by_time": [{"name": k, "count": buckets[k]} for k in bkeys],
            "by_boards": sorted(pack(boards), key=lambda x: (x["name"] == "6板+", x["name"]), reverse=True),
            "by_limit": sorted(pack(limits), key=lambda x: -x["count"])}

POSTCLOSE_HOT = ("A股", "沪指", "两市", "涨停", "跌停", "板块", "券商", "基金", "IPO",
                 "减持", "回购", "业绩", "订单", "中标", "涨价", "提价", "政策", "央行", "证监会",
                 "国务院", "美联储", "降息", "加息", "关税", "出口", "半导体", "芯片", "AI",
                 "算力", "机器人", "新能源", "锂", "光伏", "储能", "医药", "军工", "地产", "黄金", "原油")

def build_postclose(auto_news_all, announcements):
    """盘后热点：15:00 后的快讯 + 重点公告，按重要性×时间排序。"""
    ev = []
    for n in auto_news_all:
        t = (n.get("time") or "")[:5]
        if t and t >= "15:00":
            title = n.get("title") or ""
            score = (n.get("w") or 1) + (2 if any(k in title for k in POSTCLOSE_HOT) else 0)
            ev.append({"kind": "快讯", "time": t, "title": title,
                       "src": n.get("src") or "东方财富", "tag": n.get("tag") or "市场",
                       "effect": n.get("effect") or "", "_s": score})
    for a in announcements:
        t = (a.get("time") or "")[:5]
        if t and t >= "15:00" and (a.get("w") or 0) >= 3:
            ev.append({"kind": "公告", "time": t,
                       "title": f'{a.get("name")}：{a.get("title")}',
                       "src": "巨潮资讯", "tag": a.get("tag") or "公告",
                       "effect": a.get("cat") or "", "_s": (a.get("w") or 3) + 1})
    seen, uniq = set(), []
    for x in ev:
        k = x["title"]
        if k and k not in seen:
            seen.add(k)
            uniq.append(x)
    uniq.sort(key=lambda x: x["time"], reverse=True)
    uniq.sort(key=lambda x: -x["_s"])
    for x in uniq:
        x.pop("_s", None)
    return {"events": uniq[:12], "count": len(uniq),
            "note": "15:00 后快讯与重点公告，按重要性排序（生成时快照）" if uniq else
                    "未采集到 15:00 后快讯/公告（消息源覆盖有限，可在 news/YYYY-MM-DD.json 补充）"}

def compute_regime(indices, breadth, amount_x20, followthrough):
    if not indices:
        return None
    ix = indices[0]
    ma20 = ix.get("ma20") or ix["close"]
    ma60 = ix.get("ma60") or ma20
    score, factors = 0.0, []
    if ix["close"] >= ma20: score += 1; factors.append("站上MA20")
    else: factors.append("失守MA20")
    if ix["close"] >= ma60: score += 1; factors.append("站上MA60")
    else: factors.append("失守MA60")
    if amount_x20 and amount_x20 >= 1.05: score += 0.5; factors.append("量能放大")
    elif amount_x20 and amount_x20 < 0.85: score -= 0.5; factors.append("缩量")
    up, dn = breadth.get("up") or 0, breadth.get("down") or 0
    if dn and up / dn >= 1.5: score += 0.5; factors.append("涨多跌少")
    elif dn and up / dn <= 0.7: score -= 0.5; factors.append("跌多涨少")
    zt, dt = breadth.get("zt"), breadth.get("dt")
    if zt is not None and dt is not None and zt >= 3 * (dt + 1): score += 0.5; factors.append("涨停占优")
    if followthrough and followthrough.get("promotion_rate") is not None:
        if followthrough["promotion_rate"] >= 35: score += 0.5; factors.append("晋级率强")
        elif followthrough["promotion_rate"] < 20: score -= 0.5; factors.append("晋级率弱")
    if score >= 2.8: label = "进攻"
    elif score >= 1.8: label = "震荡偏强"
    elif score >= 0.8: label = "震荡"
    elif score >= 0: label = "震荡偏弱"
    else: label = "防守/退潮"
    return {"label": label, "score": round(score, 1), "factors": factors}

def em_margin(end_date=None):
    """融资融券历史汇总。返回当日快照 + 近 90 个交易日融资余额序列（T+1 口径）。"""
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPTA_RZRQ_LSHJ", "columns": "ALL", "pageNumber": "1",
         "pageSize": "160", "sortColumns": "DIM_DATE", "sortTypes": "-1",
         "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if end_date:
        rows = [x for x in rows if str(x.get("DIM_DATE"))[:10] <= end_date]
    if not rows:
        return None
    r = rows[0]
    hist = [{"date": str(x.get("DIM_DATE"))[:10], "rzye": num(x.get("RZYE")),
             "rzjme": num(x.get("RZJME"))} for x in reversed(rows[:90])]
    return {"date": str(r.get("DIM_DATE"))[:10], "rzye": num(r.get("RZYE")),
            "rzjme": num(r.get("RZJME")), "zdf": num(r.get("ZDF")),
            "rqye": num(r.get("RQYE")), "hist": hist}

def em_lhb(date):
    u = "https://datacenter-web.eastmoney.com/api/data/v1/get"
    p = {"reportName": "RPT_BILLBOARD_DAILYDETAILS", "columns": "ALL",
         "filter": f"(TRADE_DATE='{date}')", "pageNumber": "1", "pageSize": "300",
         "sortColumns": "TOTAL_NET", "sortTypes": "-1", "source": "WEB", "client": "WEB"}
    try:
        d = get_json(u, p, timeout=20)
        rows = (d.get("result") or {}).get("data") or []
    except Exception:
        return None
    if not rows:
        return None
    net = sum(num(x.get("TOTAL_NET")) for x in rows)
    top = [{"name": x.get("SECURITY_NAME_ABBR"), "code": x.get("SECURITY_CODE"),
            "net": num(x.get("TOTAL_NET")), "pct": num(x.get("CHANGE_RATE"))} for x in rows[:6]]
    return {"count": len(rows), "total_net": net, "top": top}

def limit_pct(code, name):
    if "ST" in (name or ""):
        if code.startswith(("30", "688")):
            return 0.198
        if code.startswith(("8", "4")):
            return 0.298
        return 0.049
    if code.startswith(("30", "688")):
        return 0.198
    if code.startswith(("8", "4")):
        return 0.298
    return 0.098

def pct_change(series, i):
    if i <= 0 or i >= len(series):
        return 0.0
    prev = series[i - 1]["close"]
    return (series[i]["close"] / prev - 1) * 100 if prev else 0.0

def find_row(series, date):
    for i, r in enumerate(series):
        if r["date"] == date:
            return i
    return None

def spark(series, n=20):
    return [round(x["close"], 3) for x in series[-n:]]

def build_followthrough(date, market_rows, index_hist):
    """昨日涨停股今日表现（仅最新日，需全市场快照）"""
    s = index_hist.get("1.000001", [])
    idx = find_row(s, date)
    if not market_rows or idx is None or idx == 0:
        return None
    prev_date = s[idx - 1]["date"]
    prev = em_pool("getTopicZTPool", prev_date)
    if not prev:
        return None
    tmap = {x.get("f12"): num(x.get("f3")) for x in market_rows}
    rows = []
    for p in prev:
        c = p.get("c"); n = p.get("n") or ""
        ret = tmap.get(c)
        if ret is None:
            continue
        lp = limit_pct(c, n)
        rows.append({"code": c, "name": n, "boards": p.get("lbc") or 1,
                     "ret": round(ret, 2), "promoted": ret >= lp * 100 - 0.3,
                     "industry": p.get("hybk")})
    if not rows:
        return None
    avg = sum(x["ret"] for x in rows) / len(rows)
    promoted = sum(1 for x in rows if x["promoted"])
    positive = sum(1 for x in rows if x["ret"] > 0)
    groups = []
    for key, label in [(1, "首板"), (2, "2板"), (3, "3板+")]:
        g = [x for x in rows if (x["boards"] == key if key < 3 else x["boards"] >= 3)]
        if g:
            groups.append({"label": label, "n": len(g),
                           "avg": round(sum(x["ret"] for x in g) / len(g), 2),
                           "promo": round(sum(1 for x in g if x["promoted"]) / len(g) * 100, 1)})
    rows.sort(key=lambda x: x["ret"], reverse=True)
    return {"prev_date": prev_date, "count": len(rows), "promoted": promoted,
            "promotion_rate": round(promoted / len(rows) * 100, 1),
            "avg_ret": round(avg, 2), "positive_rate": round(positive / len(rows) * 100, 1),
            "groups": groups, "top": rows[:6], "bottom": rows[-4:]}

def build_date(date, boards, board_hist, index_hist, core_hist, latest_date, market_rows, is_latest, pool, index_sample_hist=None, index_codes=None):
    # 指数
    indices = []
    amount_series = []
    for secid, name, tcode in INDEXES:
        s = index_hist.get(secid, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        row = s[idx]
        ret = pct_change(s, idx)
        prev = s[idx - 1]["close"] if idx > 0 else row["close"]
        amp = (row["high"] - row["low"]) / prev * 100 if prev else 0
        indices.append({
            "name": name, "code": secid, "close": round(row["close"], 2),
            "open": round(row["open"], 2), "high": round(row["high"], 2), "low": round(row["low"], 2),
            "ret": round(ret, 2), "amp": round(amp, 2),
            "amount": row.get("amount") or 0,
            "hist": [round(x["close"], 2) for x in s[max(0, idx - 59):idx + 1]],
            "hist_dates": [x["date"] for x in s[max(0, idx - 59):idx + 1]],
            "amount_hist": [round(x.get("amount") or 0, 0) for x in s[max(0, idx - 19):idx + 1]],
            "ma20": round(sum(x["close"] for x in s[max(0, idx - 19):idx + 1]) / len(s[max(0, idx - 19):idx + 1]), 2),
            "ma60": round(sum(x["close"] for x in s[max(0, idx - 59):idx + 1]) / len(s[max(0, idx - 59):idx + 1]), 2),
            "drawdown": round((row["close"] / max(x["close"] for x in s[max(0, idx - 159):idx + 1]) - 1) * 100, 1),
        })
        if secid in ("1.000001", "0.399001", "0.899050"):
            amount_series.append({"secid": secid, "amt": row.get("amount") or 0})
    total_amount = sum(x["amt"] for x in amount_series)
    # 成交额序列：沪深京指数按日汇总（近120个交易日），并保留上证当日涨跌用于柱色
    daily_amt = {}
    sh_ret = {}
    for secid, name, tcode in INDEXES:
        if secid not in ("1.000001", "0.399001", "0.899050"):
            continue
        s = index_hist.get(secid, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        for i in range(max(0, idx - 119), idx + 1):
            x = s[i]
            daily_amt[x["date"]] = daily_amt.get(x["date"], 0) + (x.get("amount") or 0)
            if secid == "1.000001":
                prev_c = s[i - 1]["close"] if i > 0 else x["close"]
                sh_ret[x["date"]] = round((x["close"] / prev_c - 1) * 100, 2) if prev_c else None
    trend_dates = sorted(daily_amt)
    amount_trend = [{"date": d, "amount": round(daily_amt[d], 0), "ret": sh_ret.get(d)} for d in trend_dates]
    # 20日均额：取最近20个交易日（不是成交额最大的20天）
    amt20 = [daily_amt[d] for d in trend_dates[-20:]]
    den20 = (sum(amt20) / len(amt20)) if amt20 else 0
    amount_x20 = round(total_amount / den20, 2) if den20 else None
    # 成交额120日分位（上证）
    amount_pct = None
    try:
        ss = index_hist.get("1.000001", [])
        ii = find_row(ss, date)
        if ii is not None:
            vals = sorted([x.get("amount") or 0 for x in ss[max(0, ii - 119):ii + 1]])
            cur = ss[ii].get("amount") or 0
            amount_pct = round(sum(1 for v in vals if v <= cur) / len(vals) * 100, 1) if vals else None
    except Exception:
        pass

    # 板块（80个主要行业）
    sectors = []
    for b in boards:
        code = b.get("f12"); name = re.sub(r"[ⅡⅢⅣIV]+$", "", b.get("f14") or "")
        s = board_hist.get(code, [])
        idx = find_row(s, date) if s else None
        if idx is None:
            # K线缺失兜底：板块快照仍有当日涨跌幅时保留该板块（5/20日留空），避免整页板块缺失
            if is_latest and b.get("f3") is not None:
                sectors.append({
                    "name": name, "code": code, "ret": round(num(b.get("f3")), 2),
                    "ret5": None, "ret20": None,
                    "pe": None,
                    "flow": num(b.get("f62")),
                    "zt": num(b.get("f104")),
                    "leader": b.get("f128"),
                    "leader_pct": num(b.get("f136")),
                    "mcap": num(b.get("f20")),
                })
            continue
        ret = pct_change(s, idx)
        i5 = max(0, idx - 5); i20 = max(0, idx - 20)
        ret5 = (s[idx]["close"] / s[i5]["close"] - 1) * 100 if s[i5]["close"] else 0
        ret20 = (s[idx]["close"] / s[i20]["close"] - 1) * 100 if s[i20]["close"] else 0
        sectors.append({
            "name": name, "code": code, "ret": round(ret, 2), "ret5": round(ret5, 2), "ret20": round(ret20, 2),
            "pe": (num(b.get("f9")) if is_latest else None),
            "flow": (num(b.get("f62")) if is_latest else None),
            "zt": (num(b.get("f104")) if is_latest else None),
            "leader": b.get("f128") if is_latest else None,
            "leader_pct": (num(b.get("f136")) if is_latest else None),
            "mcap": num(b.get("f20")),
        })
    sectors.sort(key=lambda x: x["ret"], reverse=True)
    sector_alias = {}
    dedup, seen = [], set()
    for x in sectors:
        key = re.sub(r"[ⅡⅢⅣIV]+$", "", x["name"] or "")
        if key in seen:
            sector_alias.setdefault(key, []).append(x["code"])
            continue
        seen.add(key); dedup.append(x)
        sector_alias.setdefault(key, []).insert(0, x["code"])
    sectors = dedup
    for x in sectors:
        x["alias_codes"] = sector_alias[x["name"]]
    sector_codes = {v: k for k, vs in sector_alias.items() for v in vs}

    # 跟踪池（持仓 + 关注 + 近期分析）
    announcements = em_announcements(date)
    auto_news_all = em_news_all(date)
    auto_news = auto_news_all[:10]
    market_map = {x.get("f12"): x for x in market_rows} if is_latest else {}
    quotes = tencent_batch_quotes([str(x.get("code")) for x in pool]) if is_latest else {}
    stocks = []
    for item in pool:
        code = item.get("code"); name = item.get("name")
        s = core_hist.get(code, [])
        idx = find_row(s, date)
        if idx is None or not name:
            continue
        ret = pct_change(s, idx)
        row = s[idx]
        closes = [x["close"] for x in s[:idx + 1]]
        def ma(n):
            seg = closes[-n:] if len(closes) >= n else closes
            return sum(seg) / len(seg) if seg else row["close"]
        m20 = ma(20); m60 = ma(60)
        ret5 = (row["close"] / s[idx - 5]["close"] - 1) * 100 if idx >= 5 else 0
        ret20 = (row["close"] / s[idx - 20]["close"] - 1) * 100 if idx >= 20 else 0
        v5 = sum(x["vol"] for x in s[max(0, idx - 5):idx]) / max(len(s[max(0, idx - 5):idx]), 1)
        vol_ratio = row["vol"] / v5 if v5 else 0
        x = market_map.get(code, {})
        q = quotes.get(code, {})
        if isinstance(x.get("f2"), (int, float)):
            pe = opt_num(x.get("f9")); turnover = opt_num(x.get("f8"))
            amount = opt_num(x.get("f6")); mcap = num(x.get("f20"))
            vol_ratio = opt_num(x.get("f10")) or vol_ratio
        else:
            pe = q.get("pe"); turnover = q.get("turnover")
            amount = q.get("amount") or row.get("amount")
            mcap = q.get("mcap")
            if turnover is None and amount and q.get("float_cap"):
                turnover = round(amount / q["float_cap"] * 100, 2)
            vol_ratio = q.get("vol_ratio") or vol_ratio
        industry = x.get("f100") if x else item.get("sector")
        if is_latest and (not q.get("price")) and not isinstance(x.get("f2"), (int, float)):
            status = "停牌"
        elif ret >= 5 and row["close"] >= m20:
            status = "强势"
        elif ret >= 5:
            status = "超跌反弹"
        elif row["close"] >= m20 and ret5 > 3:
            status = "强势"
        elif row["close"] < m20 and ret5 < -3:
            status = "走弱"
        elif vol_ratio >= 1.5 and row["close"] > m20:
            status = "放量突破"
        elif row["close"] < m20:
            status = "跌破MA20"
        else:
            status = "震荡"
        cost = item.get("cost")
        pnl = ((row["close"] / float(cost) - 1) * 100) if cost else None
        events = [a.get("title") for a in announcements if a.get("code") == code][:2]
        events += [n.get("title") for n in auto_news if name in (n.get("title") or "")][:1]
        stocks.append({
            "code": code, "name": name, "close": round(row["close"], 2),
            "ret": round(ret, 2), "ret5": round(ret5, 2), "ret20": round(ret20, 2),
            "ma20": round(m20, 2), "ma60": round(m60, 2),
            "above_ma20": row["close"] >= m20,
            "vol_ratio": round(vol_ratio, 2), "turnover": turnover, "pe": pe,
            "amount": amount, "mcap": mcap, "industry": industry,
            "group": item.get("group", "观察"), "sector": item.get("sector", ""),
            "cost": cost, "pnl": round(pnl, 2) if pnl is not None else None, "status": status,
            "events": list(dict.fromkeys([e for e in events if e])),
            "spark": spark(s, 20), "role": item.get("group", "观察"),
        })
    stocks.sort(key=lambda x: x["ret"], reverse=True)

    # 涨停/跌停/炸板池（东财，支持历史日期）
    zt_pool = em_pool("getTopicZTPool", date)
    dt_pool = em_pool("getTopicDTPool", date)
    zb_pool = em_pool("getTopicZBPool", date)
    zt_n, dt_n, zb_n = len(zt_pool), len(dt_pool), len(zb_pool)
    if not is_latest and dt_n == 0:
        dt_n = None  # 历史跌停池接口不稳定，避免误报0

    limit_list = []
    for p in sorted(zt_pool, key=lambda x: num(x.get("amount")), reverse=True)[:15]:
        limit_list.append({"name": p.get("n"), "code": p.get("c"),
                           "pct": round(num(p.get("zdp")), 2),
                           "amount": num(p.get("amount")),
                           "boards": p.get("lbc") or 1,
                           "industry": p.get("hybk")})
    max_board = max([(p.get("lbc") or 1) for p in zt_pool], default=0)
    # max_board 直接采信涨停池；不再因只有1只高标而置空

    # 广度与情绪
    if is_latest and market_rows:
        up = sum(1 for x in market_rows if num(x.get("f3")) > 0)
        down = sum(1 for x in market_rows if num(x.get("f3")) < 0)
        flat = len(market_rows) - up - down
        breadth = {
            "up": up, "down": down, "flat": flat,
            "ratio": round(up / max(down, 1), 2),
            "zt": zt_n, "dt": dt_n, "zb": zb_n,
            "zb_rate": round(zb_n / max(zt_n + zb_n, 1) * 100, 1),
            "seal_rate": round(zt_n / max(zt_n + zb_n, 1) * 100, 1),
            "max_board": max_board,
            "limit_list": limit_list,
            "scope": "全市场",
        }
        # 主力净流入：优先东财个股超大单口径；新浪兜底无个股资金流(f62恒为0)时用同花顺行业板块净流入加总
        if any(num(x.get("f62")) != 0 for x in market_rows):
            main_flow = sum(num(x.get("f62")) for x in market_rows)
            main_note = "主力净流入为东财个股超大单口径加总，属软件推算，非真实资金流。"
        else:
            ths_flow = sum(num(b.get("f62")) for b in boards) if SECTOR_SOURCE == "ths" else 0
            main_flow = round(ths_flow, 2) if ths_flow else None
            main_note = ("主力净流入为同花顺行业板块净流入加总（新浪全市场兜底，无个股超大单口径），属软件推算，非真实资金流。"
                         if main_flow is not None else "今日无可用资金流口径（东财接口被拦截、新浪无个股资金字段），不展示主力净流入。")
        # 全市场成交额（元）
        # 全市场成交额仅作校验，不替换指数口径总额（避免口径混用）
        # 涨跌幅榜
        valid = [x for x in market_rows if "ST" not in (x.get("f14") or "") and num(x.get("f3")) < 30]
        valid.sort(key=lambda x: num(x.get("f3")), reverse=True)
        movers = [{"name": x.get("f14"), "code": x.get("f12"), "ret": round(num(x.get("f3")), 2),
                   "amount": num(x.get("f6")), "price": num(x.get("f2"))} for x in valid[:12]]
        losers = [{"name": x.get("f14"), "code": x.get("f12"), "ret": round(num(x.get("f3")), 2),
                   "amount": num(x.get("f6")), "price": num(x.get("f2"))} for x in valid[-12:]]
        capital = {"main_flow": main_flow, "north_note": "北向资金自2024-08-19起不再披露日度净买卖，本报告不提供净流入。",
                   "main_note": main_note}
    else:
        up = sum(1 for x in stocks if x["ret"] > 0)
        down = sum(1 for x in stocks if x["ret"] < 0)
        flat = len(stocks) - up - down
        breadth = {"up": up, "down": down, "flat": flat, "ratio": round(up / max(down, 1), 2),
                   "zt": zt_n, "dt": dt_n, "zb": zb_n,
                   "zb_rate": round(zb_n / max(zt_n + zb_n, 1) * 100, 1),
                   "seal_rate": round(zt_n / max(zt_n + zb_n, 1) * 100, 1),
                   "max_board": max_board, "limit_list": limit_list,
                   "scope": "核心池涨跌（历史日无全市场广度）；涨停/跌停/炸板为全市场"}
        movers = [{"name": x["name"], "code": x["code"], "ret": x["ret"], "amount": 0, "price": x["close"]} for x in stocks[:6]]
        losers = [{"name": x["name"], "code": x["code"], "ret": x["ret"], "amount": 0, "price": x["close"]} for x in stocks[-6:]]
        main_flow = None
        capital = {"main_flow": None, "north_note": "北向资金自2024-08-19起不再披露日度净买卖。",
                   "main_note": "历史日未采集全市场主力净流入。"}

    # 成交额变化（同一指数口径的上一交易日）
    prev_dates = [d for d in sorted(daily_amt.keys()) if d < date]
    prev_total = daily_amt[prev_dates[-1]] if prev_dates else 0
    amount_delta = (total_amount - prev_total) if prev_total else None

    summary = ""
    if indices and sectors:
        summary = f"{indices[0]['name']} {indices[0]['ret']:+.2f}%，成交{total_amount/1e8:.0f}亿，涨跌比{breadth['up']}/{breadth['down']}；领涨{sectors[0]['name']}，领跌{sectors[-1]['name']}。"
    ft = build_followthrough(date, market_rows, index_hist) if is_latest else None
    regime = compute_regime(indices, breadth, amount_x20, ft)
    # 涨停梯队分组
    groups = {}
    for p in zt_pool:
        b = min(int(p.get("lbc") or 1), 6)
        g = groups.setdefault(b, {"boards": b, "count": 0, "names": []})
        g["count"] += 1
        if len(g["names"]) < 8:
            g["names"].append(p.get("n"))
    limit_groups = [groups[k] for k in sorted(groups, reverse=True)]
    limit_dist = build_limit_dist(zt_pool)
    # 全球市场分组（腾讯 + 新浪）
    g_flat = (tencent_global() + sina_global()) if is_latest else None
    g_groups = None
    if g_flat:
        g_groups = {"asia": [], "eu": [], "us": [], "commodity": [], "fx": []}
        for x in g_flat:
            g_groups.setdefault(x.get("group") or "other", []).append(x)
    # 本轮调整：2026-06-01 以来主要宽基指数高点回撤（自动计算；定性部分由 correction/YYYY-MM-DD.json 补充）
    corr_auto = []
    for secid, name, tcode in INDEXES:
        s = index_hist.get(secid, [])
        idx = find_row(s, date)
        if idx is None:
            continue
        win = [x for x in s[:idx + 1] if x["date"] >= "2026-06-01"]
        if len(win) < 10:
            continue
        hi = max(win, key=lambda x: x["close"])
        lo = min(win[win.index(hi):], key=lambda x: x["close"])
        corr_auto.append({
            "name": name, "code": secid,
            "high": round(hi["close"], 2), "high_date": hi["date"],
            "close": round(s[idx]["close"], 2),
            "dd_pct": round((s[idx]["close"] / hi["close"] - 1) * 100, 1),
            "max_dd_pct": round((lo["close"] / hi["close"] - 1) * 100, 1),
            "low": round(lo["close"], 2), "low_date": lo["date"],
            "days_from_high": idx - s.index(hi),
        })
    return {
        "date": date,
        "data_version": DATA_VERSION,
        "summary": summary,
        "indices": indices,
        "total_amount": total_amount,
        "total_amount_scope": "沪深京指数成交额加总（含基金/ETF）",
        "amount_by_index": {x["secid"]: x["amt"] for x in amount_series},
        "amount_trend": amount_trend,
        "amount_trend_scope": "沪深京指数成交额加总（含基金/ETF）",
        "amount_delta": amount_delta,
        "amount_x20": round(amount_x20, 2) if amount_x20 else None,
        "amount_percentile": amount_pct,
        "breadth": breadth,
        "sectors": {"top": sectors[:10], "bottom": sectors[-10:], "all": sectors,
                    "alias": sector_alias, "code2name": sector_codes,
                    "source": SECTOR_SOURCE},
        "stocks": stocks,
        "movers": movers,
        "losers": losers,
        "capital": capital,
        "followthrough": ft,
        "limit_groups": limit_groups,
        "limit_dist": limit_dist,
        "correction_auto": corr_auto,
        "regime": regime,
        "global": g_flat,
        "global_groups": g_groups,
        "postclose": build_postclose(auto_news_all, announcements),
        "lhb": em_lhb(date),
        "lhb_seats": em_lhb_seats(date),
        "margin": em_margin(date),
        "announcements": announcements,
        "new_highs": ths_new_highs() if is_latest else None,
        "hot_rank": em_hot_rank(date) if is_latest else None,
        "auto_news": auto_news,
        "index_pe": index_pe() if is_latest else None,
        "pe_stats": csindex_pe_stats("000300", date),
        "macro": macro_pmi(date),
        "index_breadth": (lambda ib: ib if ib and (ib["up"] + ib["down"]) > 0 else sample_breadth(date, index_sample_hist or {}))(index_breadth_quotes(index_codes or [])) if is_latest else sample_breadth(date, index_sample_hist or {}),
        "lhb_inst": em_lhb_inst(date),
        "is_latest": is_latest,
    }

def predict(data):
    """规则增强版预测（v3）：关键位取“最近”而非最远，含三情景剧本、条件化行动清单与明日关注。"""
    ind = next((x for x in data["indices"] if x["code"] == "1.000001"), data["indices"][0] if data["indices"] else None)
    if not ind:
        return None
    s = None
    # 用上证历史推 MA/动量
    for secid, name, tcode in INDEXES:
        if name == "上证指数":
            s = INDEX_SERIES.get(secid, [])
            break
    idx = find_row(s, data["date"]) if s else None
    if idx is None:
        return None

    def clamp(v, a, b):
        return max(a, min(b, v))

    closes = [x["close"] for x in s[max(0, idx - 20):idx + 1]]
    closes60 = [x["close"] for x in s[max(0, idx - 59):idx + 1]]
    ma20 = sum(closes) / len(closes)
    ma60 = sum(closes60) / len(closes60)
    mom5 = (closes[-1] / closes[-6] - 1) if len(closes) >= 6 else 0
    highs = [x["high"] for x in s[max(0, idx - 19):idx + 1]]
    lows = [x["low"] for x in s[max(0, idx - 19):idx + 1]]
    atr = sum(h - l for h, l in zip(highs[-14:], lows[-14:])) / max(len(highs[-14:]), 1)
    c = closes[-1]
    b = data.get("breadth") or {}
    up_n, dn_n = b.get("up") or 0, b.get("down") or 0
    br = up_n / max(dn_n, 1)
    zt, dt, zb = b.get("zt"), b.get("dt"), b.get("zb")
    zbr = b.get("zb_rate") or 0
    promo = (data.get("followthrough") or {}).get("promotion_rate")
    amt_pct = data.get("amount_percentile")
    amt_x20 = data.get("amount_x20")
    mg_zdf = (data.get("margin") or {}).get("zdf")
    secs = data.get("sectors", {}).get("all") or []
    pos5 = sum(1 for x in secs if (x.get("ret5") or 0) > 0) / max(len(secs), 1) * 100
    g = data.get("global") or []
    gvals = [x.get("pct") for x in g if x.get("name") in ("恒生指数", "道琼斯", "纳斯达克", "标普500") and x.get("pct") is not None]
    gavg = sum(gvals) / len(gvals) if gvals else 0
    policy_n = sum(1 for n in (data.get("auto_news") or []) if n.get("tag") == "政策")
    try:
        nf = OUT / "news" / f"{data.get('date')}.json"
        if nf.exists():
            policy_n += sum(1 for n in json.loads(nf.read_text(encoding="utf-8")) if n.get("tag") == "政策")
    except Exception:
        pass
    regime_label = (data.get("regime") or {}).get("label")

    # 方向打分：趋势/动量/广度/晋级率/量能/两融/外盘/行业广度/政策
    score = 0.0
    score += 0.55 * clamp(((c / ma20 - 1) * 100) / 1.5, -2, 2)
    score += 0.35 * clamp(((c / ma60 - 1) * 100) / 3.0, -2, 2)
    score += 0.30 * clamp((mom5 * 100) / 2.5, -2, 2)
    score += 0.25 * clamp((br - 1) / 1.2, -2, 2)
    score += 0.25 * clamp((promo - 30) / 15, -2, 2) if promo is not None else 0
    score += 0.20 * clamp(((amt_pct if amt_pct is not None else 50) - 50) / 25, -2, 2)
    score += 0.15 * clamp((mg_zdf or 0) / 2.0, -2, 2)
    score += 0.15 * clamp(gavg / 1.2, -2, 2)
    score += 0.15 * clamp((pos5 - 50) / 25, -2, 2)
    if zbr and zbr > 35:
        score -= 0.25
    if zt is not None and dt is not None and zt >= 3 * (dt + 1):
        score += 0.20
    score += {"进攻": 0.40, "震荡偏强": 0.20, "震荡": 0.0, "震荡偏弱": -0.20, "防守/退潮": -0.40}.get(regime_label, 0)
    if policy_n >= 2:
        score += 0.10
    score = clamp(score, -2.5, 2.5)

    up_p = clamp(0.32 + 0.11 * score, 0.10, 0.68)
    dn_p = clamp(0.30 - 0.09 * score, 0.08, 0.62)
    fl_p = max(0.12, 1 - up_p - dn_p)
    tot = up_p + dn_p + fl_p
    probs = {"up": round(up_p / tot, 2), "down": round(dn_p / tot, 2)}
    probs["flat"] = round(1 - probs["up"] - probs["down"], 2)
    direction = max(probs, key=probs.get)
    # 平局/接近平局时偏向“震荡”，避免 37% vs 37% 却写“偏多”的误导
    if direction != "flat" and probs["flat"] >= probs[direction] - 0.015:
        probs["flat"] = round(probs["flat"] + 0.02, 2)
        probs[direction] = round(probs[direction] - 0.02, 2)
        direction = "flat"
    # 校准置信度：按信号强度给 0.50–0.80，而非直接用三分类最大概率（单日方向本就偏均衡）
    conf = round(clamp(0.50 + 0.13 * abs(score), 0.50, 0.80), 2)

    # 关键位：取最近的上/下沿（MA20/MA60/10日高低/20日高低），支撑压力不再给到很远的位置
    low10, high10 = min(lows[-10:]), max(highs[-10:])
    low20, high20 = min(lows), max(highs)
    level_defs = [("MA20", ma20), ("MA60", ma60), ("10日低", low10), ("10日高", high10),
                  ("20日低", low20), ("20日高", high20)]
    below = sorted([(lbl, v) for lbl, v in level_defs if v < c * 0.999], key=lambda t: -t[1])
    above = sorted([(lbl, v) for lbl, v in level_defs if v > c * 1.001], key=lambda t: t[1])
    support, support_basis = (round(below[0][1]), below[0][0]) if below else (round(c - atr), "ATR下沿")
    resistance, resistance_basis = (round(above[0][1]), above[0][0]) if above else (round(c + atr), "ATR上沿")
    lo = round(min(support, c - 0.6 * atr))
    hi = round(max(resistance, c + 0.6 * atr))
    levels, seen_px = [], set()
    for lbl, v in level_defs:
        p = round(v)
        if p in seen_px:
            continue
        seen_px.add(p)
        levels.append({"price": p, "label": lbl, "type": "支撑" if v < c else "压力",
                       "dist": round((v / c - 1) * 100, 2)})
    levels.sort(key=lambda x: -x["price"])

    # 板块：5日动量为主、当日为辅；看空看20日+5日双弱
    def comp(x):
        return 0.55 * (x.get("ret5") or 0) + 0.45 * (x.get("ret") or 0)
    bull_pool = sorted([x for x in secs if (x.get("ret5") or 0) > 0 or (x.get("ret") or 0) > 0],
                       key=comp, reverse=True)[:4]
    bear_pool = sorted(secs, key=lambda x: 0.5 * (x.get("ret20") or 0) + 0.5 * (x.get("ret5") or 0))[:4]
    bull = [x["name"] for x in bull_pool] or [x["name"] for x in sorted(secs, key=comp, reverse=True)[:2]]
    bear = [x["name"] for x in bear_pool] or [x["name"] for x in sorted(secs, key=comp)[:2]]
    grow_kw = ("半导体", "电子", "计算机", "通信", "软件", "传媒", "游戏", "军工", "电力设备",
               "光伏", "电池", "机器人", "AI", "算力", "互联网", "消费电子")
    def_kw = ("银行", "保险", "公用事业", "煤炭", "石油", "燃气", "食品饮料", "白酒", "农牧",
              "交运", "钢铁", "房地产", "建筑")
    cyc_kw = ("金属", "煤炭", "石油", "油气", "化工", "钢铁", "有色", "稀土", "建材", "电力", "燃气", "航运")
    top10 = secs[:10]
    grow_n = sum(1 for x in top10 if any(k in (x.get("name") or "") for k in grow_kw))
    def_n = sum(1 for x in top10 if any(k in (x.get("name") or "") for k in def_kw))
    cyc_n = sum(1 for x in top10 if any(k in (x.get("name") or "") for k in cyc_kw))
    if cyc_n >= 4 and cyc_n >= grow_n:
        style, style_note = "周期/资源", f"涨幅前十中{cyc_n}个资源/周期方向（成长{grow_n}/防御{def_n}），资金做再通胀与供给逻辑"
    elif grow_n >= 4 and grow_n >= cyc_n:
        style, style_note = "成长", f"涨幅前十中{grow_n}个成长方向（周期{cyc_n}/防御{def_n}），主线偏科技成长"
    elif def_n >= 3 and def_n >= grow_n:
        style, style_note = "防御", f"涨幅前十中{def_n}个防御/权重方向（成长{grow_n}/周期{cyc_n}），资金偏防守"
    else:
        style, style_note = "均衡", f"成长{grow_n}/周期{cyc_n}/防御{def_n}均在榜，轮动较快"
    bull5 = (bull_pool[0].get("ret5") if bull_pool else 0) or 0
    if style == "成长" and bull5 > 0:
        rotation = "成长主线延续，重点做高低切换：高位滞涨不追，低位同赛道补涨优先"
    elif style == "周期/资源":
        rotation = "资源/周期领涨，跟踪商品价格与供给扰动；若高位放量滞涨，切低位科技或红利防守"
    elif style == "防御":
        rotation = "防御/高股息占优，进攻仓位收敛；若量能与政策改善，再切低位成长修复"
    else:
        rotation = "轮动加快，采用「强势回踩 + 低位补涨」双线，不追单日涨幅榜首"

    # 个股：从跟踪池中挑“强势回踩/放量突破”与“破位走弱”，并给出条件
    st = data.get("stocks") or []
    strong = [x for x in st if x.get("status") in ("强势", "放量突破")
              and x.get("close", 0) >= x.get("ma20", 1e9) and (x.get("ret5") or 0) > 0]
    strong.sort(key=lambda x: (x.get("ret5") or 0) + 0.3 * (x.get("ret20") or 0), reverse=True)
    watch = [x["code"] for x in strong[:3]]
    if len(watch) < 2:
        for x in sorted(st, key=lambda y: (y.get("ret20") or 0), reverse=True):
            if x["code"] not in watch:
                watch.append(x["code"])
            if len(watch) >= 3:
                break
    weak = [x for x in st if (x.get("ret5") or 0) < 0 and x.get("close", 0) < x.get("ma20", 1e9)
            and x.get("status") in ("走弱", "跌破MA20")]
    weak.sort(key=lambda x: (x.get("ret5") or 0))
    avoid = [x["code"] for x in weak[:2]] or [x["code"] for x in sorted(st, key=lambda y: (y.get("ret5") or 0))[:2]]
    watch = [code for code in watch if code not in avoid][:3]
    name_of = {x["code"]: x["name"] for x in st}
    bull0, bull1 = (bull + ["—", "—"])[:2]
    bear0, bear1 = (bear + ["—", "—"])[:2]
    cash_txt = (data.get("market_strategy") or {}).get("cash") or "55%–70%"
    amt20 = 0
    try:
        tr = data.get("amount_trend") or []
        amt20 = sum(x["amount"] for x in tr[-20:]) / min(len(tr), 20) / 1e8
    except Exception:
        amt20 = 0
    amt_cur = (data.get("total_amount") or 0) / 1e8
    vol_thr = amt20 * 1.10 if amt20 else amt_cur * 1.05
    max_board = b.get("max_board") or 0
    high_names = "、".join([x.get("name") for x in (b.get("limit_list") or [])[:3] if x.get("name")]) or "—"

    # 三情景概率与剧本
    sp_up = max(0.08, probs["up"])
    sp_dn = max(0.08, probs["down"])
    sp_base = max(0.12, probs["flat"])
    stot = sp_up + sp_dn + sp_base
    sp_up, sp_dn, sp_base = round(sp_up / stot, 2), round(sp_dn / stot, 2), round(sp_base / stot, 2)
    sp_base = round(1 - sp_up - sp_dn, 2)
    scenarios = [
        {"name": "乐观", "prob": sp_up, "trigger": f"开盘站上 {resistance:.0f}（{resistance_basis}）且 9:45 成交额同比≥+10%",
         "range": [resistance, round(resistance + 0.8 * atr)],
         "playbook": f"持有为主、移动止盈；不追高，回踩 {resistance:.0f} 不破再考虑加仓；优先 {bull0}/{bull1}，高位连板不接力"},
        {"name": "基准", "prob": sp_base, "trigger": f"指数在 {support:.0f}–{resistance:.0f} 区间、量能持平",
         "range": [support, resistance],
         "playbook": f"结构市：{bull0} 回踩MA5/MA10低吸、{bear0} 反抽减仓；仓位维持建议区间，日内不追涨杀跌"},
        {"name": "悲观", "prob": sp_dn, "trigger": f"跌破 {support:.0f}（{support_basis}）且成交额≥{vol_thr:.0f}亿 / 跌停数>10",
         "range": [round(support - 1.0 * atr), support],
         "playbook": f"执行减仓，权益降至 {cash_txt}；先减 {bear0}/{bear1} 与高位题材，保留低波红利；不接飞刀，等缩量止跌"},
    ]

    action_plan = [
        f"高开>0.5%且 9:45 成交额同比放大>10%：不追高，等回踩 {support:.0f} 附近；强势股以 MA5/MA10 作为移动止盈线",
        f"跌破 {support:.0f} 且放量（成交额≥{vol_thr:.0f}亿）或跌停数>10家：权益降至 {cash_txt}，先减高位 {bear0}",
        f"指数在 {support:.0f}–{resistance:.0f} 缩量震荡：维持仓位，结构上做强势回踩/低位补涨，不追单日涨幅榜首",
        f"站上 {resistance:.0f} 且量能≥{vol_thr:.0f}亿：确认进攻，加仓优先 {bull0} 回踩，不追连板高标",
        f"事件纪律：跟踪池公告/减持/解禁窗口内，单票仓位不超过计划上限；外盘隔夜跌超1%时，开盘不急于抄底，先看首小时修复",
    ]

    tomorrow_watch = []
    if max_board:
        tomorrow_watch.append({"type": "情绪", "text": f"最高 {max_board} 板（{high_names}）；若高标断板且炸板率>35%，短线退潮，降低连板接力"})
    tomorrow_watch.append({"type": "量能", "text": f"今日 {amt_cur:.0f}亿（20日均量 {amt_x20 if amt_x20 is not None else '—'} 倍、分位 P{amt_pct if amt_pct is not None else '—'}）；明日确认门槛 {vol_thr:.0f}亿"})
    tomorrow_watch.append({"type": "主线", "text": f"{bull0} 5日{bull5:+.1f}%；看能否扩散到 {bull1}；若缩量滞涨，切换低位补涨/防御，不追高位滞涨"})
    if gvals:
        gtext = "、".join(f"{x['name']}{x['pct']:+.2f}%" for x in g if x.get("name") in ("恒生指数", "纳斯达克", "标普500"))
        tomorrow_watch.append({"type": "外盘", "text": f"隔夜/当日：{gtext}；若外盘 risk-off，A股低开不破 {support:.0f} 可视为情绪冲击"})
    pool_events = []
    for x in st:
        if x.get("group") == "持仓":
            for e in (x.get("events") or [])[:1]:
                if e and len(pool_events) < 3:
                    pool_events.append(f"{x['name']}：{e}")
    if pool_events:
        tomorrow_watch.append({"type": "持仓事件", "text": "；".join(pool_events)})
    tomorrow_watch.append({"type": "关键位", "text": f"上证 {support:.0f}（{support_basis}）/ {resistance:.0f}（{resistance_basis}）；破位/突破按作战计划执行"})

    d_txt = {"up": "偏多", "down": "偏空", "flat": "震荡"}[direction]
    summary = (f"明日{d_txt}（涨/平/跌 {probs['up']:.0%}/{probs['flat']:.0%}/{probs['down']:.0%}），"
               f"区间 {lo:.0f}–{hi:.0f}，支撑 {support:.0f}（{support_basis}）、压力 {resistance:.0f}（{resistance_basis}）；"
               f"风格{style}：{rotation}。板块看多 {'、'.join(bull[:2])}，回避 {'、'.join(bear[:2])}。")
    return {
        "version": 3, "model": "rule-v3",
        "date": data["date"], "index": {"dir": direction, "probs": probs, "range": [lo, hi],
        "support": support, "resistance": resistance, "conf": conf,
        "support_basis": support_basis, "resistance_basis": resistance_basis},
        "levels": levels,
        "sectors": {"bull": bull, "bear": bear},
        "stocks": {"watch": watch, "avoid": avoid,
                   "watch_names": [name_of.get(code, code) for code in watch],
                   "avoid_names": [name_of.get(code, code) for code in avoid]},
        "style": style, "style_note": style_note, "rotation_path": rotation,
        "scenarios": scenarios,
        "action_plan": action_plan,
        "tomorrow_watch": tomorrow_watch,
        "invalidation": f"收盘跌破 {support:.0f} 或突破 {resistance:.0f} 则本判断失效；若出现重大政策/外盘冲击，以次日盘前信息重估",
        "confidence": conf, "summary": summary,
    }

SCORE_VERSION = 2

def score_prediction(prev, data):
    if not prev or not isinstance(prev.get("index"), dict):
        return None
    if prev["index"].get("dir") not in ("up", "flat", "down") or not prev["index"].get("range"):
        return None
    ind = next((x for x in data["indices"] if x["code"] == "1.000001"), data["indices"][0] if data["indices"] else None)
    if not ind:
        return None
    ret = ind["ret"]
    actual_dir = "up" if ret > 0.3 else ("down" if ret < -0.3 else "flat")
    items = []
    # 方向
    hit = 1.0 if prev["index"]["dir"] == actual_dir else 0.0
    items.append({"type": "指数方向", "target": prev["index"]["dir"], "actual": f"{ret:+.2f}%",
                  "score": hit, "hit": bool(hit), "note": f"实际{actual_dir}"})
    # 区间
    lo, hi = prev["index"]["range"]; mid = (lo + hi) / 2; half = max((hi - lo) / 2, 1)
    rng = max(0.0, 1 - abs(ind["close"] - mid) / half)
    in_range = (lo <= ind["close"] <= hi)
    items.append({"type": "区间", "target": f"{lo:.0f}–{hi:.0f}", "actual": f"{ind['close']:.0f}",
                  "score": round(rng, 2), "hit": in_range, "note": "收盘在区间内" if in_range else "收盘在区间外"})
    # 支撑/压力
    support = prev["index"].get("support")
    resistance = prev["index"].get("resistance")
    if support:
        sh = 1.0 if ind.get("low", ind["close"]) >= support * 0.995 else 0.0
        items.append({"type": "支撑", "target": f"{support:.0f}", "actual": f"低{ind.get('low', 0):.0f}",
                      "score": sh, "hit": bool(sh), "note": "未跌破" if sh else "跌破"})
    if resistance:
        rh = 1.0 if ind.get("high", ind["close"]) <= resistance * 1.005 else 0.0
        items.append({"type": "压力", "target": f"{resistance:.0f}", "actual": f"高{ind.get('high', 0):.0f}",
                      "score": rh, "hit": bool(rh), "note": "未突破" if rh else "突破"})
    # 板块（名称归一化 + 相对指数的超额，±0.1pct 容差）
    def _norm(n): return re.sub(r"[ⅡⅢⅣIV]+$", "", n or "")
    sec_map = {x["name"]: x["ret"] for x in data["sectors"]["all"]}
    sec_norm = {}
    for x in data["sectors"]["all"]:
        sec_norm.setdefault(_norm(x["name"]), x["ret"])
    code2name = data["sectors"].get("code2name", {})
    def _look(v):
        c = _code(v)
        if c and c in code2name:
            return code2name[c]
        return _name(v)
    def _name(x): return x if isinstance(x, str) else (x.get("name") if isinstance(x, dict) else None)
    def _code(x): return x if isinstance(x, str) else (x.get("code") if isinstance(x, dict) else None)
    for v in prev.get("sectors", {}).get("bull", []):
        v = _look(v)
        sr = sec_map.get(v, sec_norm.get(_norm(v)))
        if sr is not None:
            h = 1.0 if sr > ret + 0.1 else 0.0
            items.append({"type": "看多板块", "target": v, "actual": f"{sr:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑赢指数" if h else "跑输指数"})
    for v in prev.get("sectors", {}).get("bear", []):
        v = _look(v)
        sr = sec_map.get(v, sec_norm.get(_norm(v)))
        if sr is not None:
            h = 1.0 if sr < ret - 0.1 else 0.0
            items.append({"type": "看空板块", "target": v, "actual": f"{sr:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑输指数" if h else "跑赢指数"})
    # 个股
    st_map = {x["code"]: x["ret"] for x in data["stocks"]}
    for c in prev.get("stocks", {}).get("watch", []):
        c = _code(c)
        if c in st_map:
            h = 1.0 if st_map[c] > ret else 0.0
            items.append({"type": "关注个股", "target": c, "actual": f"{st_map[c]:+.2f}%",
                          "score": h, "hit": bool(h), "note": "超额" if h else "跑输"})
    for c in prev.get("stocks", {}).get("avoid", []):
        c = _code(c)
        if c in st_map:
            h = 1.0 if st_map[c] < ret else 0.0
            items.append({"type": "回避个股", "target": c, "actual": f"{st_map[c]:+.2f}%",
                          "score": h, "hit": bool(h), "note": "跑输" if h else "跑赢"})
    hit_rate = sum(1 for x in items if x["hit"]) / len(items) if items else 0
    # 方向 Brier：三分类概率
    conf = float(prev.get("confidence") or prev.get("index", {}).get("conf") or 0.5)
    d0 = prev["index"]["dir"]
    if isinstance(prev.get("index", {}).get("probs"), dict) and all(k in prev["index"]["probs"] for k in ("up", "flat", "down")):
        probs = {k: float(prev["index"]["probs"][k]) for k in ("up", "flat", "down")}
    elif d0 == "up":
        probs = {"up": conf, "down": (1 - conf) / 2, "flat": (1 - conf) / 2}
    elif d0 == "down":
        probs = {"up": (1 - conf) / 2, "down": conf, "flat": (1 - conf) / 2}
    else:
        probs = {"up": (1 - conf) / 2, "down": (1 - conf) / 2, "flat": conf}
    brier = sum((probs[k] - (1.0 if actual_dir == k else 0.0)) ** 2 for k in probs)
    b0 = min(int(conf * 10) / 10, 0.9)
    bucket = f"{b0:.1f}-{b0 + 0.1:.1f}"
    lessons = []
    if items and not items[0]["hit"]:
        lessons.append("方向判断错误：动量/广度信号失效，次日降低追涨权重，增加政策与量能确认。")
    miss_sectors = [x for x in items if x["type"].endswith("板块") and not x["hit"]]
    if miss_sectors:
        lessons.append("板块轮动快于预期：单一动量外推不可靠，次日板块判断改为‘强势延续+低位补涨’双情景。")
    miss_stocks = [x for x in items if x["type"].endswith("个股") and not x["hit"]]
    if miss_stocks:
        lessons.append("个股α不稳定：核心池个股受事件驱动，次日关注个股需附加成交量/公告确认。")
    wcfg = load_weights()
    def iw(t):
        if t == "指数方向": return wcfg["direction"]
        if t == "区间": return wcfg["range"]
        if t in ("支撑", "压力"): return wcfg["level"]
        if t.endswith("板块"): return wcfg["sector"]
        return wcfg["stock"]
    weights = [iw(x["type"]) for x in items]
    weighted = (sum(x["score"] * w * conf for x, w in zip(items, weights)) /
                sum(w * conf for w in weights)) if items else 0
    return {"prev_date": prev["date"], "direction_hit": items[0]["hit"] if items else None,
            "dir_conf": max(probs.values()) if 'probs' in locals() else prev.get("index", {}).get("conf", prev.get("confidence")),
            "pred_sha": hashlib.sha256(json.dumps(prev, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12],
            "items": items, "hit_rate": round(hit_rate * 100, 1),
            "weighted": round(weighted * 100, 1), "brier": round(brier, 3),
            "confidence": conf, "bucket": bucket,
            "coverage": min(100.0, round(len(items) / max(sum(len(prev.get(k, {}).get(j, [])) for k, j in
                        (("sectors", "bull"), ("sectors", "bear"), ("stocks", "watch"), ("stocks", "avoid"))) + 3, 1) * 100, 1)),
            "items_n": len(items), "lessons": lessons, "code_version": SCORE_VERSION}

TASK_WIDGET = Path(__file__).resolve().parent.parent / "assets" / "report-task-refresh-widget.html"


def task_refresh_widget(meta):
    try:
        t = TASK_WIDGET.read_text(encoding="utf-8")
        return t.replace("__TASK_REFRESH_META__", json.dumps(meta, ensure_ascii=False))
    except Exception as e:
        print("[widget] load fail", e)
        return ""


def render(data, dates, retro, prediction):
    payload = dict(data)
    payload["retro"] = retro
    payload["prediction"] = prediction
    payload["meta"] = {
        "amount_note": "成交额为沪深京指数成交额加总（含基金/ETF，元）；与新闻口径的个股加总略有差异。",
        "north_note": "北向资金自2024-08-19起不再披露日度净买卖；本报告不提供‘北向净流入’。",
        "flow_note": "主力净流入为东财超大单口径加总（推算），非真实资金流。",
        "breadth_note": "历史日无全市场涨跌家数，广度用核心池替代并标注。",
        "source": "腾讯财经/东方财富；技术指标自算；不构成投资建议。",
    }
    j = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    ds = json.dumps(dates, ensure_ascii=False)
    html = TEMPLATE.replace("__DATA__", j).replace("__DATES__", ds).replace("__DATE__", data["date"])
    html = html.replace("__REFRESH_WIDGET__", task_refresh_widget(
        {"task": "postmarket", "date": data["date"], "refresh": False,
         "auto_date": True, "title": "盘后简报"}))
    out = LIVING_HTML  # 单页常驻：每次原地更新，不再生成 YYYY-MM-DD.html
    out.write_text(html, encoding="utf-8")
    return out

TEMPLATE = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<script>try{var q=new URLSearchParams(location.search).get('theme');if(q==='dark'||(q!=='light'&&localStorage.getItem('bd_theme')==='dark'))document.documentElement.classList.add('dark')}catch(e){}</script>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>A股盘后简报 · __DATE__</title>
<style>
:root{--bg:#f7f5ef;--bg2:#efede5;--card:#ffffff;--card2:#fbfaf6;--bd:#e6e2d6;--bd2:#d8d2c3;
--t:#2d2b26;--t2:#5f5a50;--tm:#8d8778;--red:#c94b3b;--green:#2f8a4f;--gold:#a5761f;--blue:#3d76a0;--purple:#7869a3;
--glow:#ffffff;--aside-bg:linear-gradient(180deg,#fbfaf6,#f2f0e8);--nav-on-bg:linear-gradient(90deg,#f6edd8,#fffdf8);
--sum-bg:linear-gradient(120deg,#fdf6e6,#fbfaf6 55%,#f5f2e9);--sum-bd:#e5d7b8;--badge-bg:#f7efdc;
--tabs-bg:rgba(247,245,239,.92);--th-bg:#f3f1ea;--hover:#f5f2e9;--bar-bg:#ece9df;--dash:#e9e5da;--tile-bd:#e6e2d6;
--retro-bg:linear-gradient(180deg,#fbfaf6,#f4f2ec);--lesson-bg:#fbf4e3;--lesson-bd:#e5d7b8;--lesson-t:#6b5a33;
--gold-soft:#f7efdc;--gold-border:#d9c79b;--shadow:rgba(45,43,38,.18);--backdrop:rgba(45,43,38,.35);--mobile-shadow:rgba(0,0,0,.15);
--flat-bar:#b8b2a4;--cash-bar:#ddd7c8;--up-bd:#e0b4ac;--down-bd:#b9d3c0;--down-soft-bg:#fdf0ed;--down-soft-bd:#e7c0b8;
--bad:#b3524a;--axis-line:#d8d2c3}
html.dark{--bg:#0f0f0d;--bg2:#151512;--card:#1c1c18;--card2:#22221d;--bd:#2a2a25;--bd2:#3a3a32;
--t:#e6e1d6;--t2:#a8a294;--tm:#777166;--red:#e0604f;--green:#5aa06a;--gold:#d4a853;--blue:#6c9ec7;--purple:#9b8ec4;
--glow:#1b1b15;--aside-bg:linear-gradient(180deg,#141410,#0f0f0d);--nav-on-bg:linear-gradient(90deg,#2a2618,#1c1c18);
--sum-bg:linear-gradient(120deg,#242018,#1a1a15 55%,#191d18);--sum-bd:#3d3524;--badge-bg:#241f14;
--tabs-bg:rgba(15,15,13,.92);--th-bg:#191915;--hover:#24241d;--bar-bg:#2a2a24;--dash:#26261f;--tile-bd:#ffffff12;
--retro-bg:linear-gradient(180deg,#22221c,#191915);--lesson-bg:#1f1b12;--lesson-bd:#453a20;--lesson-t:#d9c9a5;
--gold-soft:#241f14;--gold-border:#4a3f22;--shadow:rgba(0,0,0,.62);--backdrop:rgba(0,0,0,.62);--mobile-shadow:#000;
--flat-bar:#4a4a40;--cash-bar:#3a3a32;--up-bd:#5a2f2a;--down-bd:#2f4a36;--down-soft-bg:#2a1c18;--down-soft-bd:#5a2f2a;
--bad:#b07a72;--axis-line:#3a3a32}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1200px 600px at 70% -10%,var(--glow) 0,var(--bg) 60%);color:var(--t);
font:14px/1.6 system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;-webkit-text-size-adjust:100%}
a{color:inherit;text-decoration:none}button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.layout{display:flex;min-height:100dvh}
aside{width:228px;flex:0 0 228px;position:sticky;top:0;height:100dvh;background:var(--aside-bg);
border-right:1px solid var(--bd);padding:18px 14px;display:flex;flex-direction:column;gap:14px;overflow:auto}
.brand{display:flex;flex-direction:column;gap:2px;padding:6px 8px 12px;border-bottom:1px solid var(--bd)}
.brand b{font-size:17px;letter-spacing:.5px}.brand span{font-size:10px;color:var(--tm);letter-spacing:1.6px}
.lbl{font-size:11px;color:var(--tm);letter-spacing:1px;margin:4px 4px}
.dnav{display:flex;gap:6px;margin-top:6px}.dnav button{flex:1;background:var(--card);border:1px solid var(--bd2);border-radius:7px;padding:6px;color:var(--t2);font-size:12px}
.dnav button:hover{color:var(--t);border-color:var(--gold-border)}
select{width:100%;background:var(--card);border:1px solid var(--bd2);color:var(--t);padding:9px 10px;border-radius:8px;outline:none}
.archive{display:flex;flex-direction:column;gap:6px}
.archive a{padding:8px 10px;border-radius:8px;color:var(--t2);display:flex;justify-content:space-between;border:1px solid transparent}
.archive a:hover{background:var(--card);color:var(--t)}
.archive a.on{background:var(--nav-on-bg);color:var(--gold);border-color:var(--gold-border)}
.archive small{color:var(--tm);font-size:11px}
nav.side{margin-top:auto;display:flex;flex-direction:column;gap:2px;border-top:1px solid var(--bd);padding-top:12px}
nav.side a{padding:7px 10px;color:var(--t2);border-radius:6px;font-size:13px}
nav.side a:hover{background:var(--card);color:var(--t)}
.sidefoot{font-size:10px;color:var(--tm);line-height:1.5;padding:8px 4px}
main{flex:1;min-width:0;padding:22px 26px 50px;max-width:1280px;margin:0 auto;width:100%}
header.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:16px}
h1{margin:0;font-size:25px;letter-spacing:.3px}h1 small{font-size:13px;color:var(--t2);font-weight:400;margin-left:8px}
.sub{color:var(--t2);font-size:12.5px;margin-top:4px}
.badge{display:inline-flex;align-items:center;gap:6px;background:var(--badge-bg);border:1px solid var(--gold-border);color:var(--gold);
padding:5px 10px;border-radius:999px;font-size:12px;white-space:nowrap}
.themebtn{display:inline-flex;align-items:center;gap:5px;background:var(--card);border:1px solid var(--bd2);color:var(--t2);
border-radius:999px;padding:5px 10px;font-size:12px;cursor:pointer;white-space:nowrap}
.themebtn:hover{color:var(--t);border-color:var(--gold-border)}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:14px}
.kpi{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--bd);border-radius:12px;padding:12px 12px 8px;position:relative;overflow:hidden}
.kpi .n{font-size:12px;color:var(--t2)}.kpi .v{font-size:21px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}
.kpi .d{font-size:12px;font-variant-numeric:tabular-nums;margin-top:1px}
.kpi svg{position:absolute;right:8px;bottom:6px;opacity:.55}
.up{color:var(--red)}.down{color:var(--green)}.flat{color:var(--tm)}
.summary{background:var(--sum-bg);border:1px solid var(--sum-bd);border-radius:12px;padding:14px 16px;margin-bottom:14px}
.summary h3{margin:0 0 5px;font-size:13px;color:var(--gold);letter-spacing:1px}
.summary p{margin:0;color:var(--t);line-height:1.75}
.tabs{display:flex;gap:6px;flex-wrap:nowrap;overflow-x:auto;border-bottom:1px solid var(--bd);margin:6px 0 18px;position:sticky;top:0;background:var(--tabs-bg);backdrop-filter:blur(8px);z-index:5;padding-top:6px}
.tabs button{padding:9px 14px;color:var(--t2);border-bottom:2px solid transparent;font-size:13.5px}
.tabs button:hover{color:var(--t)}.tabs button.on{color:var(--gold);border-color:var(--gold)}
.panel{display:none}.panel.on{display:block;animation:fade .18s ease}
@keyframes fade{from{opacity:.35;transform:translateY(3px)}to{opacity:1;transform:none}}
.grid2{display:grid;grid-template-columns:1.35fr .65fr;gap:14px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:14px 15px}
.card h3{margin:0 0 10px;font-size:14px;display:flex;justify-content:space-between;align-items:center}
.card h3 span{font-size:11px;color:var(--tm);font-weight:400}
.chartbox{position:relative}
.chartbox svg{width:100%;height:auto;display:block}
.idxbtn{font-size:11px;color:var(--t2);padding:4px 8px;border:1px solid var(--bd2);border-radius:6px;margin-right:4px}
.idxbtn.on{color:var(--gold);border-color:var(--gold-border);background:var(--gold-soft)}
.bread{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:8px}
.bread div{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:9px 10px}
.bread b{display:block;font-size:18px;font-variant-numeric:tabular-nums}.bread small{color:var(--tm);font-size:11px}
.bar{height:6px;border-radius:4px;background:var(--bar-bg);overflow:hidden;margin-top:6px}.bar i{display:block;height:100%;border-radius:4px}
.secrow{display:flex;align-items:center;gap:10px;padding:7px 0;border-bottom:1px dashed var(--dash)}
.secrow:last-child{border:0}.secrow .nm{width:110px;flex:0 0 110px;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.secrow .track{flex:1;height:8px;background:var(--dash);border-radius:5px;overflow:hidden}
.secrow .track i{display:block;height:100%;border-radius:5px}
.secrow .pct{width:62px;text-align:right;font-variant-numeric:tabular-nums;font-size:13px}
.tblwrap{overflow-x:auto;border:1px solid var(--bd);border-radius:12px}
table{width:100%;border-collapse:collapse;min-width:760px}
th,td{padding:10px 11px;text-align:right;border-bottom:1px solid var(--dash);white-space:nowrap;font-variant-numeric:tabular-nums}
th{background:var(--th-bg);color:var(--t2);font-weight:500;font-size:12px;position:sticky;top:44px;z-index:2;cursor:pointer;user-select:none}
td:first-child{position:sticky;left:0;background:var(--card);z-index:1}
th:first-child,td:first-child{text-align:left}th:nth-child(2),td:nth-child(2){text-align:left}
tbody tr{cursor:pointer}tbody tr:hover{background:var(--hover)}
.tag{font-size:11px;padding:2px 7px;border-radius:999px;border:1px solid var(--bd2);color:var(--t2)}
.tm{display:grid;grid-template-columns:repeat(6,1fr);gap:6px}
.tm>div{border-radius:8px;padding:8px 9px;min-height:58px;display:flex;flex-direction:column;justify-content:space-between;border:1px solid var(--tile-bd);cursor:default}
.tm b{font-size:12px;font-weight:600;line-height:1.3}.tm span{font-size:11px;font-variant-numeric:tabular-nums}
.search{background:var(--card);border:1px solid var(--bd2);color:var(--t);padding:8px 10px;border-radius:8px;width:220px;outline:none}
.news{display:flex;flex-direction:column;gap:10px}
.news .item{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:12px 14px}
.news .item b{display:block;margin-bottom:4px;line-height:1.5}
.news .meta{font-size:11px;color:var(--tm);display:flex;gap:10px;flex-wrap:wrap}
.news .effect{margin-top:6px;color:var(--t2);font-size:12.5px}
.pill{display:inline-block;padding:3px 9px;border-radius:999px;font-size:11px;border:1px solid var(--bd2);color:var(--t2)}
.scen{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.scen div{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:11px}
.scen b{display:block;font-size:12px;color:var(--gold);margin-bottom:4px}
.levels{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.levels div{background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:11px}
.levels small{color:var(--tm);font-size:11px}.levels b{display:block;font-size:19px;margin-top:2px;font-variant-numeric:tabular-nums}
.retrostats{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:12px}
.retrostats div{background:var(--retro-bg);border:1px solid var(--bd);border-radius:10px;padding:11px 12px}
.retrostats b{display:block;font-size:22px;font-variant-numeric:tabular-nums}.retrostats small{color:var(--tm);font-size:11px}
.ok{color:var(--gold)}.bad{color:var(--bad)}.mid{color:var(--gold)}
.lesson{background:var(--lesson-bg);border:1px solid var(--lesson-bd);color:var(--lesson-t);border-radius:10px;padding:10px 12px;margin-top:8px;font-size:13px}
footer{margin-top:26px;color:var(--tm);font-size:11px;line-height:1.8;border-top:1px solid var(--bd);padding-top:12px}
dialog{background:var(--card);color:var(--t);border:1px solid var(--bd2);border-radius:14px;padding:0;width:min(560px,92vw);box-shadow:0 20px 60px var(--shadow)}
dialog::backdrop{background:var(--backdrop);backdrop-filter:blur(3px)}
.dhead{display:flex;justify-content:space-between;align-items:center;padding:14px 16px;border-bottom:1px solid var(--bd)}
.dhead b{font-size:17px}.dbody{padding:14px 16px}
.dgrid{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:10px}
.dgrid div{background:var(--bg2);border:1px solid var(--bd);border-radius:9px;padding:9px}
.dgrid small{color:var(--tm);font-size:11px}.dgrid b{display:block;font-size:17px;margin-top:2px}
.close{font-size:22px;color:var(--t2);padding:0 6px}
@media(max-width:1100px){.kpis{grid-template-columns:repeat(3,1fr)}.grid2{grid-template-columns:1fr}.grid3{grid-template-columns:1fr 1fr}}
@media(max-width:820px){aside{position:fixed;left:0;top:0;transform:translateX(-100%);transition:.2s;z-index:20;box-shadow:0 0 40px var(--mobile-shadow)}
aside.open{transform:none}.layout{display:block}main{padding:16px 14px 40px}.kpis{grid-template-columns:repeat(2,1fr)}
.grid3,.scen,.retrostats{grid-template-columns:1fr 1fr}.levels{grid-template-columns:1fr 1fr}h1{font-size:21px}
.menu{display:inline-flex}th,td{padding:9px 8px}}
.menu{display:none;background:var(--card);border:1px solid var(--bd2);border-radius:8px;padding:7px 10px}
@media(max-width:820px){.menu{display:inline-flex}}
</style>
</head>
<body>
<div class="layout">
<aside id="side">
  <div class="brand"><b>盘后简报</b><span>A-SHARE CLOSE BRIEF</span></div>
  <div><div class="lbl">报告日期</div><select id="dateSelect"></select>
    <div class="dnav"><button id="prevDate">← 前一日</button><button id="nextDate">后一日 →</button></div></div>
  <div><div class="lbl">投资日志</div><div class="archive" id="archive"></div></div>
  <nav class="side">
    <a href="#overview" data-nav="overview">市场总览</a>
    <a href="#strategy" data-nav="strategy">大盘策略</a>
    <a href="#sectors" data-nav="sectors">板块与题材</a>
    <a href="#stocks" data-nav="stocks">跟踪池</a>
    <a href="#capital" data-nav="capital">资金与情绪</a>
    <a href="#news" data-nav="news">消息面</a>
    <a href="#postclose" data-nav="postclose">盘后热点</a>
    <a href="#outlook" data-nav="outlook">明日展望</a>
    <a href="#retro" data-nav="retro">复盘校验</a>
    <a href="#journal" data-nav="journal">📓 投资日志</a>
  </nav>
  <div class="sidefoot">数据：腾讯财经 / 东方财富<br>生成：buddy_stock · 仅供研究</div>
</aside>
<main>
  <header class="top">
    <div>
      <button class="menu" id="menuBtn">☰</button>
      <h1 id="pageTitle">A股盘后简报 <small id="dateLabel"></small></h1>
      <div class="sub" id="subLine"></div>
    </div>
    <div style="display:flex;gap:8px;align-items:center"><span id="regimeBadge" class="badge">—</span><button id="themeToggle" class="themebtn" type="button">🌙 夜间</button><button class="pill" onclick="window.print()">打印 / PDF</button><span class="badge">● 盘后 · 收盘</span></div>
  </header>
  <section class="kpis" id="kpis"></section>
  <section class="summary"><h3>今日结论</h3><p id="summaryText"></p><div id="regimeLine" style="margin-top:6px;color:var(--t2);font-size:12px"></div></section>
  <div class="card" id="strategyBrief" style="margin-bottom:14px;cursor:pointer"></div>
  <nav class="tabs" id="tabs">
    <button data-tab="overview" class="on">总览</button>
    <button data-tab="strategy">大盘策略</button>
    <button data-tab="sectors">板块</button>
    <button data-tab="stocks">跟踪池</button>
    <button data-tab="capital">资金</button>
    <button data-tab="news">消息</button>
    <button data-tab="postclose">盘后热点</button>
    <button data-tab="outlook">明日展望</button>
    <button data-tab="retro">复盘校验</button>
    <button data-tab="journal">📓 投资日志</button>
  </nav>

  <section class="panel on" data-panel="overview" id="overview">
    <div class="card" id="holdImpactCard" style="margin-bottom:14px"><h3>📌 持仓影响 <span id="holdMeta"></span></h3><div id="holdImpact"></div></div>
    <div class="grid2">
      <div class="card">
        <h3>指数走势 <span id="chartName">上证指数 · 近60日</span></h3>
        <div id="idxBtns" style="margin-bottom:6px"></div>
        <div class="chartbox" id="chart"></div>
        <div class="bread" id="bread"></div>
      </div>
      <div class="card">
        <h3>量能与情绪 <span id="breadScope"></span></h3>
        <div id="sentiment"></div>
        <div style="margin-top:10px;color:var(--t2);font-size:12.5px" id="amountNote"></div>
      </div>
    </div>
    <div class="card" style="margin-top:14px" id="corrCard">
      <h3>本轮调整 · 自6月底高点 <span id="corrMeta"></span></h3>
      <div class="bread" id="corrIdx" style="grid-template-columns:repeat(6,1fr)"></div>
      <div class="grid2" style="margin-top:12px">
        <div>
          <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px">
            <span style="color:var(--t2);font-size:12.5px">市场情绪 / 恐慌分 <span id="corrPanicSrc" style="color:var(--tm)"></span></span>
            <span id="corrPanicVal" style="font-size:30px;font-weight:800">—</span>
          </div>
          <div class="bar" style="height:10px"><i id="corrPanicBar" style="width:0"></i></div>
          <div id="corrPanicFactors" style="margin-top:10px"></div>
        </div>
        <div>
          <div id="corrPhase"></div>
          <div id="corrHistory"></div>
          <div id="corrPolicy"></div>
        </div>
      </div>
    </div>
    <div class="grid3" style="margin-top:14px">
      <div class="card"><h3>领涨行业</h3><div id="miniTop"></div></div>
      <div class="card"><h3>领跌行业</h3><div id="miniBottom"></div></div>
      <div class="card"><h3>涨停结构 <span>涨跌幅制度</span></h3><div id="limitBrief"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>连板梯队与涨停分布 <span id="limitMeta"></span></h3>
      <div class="grid3" style="grid-template-columns:1.25fr 1fr 1fr">
        <div><div class="lbl" style="margin:0 0 6px">连板梯队</div><div id="ladderFull"></div></div>
        <div><div class="lbl" style="margin:0 0 6px">行业分布 Top8</div><div id="distIndustry"></div></div>
        <div><div class="lbl" style="margin:0 0 6px">首次封板时间</div><div id="distTime"></div></div>
      </div>
    </div>
    <div class="card" style="margin-top:14px"><h3>全市场涨跌幅榜 <span>成交额前 12 / 后 12</span></h3><div id="miniMovers"></div></div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>昨日涨停今日表现 <span id="followMeta"></span></h3>
        <div class="bread" id="followStats" style="grid-template-columns:repeat(4,1fr)"></div>
        <div id="followTop" style="margin-top:8px"></div>
      </div>
      <div class="card"><h3>晋级率分组 <span>昨日连板高度</span></h3><div id="followGroups"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>全球市场 <span>亚太 / 欧美 / 商品 / 汇率 · 隔夜与当日</span></h3><div id="globalMarkets"></div></div>
  </section>

  <section class="panel" data-panel="strategy" id="strategy">
    <div id="strategyCard"></div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>五因子评分 <span>0–100</span></h3><div id="factorBars"></div></div>
      <div class="card"><h3>买卖触发 <span>规则化</span></h3><div id="triggers"></div></div>
    </div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>板块配置 <span>超配 / 低配</span></h3><div id="sectorStrategy"></div></div>
      <div class="card"><h3>历史牛熊类比 <span>仅作参照，不预测</span></h3><div id="analogies"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>风险与口径</h3><div style="color:var(--t2);font-size:12.5px;line-height:1.9">
      仓位为“建议区间”，不是精确择时；估值用中证指数官网沪深300 PE 2015年以来分位（缺失时用固定估值带）；情绪含成交额分位、涨跌比、涨停结构、晋级率、两融；政策按当日政策类快讯计数；景气按行业5/20日广度与动量；趋势按上证 MA20/60 与20日涨跌。历史类比按当前估值/趋势/情绪动态选择，只用于识别相似环境，不构成收益预测。
    </div></div>
  </section>

  <section class="panel" data-panel="sectors" id="sectors">
    <div class="grid2">
      <div class="card"><h3>领涨板块 <span>点击名称筛选个股</span></h3><div id="secTop"></div></div>
      <div class="card"><h3>领跌板块</h3><div id="secBottom"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>板块热力图 <span id="tmNote">面积≈板块市值，颜色=涨跌幅</span></h3><div class="tm" id="treemap"></div></div>
    <div class="card" style="margin-top:14px"><h3>轮动象限 <span>X=5日涨跌，Y=当日涨跌</span></h3><div class="chartbox" id="quadrant"></div></div>
    <div class="card" style="margin-top:14px"><h3>板块全景 <span>按当日涨跌幅排序</span></h3>
      <div class="tblwrap"><table id="secTable"><thead><tr><th>板块</th><th>涨跌幅</th><th>5日</th><th>主力净流入</th><th id="secZtHead">板块内涨停(含重叠)</th><th>龙头</th></tr></thead><tbody></tbody></table></div>
    </div>
  </section>

  <section class="panel" data-panel="stocks" id="stocks">
    <div class="grid3" id="poolSummary" style="margin-bottom:14px"></div>
    <div class="card">
      <h3>跟踪池 <span>持仓 + 关注 + 近期分析 · 每日状态</span></h3>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
        <input class="search" id="stockSearch" placeholder="搜索名称 / 代码 / 行业">
        <button class="pill" data-filter="all">全部</button>
        <button class="pill" data-filter="持仓">持仓</button>
        <button class="pill" data-filter="关注">关注</button>
        <button class="pill" data-filter="近期分析">近期分析</button>
        <button class="pill" data-filter="up">上涨</button>
        <button class="pill" data-filter="down">下跌</button>
        <button class="pill" data-filter="strong">强势</button>
        <button class="pill" data-filter="below">跌破MA20</button>
      </div>
      <div class="tblwrap"><table id="stockTable" style="min-width:1080px"><thead><tr>
        <th data-sort="group">组</th><th data-sort="name">名称</th><th data-sort="code">代码</th>
        <th data-sort="close">现价</th><th data-sort="ret">当日</th><th data-sort="ret5">5日</th>
        <th data-sort="ret20">20日</th><th data-sort="ma20">MA20</th><th data-sort="vol_ratio">量比</th>
        <th data-sort="turnover">换手</th><th data-sort="pe">PE</th><th data-sort="pnl">浮盈</th><th data-sort="status">状态</th>
        <th>20日趋势</th>
      </tr></thead><tbody></tbody></table></div>
      <div style="color:var(--tm);font-size:11.5px;margin-top:8px">点击行查看近 10 日状态与事件。持仓组与成本读取 持仓追踪/holdings.json（权威）；关注/近期分析在 A股盘后简报/pool.json 维护。</div>
    </div>
  </section>

  <section class="panel" data-panel="capital" id="capital">
    <div class="grid3" id="capCards"></div>
    <div class="card" style="margin-top:14px"><h3>A股成交额走势 <span id="amountTrendHint">近 120 个交易日 · 沪深京指数口径</span></h3><div class="chartbox" id="amountChart"></div></div>
    <div class="card" style="margin-top:14px"><h3>融资余额走势 <span id="marginHint">近 90 个交易日 · T+1 口径</span></h3><div class="chartbox" id="marginChart"></div></div>
    <div class="card" style="margin-top:14px"><h3>板块资金流 <span>东财超大单口径（推算）</span></h3><div id="capBars"></div></div>
    <div class="card" style="margin-top:14px"><h3>龙虎榜 <span>净买入前 6</span></h3><div id="lhb"></div></div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>机构席位 <span id="instMeta"></span></h3><div id="lhbInst"></div></div>
      <div class="card"><h3>游资动向 <span>活跃营业部 · 净买入前列</span></h3><div id="lhbSeats"></div></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>口径说明</h3><div id="capNotes" style="color:var(--t2);font-size:12.5px;line-height:1.9"></div></div>
  </section>

  <section class="panel" data-panel="news" id="news">
    <div class="card"><h3>消息面与驱动 <span>按影响排序</span></h3><div class="news" id="newsList"></div></div>
    <div class="card" style="margin-top:14px"><h3>公告精选 <span>回购/增持/中标/业绩/风险</span></h3><div class="news" id="annList"></div></div>
  </section>

  <section class="panel" data-panel="postclose" id="postclose">
    <div class="card"><h3>盘后热点事件 <span id="pcMeta"></span></h3><div class="news" id="pcEvents"></div></div>
    <div class="card" style="margin-top:14px"><h3>公告精选 <span>异常波动 / 停复牌 / 增减持 / 异动风险</span></h3><div id="annGroups"></div></div>
    <div class="grid2" style="margin-top:14px">
      <div class="card"><h3>股价新高 <span id="nhMeta"></span></h3><div id="newHighs"></div></div>
      <div class="card"><h3>人气热榜 <span>东财人气榜＋同花顺标签</span></h3><div id="hotRank"></div></div>
    </div>
  </section>

  <section class="panel" data-panel="outlook" id="outlook">
    <div class="card"><h3>明日展望 <span id="predConf"></span></h3><div id="outlookBody"></div></div>
    <div class="card" id="levelCard" style="margin-top:14px"><h3>关键价位 <span>取最近的上/下沿，附依据</span></h3><div id="levelTable"></div></div>
    <div class="card" id="playbookCard" style="margin-top:14px"><h3>条件化作战计划 <span>开盘即用</span></h3><div id="playbook"></div></div>
    <div class="card" id="tomorrowCard" style="margin-top:14px"><h3>未来关注 <span>1–3个交易日盘面 + 跟踪池解禁</span></h3><div id="tomorrowWatch"></div></div>
  </section>

  <section class="panel" data-panel="retro" id="retro">
    <div id="retroBody"></div>
  </section>

  <section class="panel" data-panel="journal" id="journal">
    <div class="card"><h3>📓 投资日志 <span>每日行情 · 判断 · 交易建议 · 策略 · 收盘验证（单页常驻，自动滚动记录）</span></h3>
      <div id="journalList"></div>
      <div style="color:var(--tm);font-size:11.5px;margin-top:10px">日志同时保存为 journal/YYYY-MM-DD.json 与 投资日志.md，供总结经验与优化判断使用；历史日期点侧栏或下拉即可跳转。</div>
    </div>
  </section>

  <footer id="footer"></footer>
</main>
</div>

<dialog id="drill">
  <div class="dhead"><b id="dTitle">—</b><button class="close" id="dClose">×</button></div>
  <div class="dbody"><div id="dBody"></div></div>
</dialog>

<script>
const REPORT = __DATA__;
const DATES = __DATES__;
const THEME_LIGHT={up:'#c94b3b',down:'#2f8a4f',flat:'#8d8778',gold:'#a5761f',grid:'#e6e2d6',axisText:'#8d8778',axisLine:'#d8d2c3',volUp:'#c94b3b55',volDown:'#2f8a4f55',upRgb:'201,75,59',downRgb:'47,138,79'};
const THEME_DARK={up:'#e0604f',down:'#5aa06a',flat:'#777166',gold:'#d4a853',grid:'#2a2a25',axisText:'#777166',axisLine:'#3a3a32',volUp:'#e0604f55',volDown:'#5aa06a55',upRgb:'224,96,79',downRgb:'90,160,106'};
let TC=THEME_LIGHT;
function storedTheme(){
  try{const q=new URLSearchParams(location.search).get('theme'); if(q==='dark'||q==='light')return q;}catch(e){}
  try{return localStorage.getItem('bd_theme')==='dark'?'dark':'light'}catch(e){return 'light'}
}
function applyTheme(t,persist){
  const dark=t==='dark';
  document.documentElement.classList.toggle('dark',dark);
  TC=dark?THEME_DARK:THEME_LIGHT;
  const b=document.getElementById('themeToggle');
  if(b) b.textContent=dark?'☀️ 白天':'🌙 夜间';
  if(persist){try{localStorage.setItem('bd_theme',t)}catch(e){}}
}
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const fmtPct = v => v == null ? '—' : (v > 0 ? '+' : '') + Number(v).toFixed(2) + '%';
const fmtP = v => v == null ? '—' : (Math.abs(v) < 2 ? Number(v).toFixed(3) : Number(v).toFixed(2));
const cls = v => v > 0 ? 'up' : (v < 0 ? 'down' : 'flat');
const fmtAmt = v => v == null ? '—' : (v >= 1e8 ? (v/1e8).toFixed(0) + '亿' : (v/1e4).toFixed(0) + '万');
const fmtNum = v => v == null ? '—' : Number(v).toLocaleString('zh-CN');

function sparkSVG(vals, w=68, h=26, color=TC.gold){
  if(!vals || vals.length < 2) return '';
  const min=Math.min(...vals), max=Math.max(...vals), r=(max-min)||1;
  const pts=vals.map((v,i)=>`${(i/(vals.length-1)*w).toFixed(1)},${(h-(v-min)/r*(h-4)-2).toFixed(1)}`).join(' ');
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}
function renderKpis(){
  const box=$('#kpis'); box.innerHTML='';
  REPORT.indices.slice(0,6).forEach((x,i)=>{
    const c=cls(x.ret);
    box.innerHTML += `<div class="kpi"><div class="n">${x.name}</div><div class="v ${c}">${x.close.toFixed(2)}</div>
      <div class="d ${c}">${fmtPct(x.ret)} <span style="color:var(--tm)">振幅${x.amp.toFixed(1)}%</span></div>
      <div style="font-size:10.5px;color:var(--tm);margin-top:1px">MA20 ${x.ma20} ${x.close>=x.ma20?'↑':'↓'}</div>
      ${sparkSVG(x.hist.slice(-20),64,24,c==='up'?TC.up:(c==='down'?TC.down:TC.flat))}</div>`;
  });
}
function renderChart(idx){
  const x=REPORT.indices[idx]; if(!x) return;
  $('#chartName').textContent = x.name + ' · 近60日';
  $$('#idxBtns .idxbtn').forEach((b,i)=>b.classList.toggle('on',i===idx));
  const vals=x.hist, dates=x.hist_dates||[], vols=x.amount_hist||[];
  const w=760,h=320,pad=30,volH=42,base=h-pad-volH;
  const min=Math.min(...vals), max=Math.max(...vals), r=(max-min)||1;
  const X=i=>pad+i/(vals.length-1)*(w-pad*2);
  const Y=v=>base-(v-min)/r*(base-pad);
  const pts=vals.map((v,i)=>[X(i),Y(v)]);
  const line=pts.map(p=>p.join(',')).join(' ');
  const area=`${pad},${base} ${line} ${w-pad},${base}`;
  const grid=[0,.25,.5,.75,1].map(t=>{const y=pad+t*(base-pad);const val=max-r*t;
    return `<line x1="${pad}" y1="${y}" x2="${w-pad}" y2="${y}" stroke="${TC.grid}" stroke-width="1"/>
    <text x="4" y="${y+4}" fill="${TC.axisText}" font-size="10">${val.toFixed(0)}</text>`}).join('');
  // MA20
  const ma=[]; for(let i=19;i<vals.length;i++){let s=0;for(let j=i-19;j<=i;j++)s+=vals[j];ma.push([X(i),Y(s/20)])}
  const maLine=ma.map(p=>p.join(',')).join(' ');
  // 20日成交额柱
  const vmax=Math.max(...vols,1);
  const bw=(w-pad*2)/Math.max(vols.length,1);
  const bars=vols.map((v,i)=>{const bh=(v/vmax)*volH;const xx=pad+i*bw;
    const vi=vals.length-vols.length+i;
    const up=vi<=0||vals[vi]>=vals[vi-1];
    return `<rect x="${xx+0.6}" y="${h-pad-bh}" width="${Math.max(bw-1.2,1)}" height="${bh}" fill="${up?TC.volUp:TC.volDown}"/>`}).join('');
  const last=pts[pts.length-1];
  const color=x.ret>=0?TC.up:TC.down;
  const lab=[0,Math.floor(dates.length/2),dates.length-1].filter((v,i,a)=>v>=0&&a.indexOf(v)===i)
    .map(i=>`<text x="${X(i)-18}" y="${h-8}" fill="${TC.axisText}" font-size="10">${(dates[i]||'').slice(5)}</text>`).join('');
  const pr=REPORT.prediction, lv=[];
  if(pr&&pr.index){
    lv.push(`<line x1="${pad}" y1="${Y(pr.index.support)}" x2="${w-pad}" y2="${Y(pr.index.support)}" stroke="${TC.down}" stroke-dasharray="4 4" stroke-width="1"/>`);
    lv.push(`<line x1="${pad}" y1="${Y(pr.index.resistance)}" x2="${w-pad}" y2="${Y(pr.index.resistance)}" stroke="${TC.up}" stroke-dasharray="4 4" stroke-width="1"/>`);
  }
  $('#chart').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${x.name}近60日走势">
    <defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".28"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
    ${grid}${bars}<polygon points="${area}" fill="url(#ag)"/><polyline points="${line}" fill="none" stroke="${color}" stroke-width="2"/>
    <polyline points="${maLine}" fill="none" stroke="${TC.gold}" stroke-width="1.2" stroke-dasharray="5 4" opacity=".9"/>
    ${lv.join('')}
    <circle cx="${last[0]}" cy="${last[1]}" r="3.5" fill="${color}"/>
    <text x="${last[0]-10}" y="${last[1]-10}" fill="${color}" font-size="11">${vals[vals.length-1].toFixed(2)}</text>
    ${lab}<text x="${w-140}" y="${pad+12}" fill="${TC.gold}" font-size="10">MA20 / 支撑·压力（虚线）</text>
  </svg>`;
}
function renderBread(){
  const b=REPORT.breadth; const total=(b.up+b.down+b.flat)||1;
  $('#bread').innerHTML=`
    <div><small>上涨</small><b class="up">${fmtNum(b.up)}</b></div>
    <div><small>下跌</small><b class="down">${fmtNum(b.down)}</b></div>
    <div><small>平盘/停牌</small><b>${fmtNum(b.flat)}</b></div>
    <div><small>涨跌比</small><b>${b.ratio ?? '—'}</b></div>`;
  $('#breadScope').textContent=b.scope;
  const zt=b.zt==null?'—':b.zt, dt=b.dt==null?'—':b.dt, zb=b.zb==null?'—':b.zb;
  $('#sentiment').innerHTML=`
    <div class="bread" style="grid-template-columns:repeat(2,1fr)">
      <div><small>涨停</small><b class="up">${zt}</b></div>
      <div><small>跌停</small><b class="down">${dt}</b></div>
      <div><small>炸板</small><b class="mid">${zb}</b></div>
      <div><small>最高连板</small><b>${b.max_board==null?'—':b.max_board+'板'}</b></div>
    </div>
    <div style="margin-top:10px;color:var(--t2);font-size:12.5px">
      封板率 ${b.seal_rate==null?'—':b.seal_rate+'%'} · 炸板率 ${b.zb_rate==null?'—':b.zb_rate+'%'}
      ${REPORT.capital.main_flow==null?'':` · 主力 <b class="${cls(REPORT.capital.main_flow)}">${fmtAmt(REPORT.capital.main_flow)}</b>`}
      ${REPORT.index_breadth?` · 沪深300 <span class="up">${REPORT.index_breadth.up}涨</span>/<span class="down">${REPORT.index_breadth.down}跌</span>`:''}
    </div>`;
  $('#amountNote').innerHTML=`总成交额 <b style="color:var(--t)">${fmtAmt(REPORT.total_amount)}</b>
    ${REPORT.amount_delta!=null?`，较前日 <span class="${cls(REPORT.amount_delta)}">${REPORT.amount_delta>0?'+':''}${(REPORT.amount_delta/1e8).toFixed(0)}亿</span>`:''}
    ${REPORT.amount_x20?` · 20日均量倍数 <b>${REPORT.amount_x20.toFixed(2)}x</b>`:''}`;
}
function secRows(list, positive=true){
  if(!list.length) return '<div style="color:var(--tm)">—</div>';
  const max=Math.max(...list.map(x=>Math.abs(x.ret)),1);
  return list.map(x=>`<div class="secrow"><div class="nm" data-sec="${x.name}" title="${x.name}">${x.name}</div>
    <div class="track"><i style="width:${Math.abs(x.ret)/max*100}%;background:${x.ret>=0?'var(--red)':'var(--green)'}"></i></div>
    <div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
}
function renderSectors(){
  const src=(REPORT.sectors&&REPORT.sectors.source)||'em';
  const tmNote=$('#tmNote'), ztHead=$('#secZtHead');
  if(tmNote) tmNote.textContent = src==='ths' ? '面积≈板块成分股数，颜色=涨跌幅' : '面积≈板块市值，颜色=涨跌幅';
  if(ztHead) ztHead.textContent = src==='ths' ? '板块内上涨家数' : '板块内涨停(含重叠)';
  $('#miniTop').innerHTML=secRows(REPORT.sectors.top.slice(0,5));
  $('#miniBottom').innerHTML=secRows(REPORT.sectors.bottom.slice(-5));
  $('#secTop').innerHTML=secRows(REPORT.sectors.top);
  $('#secBottom').innerHTML=secRows(REPORT.sectors.bottom.slice().reverse());
  const tb=$('#secTable tbody'); tb.innerHTML='';
  (REPORT.sectors.all||[]).forEach(x=>{
    tb.innerHTML+=`<tr><td>${x.name}</td><td class="${cls(x.ret)}">${fmtPct(x.ret)}</td>
      <td class="${cls(x.ret5)}">${fmtPct(x.ret5)}</td><td>${x.flow==null?'—':fmtAmt(x.flow)}</td><td>${x.zt==null?'—':x.zt}</td>
      <td>${x.leader?x.leader+(x.leader_pct!=null?` (${fmtPct(x.leader_pct)})`:''):'—'}</td></tr>`;
  });
  const tm=REPORT.sectors.all.filter(x=>x.mcap>0).sort((a,b)=>b.mcap-a.mcap).slice(0,30);
  const mx=tm.length?tm[0].mcap:1;
  $('#treemap').innerHTML=tm.map(x=>{
    const span=x.mcap>mx*0.5?3:(x.mcap>mx*0.2?2:1);
    const a=Math.min(.62,.16+Math.abs(x.ret)/12*.55);
    const bg=x.ret>=0?`rgba(${TC.upRgb},${a})`:`rgba(${TC.downRgb},${a})`;
    return `<div style="grid-column:span ${span};background:${bg}" title="${x.name} ${fmtPct(x.ret)}"><b>${x.name}</b><span>${fmtPct(x.ret)}</span></div>`;
  }).join('');
  renderQuadrant();
  $$('[data-sec]').forEach(el=>el.onclick=()=>{
    switchTab('stocks'); $('#stockSearch').value=el.dataset.sec; renderStocks();
  });
}
function renderMiniMovers(){
  const rows=[...(REPORT.movers||[]).slice(0,4),...(REPORT.losers||[]).slice(-4)];
  $('#miniMovers').innerHTML=rows.map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
}
function renderLimitDist(){
  const d=REPORT.limit_dist, b=REPORT.breadth||{};
  const brief=$('#limitBrief');
  if(brief){
    const bl=(d&&d.by_limit)||[];
    brief.innerHTML=(bl.length?bl.map(x=>`<div class="secrow"><div class="nm">${x.name}涨停</div><div style="flex:1"></div><div class="pct">${x.count}只</div></div>`).join(''):'<div style="color:var(--tm)">—</div>')
      +`<div style="color:var(--tm);font-size:11px;margin-top:6px">封板率 ${b.seal_rate??'—'}% · 炸板率 ${b.zb_rate??'—'}%</div>`;
  }
  const meta=$('#limitMeta');
  if(meta) meta.textContent=`涨停 ${b.zt??'—'} · 炸板 ${b.zb??'—'} · 封板率 ${b.seal_rate??'—'}% · 最高 ${b.max_board??'—'}板`;
  const gs=REPORT.limit_groups||[];
  $('#ladderFull').innerHTML=gs.length?gs.map(g=>`<div class="secrow"><div class="nm"><span class="pill" style="color:var(--gold);border-color:var(--gold-border)">${g.boards>=6?'6板+':g.boards+'板'}</span> <span style="color:var(--tm);font-size:11px">${g.count}只</span></div>
    <div style="flex:1;color:var(--t2);font-size:11.5px;white-space:normal">${g.names.join('、')}${g.count>g.names.length?' 等':''}</div></div>`).join(''):'<div style="color:var(--tm)">—</div>';
  const dist=(el,arr)=>{
    if(!el) return;
    const mx=Math.max(...arr.map(x=>x.count),1);
    el.innerHTML=arr.length?arr.map(x=>`<div class="secrow" style="padding:5px 0"><div class="nm" style="width:86px;flex:0 0 86px;font-size:12px">${x.name}</div>
      <div class="track"><i style="width:${x.count/mx*100}%;background:var(--gold)"></i></div>
      <div class="pct" style="width:38px">${x.count}</div></div>`).join(''):'<div style="color:var(--tm)">—</div>';
  };
  dist($('#distIndustry'), (d&&d.by_industry)||[]);
  dist($('#distTime'), (d&&d.by_time)||[]);
}
function renderQuadrant(){
  const pts=(REPORT.sectors.all||[]).filter(x=>x.ret5!=null);
  if(!pts.length){$('#quadrant').innerHTML='<div style="color:var(--tm)">—</div>';return}
  const w=620,h=320,pad=40;
  const xm=Math.max(...pts.map(p=>Math.abs(p.ret5)),1), ym=Math.max(...pts.map(p=>Math.abs(p.ret)),1);
  const X=v=>pad+(v+xm)/(2*xm)*(w-2*pad), Y=v=>h-pad-(v+ym)/(2*ym)*(h-2*pad);
  const dots=pts.map(p=>`<circle cx="${X(p.ret5)}" cy="${Y(p.ret)}" r="${Math.max(2.5,Math.min(7,Math.sqrt(Math.max(p.mcap,1))/2e6))}" fill="${p.ret>=0?TC.up:TC.down}" opacity=".75"><title>${p.name} 当日${fmtPct(p.ret)} 5日${fmtPct(p.ret5)}</title></circle>`).join('');
  $('#quadrant').innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="板块轮动象限">
    <line x1="${X(0)}" y1="${pad}" x2="${X(0)}" y2="${h-pad}" stroke="${TC.axisLine}"/>
    <line x1="${pad}" y1="${Y(0)}" x2="${w-pad}" y2="${Y(0)}" stroke="${TC.axisLine}"/>
    <text x="${w-pad-52}" y="${pad+14}" fill="${TC.gold}" font-size="11">加速</text>
    <text x="${pad+8}" y="${pad+14}" fill="${TC.axisText}" font-size="11">回调</text>
    <text x="${pad+8}" y="${h-pad-8}" fill="${TC.axisText}" font-size="11">反转</text>
    <text x="${w-pad-52}" y="${h-pad-8}" fill="${TC.gold}" font-size="11">持续弱</text>
    ${dots}</svg>`;
}
let stockSort={key:'ret',asc:false}, stockFilter='all', stockQuery='';
function renderPoolSummary(){
  const arr=REPORT.stocks||[];
  const hold=arr.filter(x=>x.group==='持仓');
  const up=arr.filter(x=>x.ret>0).length, dn=arr.filter(x=>x.ret<0).length;
  const strong=arr.filter(x=>x.status==='强势'||x.status==='放量突破').length;
  const below=arr.filter(x=>x.status==='跌破MA20'||x.status==='走弱').length;
  const pn=hold.filter(x=>x.pnl!=null);
  const avgPnl=pn.length?pn.reduce((z,x)=>z+x.pnl,0)/pn.length:null;
  $('#poolSummary').innerHTML=`
    <div class="card"><h3>持仓</h3><b style="font-size:24px">${hold.length}</b><div style="color:var(--tm);font-size:11px">只 · 跟踪池 ${arr.length} 只</div></div>
    <div class="card"><h3>当日涨跌</h3><b style="font-size:24px"><span class="up">${up}</span> / <span class="down">${dn}</span></b><div style="color:var(--tm);font-size:11px">上涨 / 下跌</div></div>
    <div class="card"><h3>强势 / 跌破MA20</h3><b style="font-size:24px"><span class="up">${strong}</span> / <span class="down">${below}</span></b><div style="color:var(--tm);font-size:11px">强势+放量突破 / 跌破+走弱</div></div>
    <div class="card"><h3>持仓浮盈</h3><b style="font-size:24px" class="${avgPnl!=null?cls(avgPnl):'flat'}">${avgPnl!=null?fmtPct(avgPnl):'未设成本'}</b><div style="color:var(--tm);font-size:11px">${avgPnl!=null?'按 holdings.json 成本均值':'在 holdings.json 填 cost'}</div></div>`;
}
function renderHoldingsImpact(){
  const pi=REPORT.portfolio_impact, box=$('#holdImpact'), card=$('#holdImpactCard');
  if(!box) return;
  if(!pi||!pi.items||!pi.items.length){if(card)card.style.display='none';return}
  if(card)card.style.display='';
  $('#holdMeta').textContent=`${pi.count} 只 · 当日均值 ${fmtPct(pi.avg_ret)} · ${pi.need_action} 只需动作`;
  const toneCls={risk:'down',warn:'mid',ok:'up',flat:'flat'};
  const rows=pi.items.map(x=>`<tr>
    <td>${x.name} <span style="color:var(--tm);font-size:11px">${x.code}</span></td>
    <td class="${cls(x.ret)}">${fmtPct(x.ret)}</td>
    <td class="${x.pnl!=null?cls(x.pnl):'flat'}">${x.pnl!=null?fmtPct(x.pnl):'—'}</td>
    <td>${fmtP(x.close)}</td>
    <td class="${x.close>=x.ma20?'up':'down'}">${x.close>=x.ma20?'上':'下'} ${fmtP(x.ma20)}</td>
    <td><span class="${toneCls[x.tone]||'flat'}">${x.action}</span></td>
    <td style="text-align:left;color:var(--t2);font-size:12px;white-space:normal;min-width:220px">${x.why}</td>
    <td>${x.stop}</td>
  </tr>`);
  const cnote=(REPORT.correction&&REPORT.correction.portfolio_note)||'';
  box.innerHTML=`<div class="lesson" style="margin-top:0">${pi.summary}</div>
    ${cnote?`<div class="lesson" style="background:var(--gold-soft);border-color:var(--gold-border)"><b>持仓复核：</b>${cnote}</div>`:''}
    <div class="tblwrap" style="margin-top:10px"><table style="min-width:900px"><thead><tr>
      <th>持仓</th><th>当日</th><th>浮盈</th><th>现价</th><th>MA20</th><th>建议动作</th><th>依据</th><th>止损/纪律位</th>
    </tr></thead><tbody>${rows.join('')}</tbody></table></div>
    <div style="color:var(--tm);font-size:11.5px;margin-top:8px">持仓组/成本/股数读取 持仓追踪/holdings.json（权威，${pi.source_mtime?('更新于 '+pi.source_mtime):'交割单重放维护'}）；动作仅为纪律提示，需结合个人计划与当日公告复核。</div>`;
}
function renderStocks(){
  const tb=$('#stockTable tbody'); if(!tb) return; tb.innerHTML='';
  let arr=[...(REPORT.stocks||[])];
  if(['持仓','关注','近期分析'].includes(stockFilter)) arr=arr.filter(x=>x.group===stockFilter);
  if(stockFilter==='up') arr=arr.filter(x=>x.ret>0);
  if(stockFilter==='down') arr=arr.filter(x=>x.ret<0);
  if(stockFilter==='strong') arr=arr.filter(x=>x.status==='强势'||x.status==='放量突破');
  if(stockFilter==='below') arr=arr.filter(x=>x.status==='跌破MA20'||x.status==='走弱');
  if(stockQuery.trim()){const q=stockQuery.trim().toLowerCase();arr=arr.filter(x=>x.name.toLowerCase().includes(q)||x.code.includes(q)||(x.industry||'').toLowerCase().includes(q))}
  arr.sort((a,b)=>{const k=stockSort.key;let va=a[k],vb=b[k];
    if(typeof va==='string'){va=va.localeCompare(vb||'')}else{va=(va||0)-(vb||0)}
    return stockSort.asc?va:-va});
  arr.forEach(x=>{
    const tr=document.createElement('tr');
    const stCls=x.status==='强势'||x.status==='放量突破'?'up':(x.status==='跌破MA20'||x.status==='走弱'?'down':'flat');
    tr.innerHTML=`<td><span class="tag">${x.group||''}</span></td><td>${x.name}</td><td>${x.code}</td>
      <td>${fmtP(x.close)}</td><td class="${cls(x.ret)}">${fmtPct(x.ret)}</td>
      <td class="${cls(x.ret5)}">${fmtPct(x.ret5)}</td><td class="${cls(x.ret20)}">${fmtPct(x.ret20)}</td>
      <td class="${x.above_ma20?'up':'down'}">${x.above_ma20?'上':'下'} ${x.ma20!=null?fmtP(x.ma20):'—'}</td>
      <td>${x.vol_ratio?x.vol_ratio.toFixed(2):'—'}</td><td>${x.turnover!=null?x.turnover.toFixed(1)+'%':'—'}</td>
      <td>${x.pe!=null?x.pe.toFixed(1):'—'}</td><td class="${cls(x.pnl)}">${x.pnl!=null?fmtPct(x.pnl):'—'}</td><td><span class="${stCls}">${x.status||''}</span></td>
      <td>${sparkSVG(x.spark,70,22,x.ret>=0?TC.up:TC.down)}</td>`;
    tr.onclick=()=>openDrill(x); tb.appendChild(tr);
  });
  if(!arr.length) tb.innerHTML='<tr><td colspan="14" style="color:var(--tm)">无匹配</td></tr>';
}
function openDrill(x){
  const tr=(REPORT.pool_trend||{})[x.code]||[];
  const rows=tr.slice(-10).reverse().map(t=>`<tr><td>${t.date}</td><td class="${cls(t.ret)}">${fmtPct(t.ret)}</td><td>${t.status||''}</td></tr>`).join('');
  $('#dTitle').textContent=x.name+' · '+x.code;
  $('#dBody').innerHTML=`<div class="dgrid">
    <div><small>现价</small><b>${fmtP(x.close)}</b></div>
    <div><small>当日</small><b class="${cls(x.ret)}">${fmtPct(x.ret)}</b></div>
    <div><small>状态</small><b>${x.status||'—'}</b></div>
  </div>
  <div style="color:var(--t2);font-size:12.5px;line-height:1.8">分组：${x.group||'—'} · 行业：${x.industry||x.sector||'—'} · 5日 ${fmtPct(x.ret5)} · 20日 ${fmtPct(x.ret20)}<br>
  成本：${x.cost!=null?x.cost:'未设置'} · 浮盈：${x.pnl!=null?fmtPct(x.pnl):'—'} · 事件：${(x.events&&x.events.length)?x.events.join('；'):'无'}</div>
  <div class="tblwrap" style="margin-top:10px"><table><thead><tr><th>日期</th><th>涨跌</th><th>状态</th></tr></thead><tbody>${rows||'<tr><td colspan="3" style="color:var(--tm)">暂无历史</td></tr>'}</tbody></table></div>`;
  $('#drill').showModal();
}
function renderCapital(){
  const b=REPORT.breadth, c=REPORT.capital;
  $('#capCards').innerHTML=`
    <div class="card"><h3>主力净流入</h3><b style="font-size:24px" class="${c.main_flow==null?'flat':cls(c.main_flow)}">${c.main_flow==null?'—':fmtAmt(c.main_flow)}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">超大单口径推算</div></div>
    <div class="card"><h3>总成交额</h3><b style="font-size:24px">${fmtAmt(REPORT.total_amount)}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">沪深京指数口径（含ETF）</div></div>
    <div class="card"><h3>涨跌停 / 炸板</h3><b style="font-size:24px"><span class="up">${b.zt??'—'}</span> / <span class="down">${b.dt??'—'}</span> / <span class="mid">${b.zb??'—'}</span></b><div style="color:var(--tm);font-size:11px;margin-top:4px">涨停 / 跌停 / 炸板</div></div>
    <div class="card"><h3>两融余额 <span>T+1</span></h3><b style="font-size:22px">${REPORT.margin?fmtAmt(REPORT.margin.rzye):'—'}</b><div style="color:var(--tm);font-size:11px;margin-top:4px">${REPORT.margin?('融资余额 · 环比'+(REPORT.margin.zdf>=0?'+':'')+REPORT.margin.zdf.toFixed(2)+'%'):'未接入'}</div></div>`;
  const flows=REPORT.sectors.all.filter(x=>x.flow!=null).sort((a,b)=>b.flow-a.flow);
  const top=flows.slice(0,6), bot=flows.slice(-6);
  const max=Math.max(...flows.map(x=>Math.abs(x.flow)),1);
  $('#capBars').innerHTML=[...top,...bot].map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div class="track"><i style="width:${Math.abs(x.flow)/max*100}%;background:${x.flow>=0?'var(--red)':'var(--green)'}"></i></div>
    <div class="pct ${cls(x.flow)}">${fmtAmt(x.flow)}</div></div>`).join('') || '<div style="color:var(--tm)">历史日未采集</div>';
  $('#capNotes').innerHTML=`${c.main_note}<br>${c.north_note}`;
  const li=REPORT.lhb_inst;
  if($('#instMeta')) $('#instMeta').textContent=li?`上榜 ${li.count} 只 · 机构净额 ${fmtAmt(li.total_net)}`:'';
  $('#lhbInst').innerHTML=li?`<div style="color:var(--t2);margin-bottom:6px">机构买入 <b class="up">${fmtAmt(li.total_buy)}</b> · 卖出 <b class="down">${fmtAmt(li.total_sell)}</b> · 净额 <b class="${cls(li.total_net)}">${fmtAmt(li.total_net)}</b></div>`+
    (li.top||[]).map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.pct)}">${fmtPct(x.pct)}</div><div class="pct ${cls(x.net)}" style="width:82px">${fmtAmt(x.net)}</div></div>`).join('')+
    ((li.sell&&li.sell.length)?`<div class="lbl" style="margin-top:8px">机构净卖</div>`+li.sell.map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.pct)}">${fmtPct(x.pct)}</div><div class="pct ${cls(x.net)}" style="width:82px">${fmtAmt(x.net)}</div></div>`).join(''):'')
    :'<div style="color:var(--tm)">无数据</div>';
  const seats=REPORT.lhb_seats;
  const seatRow=x=>`<div class="secrow" style="align-items:flex-start"><div class="nm" style="width:158px;flex:0 0 158px;white-space:normal;font-size:11.5px;line-height:1.4">${x.nick?`<span class="pill" style="color:var(--gold);border-color:var(--gold-border)">${x.nick}</span> `:''}${x.name}</div>
    <div style="flex:1;color:var(--tm);font-size:11px;white-space:normal;line-height:1.5">买 ${(x.stocks||[]).slice(0,4).join('、')||'—'}<br>上榜 买${x.appear_buy}次 / 卖${x.appear_sell}次</div>
    <div class="pct ${cls(x.net)}" style="width:84px">${fmtAmt(x.net)}</div></div>`;
  $('#lhbSeats').innerHTML=(seats&&(seats.top||[]).length)?`<div style="color:var(--t2);margin-bottom:6px">活跃营业部 ${seats.count} 席 · 净买前列（游资通道）</div>`+
    seats.top.map(seatRow).join('')+
    ((seats.sell&&seats.sell.length)?`<div class="lbl" style="margin-top:8px">净卖出前列</div>`+seats.sell.map(seatRow).join(''):'')+
    `<div style="color:var(--tm);font-size:11px;margin-top:8px">营业部为游资/量化通道；昵称为市场俗称，仅供辨识，不代表真人身份。未发布龙虎榜时可能为空。</div>`
    :'<div style="color:var(--tm)">无数据（龙虎榜尚未发布或历史日未采集）</div>';
  const lhb=REPORT.lhb;
  $('#lhb').innerHTML=lhb?`<div style="color:var(--t2);margin-bottom:6px">上榜 ${lhb.count} 只 · 合计净买入 <b class="${cls(lhb.total_net)}">${fmtAmt(lhb.total_net)}</b></div>`+
    lhb.top.map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.code}</div><div class="pct ${cls(x.pct)}">${fmtPct(x.pct)}</div><div class="pct ${cls(x.net)}" style="width:82px">${fmtAmt(x.net)}</div></div>`).join(''):'<div style="color:var(--tm)">无数据</div>';
}
function renderAmountTrend(){
  const box=$('#amountChart'); if(!box) return;
  const tr=REPORT.amount_trend||[], hint=$('#amountTrendHint');
  if(hint && REPORT.amount_trend_scope) hint.textContent='近 120 个交易日 · '+REPORT.amount_trend_scope;
  if(tr.length<5){ box.innerHTML='<div style="color:var(--tm);padding:8px 0">暂无成交额历史序列（历史日未采集，重新抓数后生成）</div>'; return; }
  const vals=tr.map(x=>x.amount/1e12), dates=tr.map(x=>x.date);
  const w=980, ht=262, padL=58, padR=18, padT=22, padB=26, base=ht-padB;
  const max=Math.max(...vals)*1.05;
  const X=i=>padL+(i+0.5)/tr.length*(w-padL-padR);
  const bw=Math.max((w-padL-padR)/tr.length*0.68,1.2);
  const Y=v=>padT+(max-v)/max*(base-padT);
  const bars=tr.map((x,i)=>{const v=vals[i], hgt=Math.max(base-Y(v),0.6);
    const c=x.ret>0?TC.up:(x.ret<0?TC.down:TC.flat);
    return `<rect x="${(X(i)-bw/2).toFixed(1)}" y="${Y(v).toFixed(1)}" width="${bw.toFixed(1)}" height="${hgt.toFixed(1)}" fill="${c}" opacity=".55"><title>${x.date} · ${v.toFixed(2)}万亿${x.ret!=null?' · 上证 '+fmtPct(x.ret):''}</title></rect>`}).join('');
  const ma=[]; for(let i=19;i<vals.length;i++){let s=0;for(let j=i-19;j<=i;j++)s+=vals[j];ma.push([X(i),Y(s/20)])}
  const maLine=ma.map(p=>p.join(',')).join(' ');
  const grid=[0,.25,.5,.75,1].map(t=>{const y=padT+t*(base-padT);const v=max*(1-t);
    return `<line x1="${padL}" y1="${y}" x2="${w-padR}" y2="${y}" stroke="${TC.grid}" stroke-width="1"/>
    <text x="6" y="${y+4}" fill="${TC.axisText}" font-size="10">${v.toFixed(2)}万亿</text>`}).join('');
  const li=[0,Math.floor((dates.length-1)/2),dates.length-1].filter((v,i,a)=>a.indexOf(v)===i)
    .map(i=>`<text x="${X(i)-16}" y="${ht-8}" fill="${TC.axisText}" font-size="10">${dates[i].slice(5)}</text>`).join('');
  const lv=vals[vals.length-1], prev=vals.length>1?vals[vals.length-2]:lv;
  const ma20=vals.slice(-20).reduce((a,b)=>a+b,0)/Math.min(vals.length,20);
  const rank=vals.filter(v=>v<=lv).length/vals.length*100;
  box.innerHTML=`<svg viewBox="0 0 ${w} ${ht}" role="img" aria-label="A股成交额近120个交易日走势">
    ${grid}${bars}
    <polyline points="${maLine}" fill="none" stroke="${TC.gold}" stroke-width="1.3" stroke-dasharray="5 4"/>
    <text x="${w-216}" y="${padT+12}" fill="${TC.gold}" font-size="10">MA20（虚线）· 单位：万亿元</text>
  </svg>
  <div style="display:flex;gap:18px;flex-wrap:wrap;color:var(--t2);font-size:12.5px;margin-top:6px">
    <span>最新 <b>${dates[dates.length-1]}</b> 成交 <b>${lv.toFixed(2)}万亿</b></span>
    <span>较前日 <b class="${cls(lv-prev)}">${lv-prev>=0?'+':''}${Math.round((lv-prev)*10000)}亿</b></span>
    <span>20日均量 <b>${ma20.toFixed(2)}万亿</b></span>
    <span>120日分位 <b>P${rank.toFixed(0)}</b></span>
  </div>`;
}
function renderMargin(){
  const m=REPORT.margin, box=$('#marginChart'); if(!box) return;
  const h=(m&&m.hist)||[];
  if(h.length<5){ box.innerHTML='<div style="color:var(--tm);padding:8px 0">暂无融资余额历史序列（历史日未采集，重新抓数后生成）</div>'; return; }
  const vals=h.map(x=>x.rzye/1e12), dates=h.map(x=>x.date);
  const w=980, ht=260, padL=58, padR=18, padT=22, padB=26;
  const min=Math.min(...vals), max=Math.max(...vals), r=(max-min)||Math.max(max*0.01,0.01);
  const X=i=>padL+i/(vals.length-1)*(w-padL-padR);
  const Y=v=>padT+(max-v)/r*(ht-padT-padB);
  const pts=vals.map((v,i)=>[X(i),Y(v)]);
  const line=pts.map(p=>p.join(',')).join(' ');
  const area=`${padL},${ht-padB} ${line} ${w-padR},${ht-padB}`;
  const ma=[]; for(let i=9;i<vals.length;i++){let s=0;for(let j=i-9;j<=i;j++)s+=vals[j];ma.push([X(i),Y(s/10)])}
  const maLine=ma.map(p=>p.join(',')).join(' ');
  const grid=[0,.25,.5,.75,1].map(t=>{const y=padT+t*(ht-padT-padB);const v=max-r*t;
    return `<line x1="${padL}" y1="${y}" x2="${w-padR}" y2="${y}" stroke="${TC.grid}" stroke-width="1"/>
    <text x="6" y="${y+4}" fill="${TC.axisText}" font-size="10">${v.toFixed(2)}万亿</text>`}).join('');
  const li=[0,Math.floor((dates.length-1)/2),dates.length-1].filter((v,i,a)=>a.indexOf(v)===i)
    .map(i=>`<text x="${X(i)-16}" y="${ht-8}" fill="${TC.axisText}" font-size="10">${dates[i].slice(5)}</text>`).join('');
  const last=pts[pts.length-1], lv=vals[vals.length-1];
  const base=vals.length>21?vals[vals.length-21]:vals[0], d20=lv-base;
  const trend=d20>=0?TC.up:TC.down;
  const hi=pts[vals.indexOf(max)], lo=pts[vals.indexOf(min)];
  const gid='mg'+String(Math.round(max*100));
  box.innerHTML=`<svg viewBox="0 0 ${w} ${ht}" role="img" aria-label="融资余额近90个交易日走势">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${trend}" stop-opacity=".22"/><stop offset="1" stop-color="${trend}" stop-opacity="0"/></linearGradient></defs>
    ${grid}<polygon points="${area}" fill="url(#${gid})"/>
    <polyline points="${line}" fill="none" stroke="${trend}" stroke-width="2"/>
    <polyline points="${maLine}" fill="none" stroke="${TC.gold}" stroke-width="1.2" stroke-dasharray="5 4" opacity=".9"/>
    <circle cx="${hi[0]}" cy="${hi[1]}" r="2.5" fill="${TC.flat}"/><text x="${hi[0]-10}" y="${hi[1]-6}" fill="${TC.axisText}" font-size="10">高 ${max.toFixed(2)}</text>
    <circle cx="${lo[0]}" cy="${lo[1]}" r="2.5" fill="${TC.flat}"/><text x="${lo[0]-10}" y="${lo[1]+14}" fill="${TC.axisText}" font-size="10">低 ${min.toFixed(2)}</text>
    <circle cx="${last[0]}" cy="${last[1]}" r="3.5" fill="${trend}"/>
    <text x="${last[0]-34}" y="${last[1]-10}" fill="${trend}" font-size="11">${vals[vals.length-1].toFixed(2)}万亿</text>
    ${li}<text x="${w-196}" y="${padT+12}" fill="${TC.gold}" font-size="10">MA10（虚线）· 单位：万亿元</text>
  </svg>
  <div style="display:flex;gap:18px;flex-wrap:wrap;color:var(--t2);font-size:12.5px;margin-top:6px">
    <span>最新 <b>${m.date}</b> 融资余额 <b>${(m.rzye/1e12).toFixed(2)}万亿</b></span>
    <span>环比 <b class="${cls(m.zdf)}">${fmtPct(m.zdf)}</b></span>
    <span>近20日 <b class="${cls(d20)}">${d20>=0?'+':''}${Math.round(d20*10000)}亿</b></span>
    <span>区间 <b>${min.toFixed(2)}–${max.toFixed(2)}万亿</b></span>
  </div>`;
}
function renderNews(){
  const list=REPORT.news||[];
  const anns=(REPORT.announcements||[]).slice(0,12);
  $('#annList').innerHTML=anns.length?anns.map(x=>`<div class="item"><b>${x.name} · ${x.title}</b>
    <div class="meta"><span>${x.time}</span><span>${x.code}</span><span class="pill">${x.tag}</span></div></div>`).join(''):'<div style="color:var(--tm)">无精选公告</div>';
  $('#newsList').innerHTML=list.length?list.map(x=>`<div class="item"><b>${x.title}</b>
    <div class="meta"><span>${x.time||''}</span><span>${x.src||''}</span><span class="pill">${x.tag||'消息'}</span></div>
    <div class="effect">${x.effect||''}</div></div>`).join(''):'<div style="color:var(--tm)">历史日未采集消息面；正式版由 Claude 在生成时补充。</div>';
}
function renderOutlook(){
  const p=REPORT.prediction;
  if(!p){$('#outlookBody').innerHTML='<div style="color:var(--tm)">无预测数据</div>';return}
  const d=p.index.dir==='up'?'偏多':(p.index.dir==='down'?'偏空':'震荡');
  const src=p.model==='rule-v3'?'规则v3':'Claude';
  $('#predConf').textContent=`置信度 ${(p.confidence*100).toFixed(0)}% · ${src}`;
  const bull=(p.sectors.bull||[]).map(x=>typeof x==='string'?x:(x.name||''));
  const bear=(p.sectors.bear||[]).map(x=>typeof x==='string'?x:(x.name||''));
  const watch=(p.stocks.watch||[]).map(c=>{const code=typeof c==='string'?c:c.code;const s=REPORT.stocks.find(x=>x.code===code);return s?s.name:code});
  const pr=p.index.probs;
  const pbar=pr?`<div style="display:flex;height:20px;border-radius:6px;overflow:hidden;margin-bottom:12px;font-size:10px;line-height:20px;text-align:center">
    <div style="width:${pr.up*100}%;background:var(--red);color:#fff">涨 ${(pr.up*100).toFixed(0)}%</div>
    <div style="width:${pr.flat*100}%;background:var(--flat-bar);color:var(--t)">平 ${(pr.flat*100).toFixed(0)}%</div>
    <div style="width:${pr.down*100}%;background:var(--green);color:#fff">跌 ${(pr.down*100).toFixed(0)}%</div></div>`:'';
  $('#outlookBody').innerHTML=`${pbar}
    <div class="levels">
      <div><small>方向</small><b class="${p.index.dir==='up'?'up':(p.index.dir==='down'?'down':'flat')}">${d}</b></div>
      <div><small>预测区间</small><b>${p.index.range[0].toFixed(0)}–${p.index.range[1].toFixed(0)}</b></div>
      <div><small>支撑</small><b class="down">${p.index.support.toFixed(0)}</b></div>
      <div><small>压力</small><b class="up">${p.index.resistance.toFixed(0)}</b></div>
    </div>
    <div style="margin:13px 0 8px;color:var(--t2)">${p.summary}</div>
    ${(p.style||p.rotation_path)?`<div class="lesson"><b>风格 ${p.style||'—'}</b>${p.style_note?' · '+p.style_note:''}${p.rotation_path?'<br><b>轮动路径：</b>'+p.rotation_path:''}</div>`:''}
    <div class="scen">
      <div><b>看多板块</b>${bull.join('、')||'—'}</div>
      <div><b>看空板块</b>${bear.join('、')||'—'}</div>
      <div><b>关注个股</b>${watch.join('、')||'—'}</div>
    </div>
    ${(p.scenarios&&p.scenarios.length)?`<div class="scen" style="margin-top:10px">${p.scenarios.map(s=>`<div><b>${s.name||''} ${s.prob!=null?Math.round(s.prob*100)+'%':''}</b>${s.trigger||''}${s.range?`<br><span style="color:var(--t2)">${s.range[0]}–${s.range[1]}</span>`:''}${s.playbook?`<div style="color:var(--tm);font-size:11.5px;margin-top:4px">${s.playbook}</div>`:''}</div>`).join('')}</div>`:''}
    ${p.invalidation?`<div class="lesson">失效条件：${p.invalidation}</div>`:''}
    <div class="lesson">预测已冻结到 predictions/${REPORT.date}.json；下一交易日报告将自动回溯校验（方向/区间/支撑压力/板块/个股）。</div>`;
  renderLevels(); renderPlaybook(); renderTomorrowWatch();
}
function renderLevels(){
  const p=REPORT.prediction, box=$('#levelTable');
  if(!box) return;
  const lv=(p&&p.levels)||[];
  if(!lv.length){$('#levelCard').style.display='none';return}
  $('#levelCard').style.display='';
  box.innerHTML=`<div class="tblwrap"><table><thead><tr><th>类型</th><th>位置</th><th>依据</th><th>距现价</th></tr></thead><tbody>
    ${lv.map(x=>`<tr><td><span class="pill" style="color:${x.type==='支撑'?'var(--green)':'var(--red)'}">${x.type}</span></td>
      <td><b>${x.price}</b></td><td style="text-align:left">${x.label||''}</td>
      <td class="${cls(x.dist)}">${fmtPct(x.dist)}</td></tr>`).join('')}
  </tbody></table></div>`;
}
function renderPlaybook(){
  const p=REPORT.prediction, box=$('#playbook'), card=$('#playbookCard');
  if(!box) return;
  const acts=(p&&p.action_plan)||[];
  if(!acts.length){if(card)card.style.display='none';return}
  if(card)card.style.display='';
  box.innerHTML=`<div style="color:var(--t2);font-size:12.5px;margin-bottom:6px">按开盘/量能条件执行，不预测具体点位走势：</div>
    ${acts.map(a=>`<div class="lesson">${a}</div>`).join('')}`;
}
function renderTomorrowWatch(){
  const p=REPORT.prediction, box=$('#tomorrowWatch'), card=$('#tomorrowCard');
  if(!box) return;
  const extra=(REPORT.upcoming_events||[]).map(e=>({type:'解禁',
    text:`${e.date.slice(5)} ${e.name}（${e.group}）${e.type}，解禁市值 ${e.cap}亿${e.ratio?`，占总股本 ${e.ratio}%`:''}`}));
  const arr=[...((p&&p.tomorrow_watch)||[]),...extra];
  if(!arr.length){if(card)card.style.display='none';return}
  if(card)card.style.display='';
  const color={'情绪':'var(--purple)','量能':'var(--gold)','主线':'var(--blue)','外盘':'var(--t2)','持仓事件':'var(--red)','关键位':'var(--green)','解禁':'var(--purple)'};
  box.innerHTML=arr.map(x=>`<div class="item" style="background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:10px 12px;margin-bottom:8px">
    <span class="pill" style="color:${color[x.type]||'var(--t2)'}">${x.type}</span>
    <span style="margin-left:8px;color:var(--t2);font-size:12.5px">${x.text}</span></div>`).join('');
}
function renderRetro(){
  const r=REPORT.retro;
  if(!r){$('#retroBody').innerHTML=`<div class="card"><h3>复盘校验</h3><div style="color:var(--tm)">本报告为序列首日，暂无可校验的上一份预测。下一交易日起将自动回溯。</div></div>`;return}
  const ok=r.items.filter(x=>x.hit).length, total=r.items.length;
  $('#retroBody').innerHTML=`
    <div class="retrostats">
      <div><small>上一份预测</small><b style="font-size:17px">${r.prev_date}</b></div>
      <div><small>命中率</small><b class="${r.hit_rate>=60?'ok':(r.hit_rate>=40?'mid':'bad')}">${r.hit_rate}%</b><small>${ok}/${total}</small></div>
      <div><small>置信加权</small><b>${r.weighted}%</b><small>Brier ${r.brier}</small></div>
      <div><small>覆盖率</small><b>${r.coverage}%</b><small>有效项 ${r.items?r.items.length:'—'}</small></div>
      <div><small>累计复盘</small><b class="${(r.cumulative&&r.cumulative.hit_rate>=60)?'ok':'mid'}">${r.cumulative?r.cumulative.hit_rate+'%':'—'}</b><small>${r.cumulative?r.cumulative.days+' 个交易日':'—'}</small></div>
    </div>
    <div class="card" style="margin-bottom:12px"><h3>置信度校准 <span>预测置信 vs 实际命中</span></h3><div id="calib"></div></div>
    <div class="card"><h3>逐项校验 <span>预测 vs 实际</span></h3>
      <div class="tblwrap"><table><thead><tr><th>类型</th><th>预测</th><th>实际</th><th>结果</th><th>说明</th></tr></thead><tbody>
      ${r.items.map(x=>`<tr><td>${x.type}</td><td>${x.target}</td><td>${x.actual}</td>
        <td class="${x.hit?'ok':'bad'}">${x.hit?'✅ 命中':'❌ 未中'}</td><td style="text-align:left;color:var(--t2)">${x.note}</td></tr>`).join('')}
      </tbody></table></div></div>
    <div class="card" style="margin-top:12px"><h3>经验与修正</h3>
      ${r.lessons.length?r.lessons.map(x=>`<div class="lesson">${x}</div>`).join(''):'<div style="color:var(--tm)">本日无重大偏差；维持现有权重。</div>'}
      <div style="color:var(--tm);font-size:11.5px;margin-top:8px">规则：单次失误不改权重；近20日同类命中率偏离基准才调整（λ≤0.3，月更）；n<10 仅观察。</div>
    </div>`;
  const a=(REPORT.audit||[]).filter(x=>x.dir_conf!=null||x.confidence!=null).map(x=>({c:x.dir_conf??x.confidence,h:x.dir_hit!=null?(x.dir_hit?100:0):x.hit_rate}));
  const buckets=[[.5,.6],[.6,.7],[.7,.8],[.8,.9],[.9,1.01]];
  $('#calib').innerHTML=a.length?buckets.map(([lo,hi])=>{
    const g=a.filter(x=>x.c>=lo&&x.c<hi);
    if(!g.length) return '';
    const conf=Math.round(g.reduce((z,x)=>z+x.c,0)/g.length*100);
    const hit=Math.round(g.reduce((z,x)=>z+x.h,0)/g.length);
    return `<div class="secrow"><div class="nm">${Math.round(lo*100)}–${Math.round(hi*100)}%</div>
      <div class="track"><i style="width:${hit}%;background:var(--gold)"></i></div>
      <div class="pct" style="width:96px">预测${conf}% / 实际${hit}%</div></div>`;
  }).join(''):'<div style="color:var(--tm)">样本不足（需积累更多交易日）</div>';
}
function renderRegime(){
  const r=REPORT.regime; if(!r) return;
  const el=$('#regimeBadge');
  el.textContent='市场状态 · '+r.label;
  el.style.color=r.label==='进攻'?'var(--red)':(r.label.includes('防守')?'var(--green)':'var(--gold)');
  el.style.borderColor=r.label==='进攻'?'var(--up-bd)':(r.label.includes('防守')?'var(--down-bd)':'var(--gold-border)');
  el.title='评分 '+r.score+'：'+r.factors.join(' / ');
  $('#regimeLine').innerHTML=`市场状态 <b style="color:var(--gold)">${r.label}</b>（评分 ${r.score}）· ${r.factors.join(' · ')}`;
}
function renderGlobalMarkets(){
  const box=$('#globalMarkets');
  if(!box) return;
  let g=REPORT.global_groups;
  if(!g&&(REPORT.global||[]).length){
    const m={'恒生指数':'asia','国企指数':'asia','恒生科技':'asia','日经225':'asia','英国富时100':'eu',
      '道琼斯':'us','纳斯达克':'us','标普500':'us','纽约黄金':'commodity','COMEX黄金':'commodity',
      'COMEX白银':'commodity','LME铜':'commodity','布伦特原油':'commodity','纽约原油':'commodity',
      'WTI原油':'commodity','美元指数':'fx','离岸人民币':'fx'};
    g={}; REPORT.global.forEach(x=>{const k=m[x.name]||'other';(g[k]=g[k]||[]).push(x)});
  }
  if(!g){box.innerHTML='<div style="color:var(--tm)">历史日未采集（仅最新交易日抓取全球实时行情）</div>';return}
  const order=[['asia','亚太'],['eu','欧洲'],['us','美股（隔夜收盘）'],['commodity','商品'],['fx','汇率']];
  box.innerHTML=order.map(([k,label])=>{
    const arr=g[k]||[]; if(!arr.length) return '';
    return `<div style="margin-bottom:10px"><div class="lbl" style="margin:0 0 5px">${label}</div>
      <div class="bread" style="grid-template-columns:repeat(${Math.min(arr.length,5)},1fr)">
      ${arr.map(x=>`<div><small>${x.name}</small><b class="${x.pct==null?'flat':cls(x.pct)}">${x.pct==null?fmtP(x.price):fmtPct(x.pct)}</b><small style="color:var(--tm)">${x.pct==null?'':fmtP(x.price)}</small></div>`).join('')}</div></div>`;
  }).join('')||'<div style="color:var(--tm)">—</div>';
}
function renderPostclose(){
  const pc=REPORT.postclose||{};
  const ev=pc.events||[];
  if($('#pcEvents')){
    $('#pcMeta').textContent=pc.note||'';
    $('#pcEvents').innerHTML=ev.length?ev.map(x=>`<div class="item"><b>${x.time} ${x.title}</b>
      <div class="meta"><span class="pill">${x.kind}</span><span class="pill">${x.tag||''}</span><span>${x.src||''}</span></div>
      ${x.effect?`<div class="effect">${x.effect}</div>`:''}</div>`).join(''):`<div style="color:var(--tm)">${pc.note||'无数据'}</div>`;
  }
  const anns=REPORT.announcements||[];
  const order=['异常波动','停复牌','增减持','异动风险','业绩','回购/订单','重组并购','分红','其他'];
  const box=$('#annGroups');
  if(box){
    const groups={};
    anns.forEach(x=>{const c=x.cat||'其他';(groups[c]=groups[c]||[]).push(x)});
    const cats=order.filter(c=>groups[c]);
    Object.keys(groups).forEach(c=>{if(!order.includes(c))cats.push(c)});
    box.innerHTML=cats.length?`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">${cats.map(c=>`<span class="pill" style="color:var(--gold);border-color:var(--gold-border)">${c} ${groups[c].length}</span>`).join('')}</div>
      ${cats.map(c=>`<div style="margin-bottom:10px"><div class="lbl" style="margin:2px 0 6px">${c}（${groups[c].length}）</div>
        ${groups[c].map(x=>`<div class="item" style="margin-bottom:6px"><b>${x.name} · ${x.title}</b><div class="meta"><span>${x.time}</span><span>${x.code}</span><span class="pill">${x.tag||''}</span></div></div>`).join('')}</div>`).join('')}`
      :'<div style="color:var(--tm)">无精选公告（历史日未采集）</div>';
  }
  const nh=REPORT.new_highs;
  if($('#newHighs')){
    $('#nhMeta').textContent=nh?`${nh.source} · 快照 · 展示 ${Math.min((nh.items||[]).length,20)} 条`:'仅最新交易日收盘后采集（盘前为空）';
    $('#newHighs').innerHTML=nh&&(nh.items||[]).length?`<div class="tblwrap"><table style="min-width:560px"><thead><tr><th>代码</th><th>名称</th><th>涨跌幅</th><th>换手</th><th>最新价</th><th>前期高点</th><th>前高日期</th></tr></thead><tbody>
      ${nh.items.slice(0,20).map(x=>`<tr><td>${x.code}</td><td>${x.name}</td><td class="${cls(x.pct)}">${fmtPct(x.pct)}</td><td>${x.turnover!=null?x.turnover+'%':'—'}</td><td>${x.price!=null?fmtP(x.price):'—'}</td><td>${x.prev_high!=null?fmtP(x.prev_high):'—'}</td><td>${x.prev_date||'—'}</td></tr>`).join('')}
      </tbody></table></div><div style="color:var(--tm);font-size:11px;margin-top:6px">口径：${nh.note||''}。</div>`:'<div style="color:var(--tm)">无数据（盘前快照为空 / 历史日未采集 / 接口暂不可用；收盘后生成可获取）</div>';
  }
  const hr=REPORT.hot_rank;
  if($('#hotRank')){
    $('#hotRank').innerHTML=hr&&(hr.items||[]).length?`<div class="tblwrap"><table style="min-width:600px"><thead><tr><th>#</th><th>较上次</th><th>名称</th><th>现价</th><th>涨跌幅</th><th>概念/人气标签</th></tr></thead><tbody>
      ${hr.items.map(x=>`<tr><td>${x.rank}</td><td class="${x.change==null?'flat':(x.change>0?'up':(x.change<0?'down':'flat'))}">${x.change==null?'—':(x.change>0?'↑'+x.change:(x.change<0?'↓'+Math.abs(x.change):'—'))}</td>
        <td>${x.name||'—'} <span style="color:var(--tm);font-size:11px">${x.code}</span></td>
        <td>${x.price!=null?fmtP(x.price):'—'}</td><td class="${cls(x.pct)}">${fmtPct(x.pct)}</td>
        <td style="text-align:left;font-size:11.5px;color:var(--t2);white-space:normal">${[...(x.tags||[]),x.pop].filter(Boolean).join(' · ')||'—'}</td></tr>`).join('')}
      </tbody></table></div><div style="color:var(--tm);font-size:11px;margin-top:6px">口径：${hr.source||''}（生成时快照）。</div>`:'<div style="color:var(--tm)">无数据（历史日未采集或接口暂不可用）</div>';
  }
}
function renderFollowthrough(){
  const f=REPORT.followthrough;
  if(!f){$('#followStats').innerHTML='<div style="color:var(--tm)">历史日/无数据</div>';$('#followTop').innerHTML='';$('#followGroups').innerHTML='';return}
  $('#followMeta').textContent=`对照 ${f.prev_date} 涨停池`;
  $('#followStats').innerHTML=`
    <div><small>样本</small><b>${f.count}</b></div>
    <div><small>晋级率</small><b class="${f.promotion_rate>=50?'up':'flat'}">${f.promotion_rate}%</b></div>
    <div><small>平均涨幅</small><b class="${cls(f.avg_ret)}">${fmtPct(f.avg_ret)}</b></div>
    <div><small>收红比例</small><b>${f.positive_rate}%</b></div>`;
  $('#followTop').innerHTML=(f.top||[]).map(x=>`<div class="secrow"><div class="nm">${x.name}</div>
    <div style="flex:1"><span class="pill">${x.boards}板</span> <span style="color:var(--tm);font-size:11px">${x.industry||''}</span></div>
    <div class="pct ${cls(x.ret)}">${fmtPct(x.ret)}</div></div>`).join('');
  $('#followGroups').innerHTML=(f.groups||[]).map(g=>`<div class="secrow"><div class="nm">${g.label}</div>
    <div style="flex:1;color:var(--tm);font-size:12px">n=${g.n}</div>
    <div class="pct ${cls(g.avg)}">${fmtPct(g.avg)}</div><div class="pct" style="width:74px">晋级${g.promo}%</div></div>`).join('');
}
function renderStrategy(){
  const m=REPORT.market_strategy;
  if(!m){$('#strategyCard').innerHTML='<div class="card" style="color:var(--tm)">无策略数据</div>';return}
  const pos=m.position.match(/(\d+)%[–-](\d+)%/);
  const eq=pos?(+pos[1]+ +pos[2])/2:55;
  const cycCls=m.cycle.includes('过热')||m.cycle.includes('退潮')?'down':(m.cycle.includes('主升')||m.cycle.includes('复苏')?'up':'flat');
  $('#strategyCard').innerHTML=`<div class="card">
    <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;align-items:flex-start">
      <div><div style="color:var(--tm);font-size:12px">市场周期</div><div style="font-size:26px;font-weight:800" class="${cycCls}">${m.cycle}</div>
        <div style="color:var(--t2);font-size:12.5px;margin-top:4px">${m.summary}</div></div>
      <div style="text-align:right"><div style="color:var(--tm);font-size:12px">综合评分</div><div style="font-size:34px;font-weight:800;color:var(--gold)">${m.score}</div>
        <div style="color:var(--tm);font-size:11px">置信度 ${(m.confidence*100).toFixed(0)}%</div></div>
    </div>
    <div style="display:flex;height:26px;border-radius:8px;overflow:hidden;margin:16px 0 8px;font-size:11px;line-height:26px;text-align:center">
      <div style="width:${eq}%;background:var(--red);color:#fff">权益 ${m.position}</div>
      <div style="width:${100-eq}%;background:var(--cash-bar);color:var(--t)">现金 ${m.cash}</div>
    </div>
    <div style="display:flex;gap:10px;flex-wrap:wrap;color:var(--t2);font-size:12.5px">
      <span class="pill">操作：${m.action}</span><span class="pill">持币观望：${m.cash_watch||'—'}</span><span class="pill">情绪热度：${m.heat}</span>
      <span class="pill">估值锚：${m.pe&&m.pe['沪深300']?('沪深300 PE '+m.pe['沪深300']):'—'}</span>
    </div></div>`;
  $('#factorBars').innerHTML=m.factors.map(f=>`<div class="secrow"><div class="nm">${f.name} <span style="color:var(--tm);font-size:10px">${(f.weight*100).toFixed(0)}%</span></div>
    <div class="track"><i style="width:${f.score}%;background:${f.score>=65?'var(--red)':(f.score>=45?'var(--gold)':'var(--green)')}"></i></div>
    <div class="pct" style="width:44px">${f.score.toFixed(0)}</div></div>`).join('');
  $('#triggers').innerHTML=`<div><b style="color:var(--red)">加仓触发</b>${m.triggers.add.map(x=>`<div class="lesson">${x}</div>`).join('')}</div>
    <div style="margin-top:10px"><b style="color:var(--green)">减仓触发</b>${m.triggers.reduce.map(x=>`<div class="lesson" style="background:var(--down-soft-bg);border-color:var(--down-soft-bd)">${x}</div>`).join('')}</div>
    <div class="lesson">失效条件：${m.triggers.invalidation}</div>`;
  $('#sectorStrategy').innerHTML=`<div><b style="color:var(--red)">超配</b>${m.sectors.over.map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.reason}</div></div>`).join('')}</div>
    <div style="margin-top:10px"><b style="color:var(--green)">低配/回避</b>${m.sectors.under.map(x=>`<div class="secrow"><div class="nm">${x.name}</div><div style="flex:1;color:var(--tm);font-size:11px">${x.reason}</div></div>`).join('')}</div>`;
  $('#analogies').innerHTML=`<div class="lesson">${m.analogy_note||''}</div><div class="tblwrap" style="margin-top:8px"><table><thead><tr><th>时期</th><th>驱动</th><th>估值</th><th>后续</th></tr></thead><tbody>
    ${m.analogies.map(x=>`<tr><td>${x.period}</td><td style="text-align:left">${x.driver}</td><td>${x.valuation}</td><td style="text-align:left">${x.outcome}</td></tr>`).join('')}
    </tbody></table></div>`;
  $('#strategyBrief').onclick=()=>{switchTab('strategy');document.getElementById('strategy').scrollIntoView({behavior:'smooth'})};
  $('#strategyBrief').innerHTML=`<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center">
    <div><b style="color:var(--gold)">大盘策略 · ${m.cycle}</b> <span style="color:var(--t2);font-size:12.5px">建议权益 ${m.position} · 现金 ${m.cash} · ${m.action}</span></div>
    <div style="color:var(--tm);font-size:12px">综合 ${m.score} 分 · 点击查看五因子与买卖触发 →</div></div>`;
}
function renderCorrection(){
  const a=REPORT.correction_auto||[], c=REPORT.correction;
  const el=$('#corrCard');
  if(!a.length&&!c){if(el)el.style.display='none';return}
  if(el)el.style.display='';
  $('#corrIdx').innerHTML=a.length?a.map(x=>`<div><small>${x.name}</small>
    <b class="${x.dd_pct<0?'down':'up'}">${fmtPct(x.dd_pct)}</b>
    <small style="color:var(--tm)">高点 ${x.high}（${(x.high_date||'').slice(5)}）</small>
    <small style="color:var(--tm)">最深 ${x.max_dd_pct!=null?x.max_dd_pct+'%':'—'} · 距今${x.days_from_high}日</small></div>`).join(''):'<div style="color:var(--tm)">—</div>';
  const claude=c&&c.panic_score!=null;
  const p=claude?{score:c.panic_score,label:c.panic_label||'',factors:c.panic_factors||[],src:'Claude 评估'}:{score:c&&c.rule_panic?c.rule_panic.score:null,label:c&&c.rule_panic?c.rule_panic.label:'',factors:(c&&c.rule_panic?c.rule_panic.factors:[]),src:'规则估算'};
  const rp=c&&c.rule_panic;
  $('#corrPanicSrc').textContent=p.src+(claude&&rp?`（规则 ${rp.score} 分）`:'');
  if(p.score!=null){
    const pan=['极度恐慌','恐慌'].includes(p.label);
    const col=pan?'var(--green)':(p.label==='中性'?'var(--gold)':'var(--red)');
    $('#corrPanicVal').textContent=p.score; $('#corrPanicVal').style.color=col;
    $('#corrPanicBar').style.width=p.score+'%'; $('#corrPanicBar').style.background=col;
    $('#corrMeta').textContent='恐慌分 '+p.score+' · '+p.label;
  }else{$('#corrMeta').textContent='';}
  $('#corrPanicFactors').innerHTML=p.factors.length?p.factors.map(f=>`<div class="secrow" style="padding:4px 0"><div class="nm" style="width:118px">${f.factor}</div>
    <div style="flex:1;color:var(--t2);font-size:11.5px">${f.value||''}</div>
    <div style="width:46px;text-align:right;font-size:12px" class="${f.pts!=null?(f.pts>=0?'down':'up'):'flat'}">${f.pts!=null?(f.pts>=0?'+':'')+f.pts:''}</div></div>`).join(''):'<div style="color:var(--tm)">—</div>';
  $('#corrPhase').innerHTML=(c&&(c.cycle_phase||c.position_conclusion))?`<div class="lesson"><b class="gold">调整位置 · ${c.cycle_phase||'—'}</b>
    ${c.phase_note?`<div style="margin-top:5px">${c.phase_note}</div>`:''}
    ${c.position_conclusion?`<div style="margin-top:5px"><b>结论：</b>${c.position_conclusion}</div>`:''}</div>`:'';
  $('#corrHistory').innerHTML=(c&&c.history_comps&&c.history_comps.length)?`<div style="margin-top:12px"><b style="color:var(--t2);font-size:12px">历史牛市调整对照</b><div class="tblwrap" style="margin-top:6px"><table><thead><tr><th>时期</th><th>性质</th><th>回撤</th><th>历时</th><th>政策应对</th><th>备注</th></tr></thead><tbody>
    ${c.history_comps.map(x=>`<tr><td>${x.period}</td><td style="text-align:left">${x.market||''}</td><td class="down">${x.dd!=null?x.dd+'%':'—'}</td><td>${x.days!=null?x.days+'日':'—'}</td><td style="text-align:left;font-size:12px">${x.policy||''}</td><td style="text-align:left;font-size:12px;color:var(--tm)">${x.note||''}</td></tr>`).join('')}
    </tbody></table></div></div>`:'';
  $('#corrPolicy').innerHTML=(c&&c.policy_support&&c.policy_support.length)?`<div style="margin-top:12px"><b style="color:var(--t2);font-size:12px">护盘政策（时间线）</b>
    ${c.policy_support.map(x=>`<div class="item" style="background:var(--bg2);border:1px solid var(--bd);border-radius:10px;padding:9px 12px;margin-top:6px"><b style="font-size:12.5px">${x.date?x.date.slice(5):''} · ${x.measure}</b><div class="effect" style="margin-top:3px;color:var(--t2);font-size:12px">${x.effect||''}</div></div>`).join('')}</div>`:'';
}
function jumpJournal(d){
  switchTab('journal');
  const el=document.getElementById('jd-'+d);
  if(el) setTimeout(()=>el.scrollIntoView({behavior:'smooth',block:'start'}),30);
}
function renderJournal(){
  const box=$('#journalList'); if(!box) return;
  const list=REPORT.journal_recent||[];
  if(!list.length){box.innerHTML='<div style="color:var(--tm)">暂无日志（首次生成后自动积累；可用 --journal-only 回填历史）</div>';return}
  const dirTxt={up:'看多',flat:'震荡',down:'看空'};
  box.innerHTML=list.map(e=>{
    const m=e.market||{}, b=m.breadth||{}, j=e.judgment, a=e.advice||{}, s=e.strategy, o=e.outcome;
    const inds=(m.indices||[]).slice(0,3).map(x=>`${x.name} <b class="${cls(x.ret)}">${fmtPct(x.ret)}</b>`).join(' · ');
    const tops=(m.top_sectors||[]).slice(0,3).map(x=>`${x.name} ${fmtPct(x.ret)}`).join('、');
    const bots=(m.bottom_sectors||[]).slice(-2).map(x=>`${x.name} ${fmtPct(x.ret)}`).join('、');
    const amt=m.total_amount!=null?fmtAmt(m.total_amount):'—';
    const pr=(j&&j.probs)?`涨${Math.round((j.probs.up||0)*100)}/平${Math.round((j.probs.flat||0)*100)}/跌${Math.round((j.probs.down||0)*100)}`:'—';
    const rng=(j&&j.range)?`${j.range[0]}–${j.range[1]}`:'—';
    const act=(a.action_plan||[]).slice(0,3);
    const pf=e.portfolio||[];
    const pc=(e.postclose||[]).slice(0,3);
    const out=o?`<div class="lesson" style="background:var(--gold-soft);border-color:var(--gold-border)">收盘验证（${o.scored_on||''}）：方向 ${o.direction_hit?'✅':'❌'} · 命中 <b>${o.hit_rate??'—'}%</b> · Brier ${o.brier??'—'}${(o.lessons||[]).length?'<br><span style="color:var(--t2)">教训：'+(o.lessons||[]).join('；')+'</span>':''}</div>`:'<div class="lesson">收盘验证：待次日复盘</div>';
    return `<div class="card" id="jd-${e.date}" style="margin-bottom:12px;border-color:${e.date===REPORT.date?'var(--gold-border)':'var(--bd)'}">
      <h3 style="margin-bottom:8px">${e.date} <span>${e.updated_at||''}</span></h3>
      <div class="lesson" style="margin-top:0">${e.summary||''}</div>
      <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-top:8px;font-size:12.5px;color:var(--t2)">
        <div>行情：${inds||'—'} · 成交 ${amt}<br>涨跌 ${b.up??'—'}/${b.down??'—'} · 涨停 ${b.zt??'—'} / 跌停 ${b.dt??'—'} / 炸板 ${b.zb??'—'} · 最高 ${b.max_board??'—'}板</div>
        <div>状态：${(m.regime||{}).label||'—'}${s?` · 策略 ${s.cycle||'—'}（评分 ${s.score??'—'}）· 权益 ${s.position||'—'} / 现金 ${s.cash||'—'}`:''}<br>领涨 ${tops||'—'}；领跌 ${bots||'—'}</div>
      </div>
      ${j?`<div class="lesson" style="margin-top:8px">判断：明日${dirTxt[j.dir]||'—'}（${pr}）· 区间 ${rng} · 支撑 ${j.support}(${j.support_basis||''}) / 压力 ${j.resistance}(${j.resistance_basis||''}) · 置信 ${Math.round((j.conf||0)*100)}%${j.rotation_path?'<br>轮动：'+j.rotation_path:''}</div>`:''}
      ${act.length?`<div style="margin-top:8px;font-size:12.5px;color:var(--t2)"><b style="color:var(--gold)">交易建议</b>${act.map(x=>`<div class="lesson" style="margin-top:4px">${x}</div>`).join('')}</div>`:''}
      ${pf.length?`<div style="margin-top:8px;font-size:12px;color:var(--t2)"><b style="color:var(--gold)">持仓动作</b>：${pf.map(x=>`${x.name} ${x.action||''}(${x.stop||'—'})`).join('；')}</div>`:''}
      ${pc.length?`<div style="margin-top:6px;font-size:12px;color:var(--tm)"><b>盘后热点</b>：${pc.map(x=>`${x.time||''} ${x.title||''}`).join('；')}</div>`:''}
      ${out}
    </div>`;
  }).join('');
}
function renderAll(){
  const d=REPORT.date, wd=new Date(d+'T15:00:00').getDay(), w=['周日','周一','周二','周三','周四','周五','周六'][wd];
  $('#dateLabel').textContent=d+' · '+w[wd];
  $('#pageTitle').childNodes[0].nodeValue='A股盘后简报 ';
  $('#subLine').textContent=`${REPORT.indices.map(x=>x.name+' '+fmtPct(x.ret)).join(' · ')} ｜ 成交 ${fmtAmt(REPORT.total_amount)} ｜ 单页常驻 · 原地更新`;
  $('#summaryText').textContent=REPORT.summary||(REPORT.prediction?REPORT.prediction.summary:'—');
  renderKpis(); renderChart(0); renderBread(); renderCorrection(); renderSectors(); renderMiniMovers(); renderLimitDist(); renderFollowthrough(); renderRegime(); renderGlobalMarkets(); renderStrategy(); renderHoldingsImpact(); renderPoolSummary(); renderStocks(); renderCapital(); renderAmountTrend(); renderMargin(); renderNews(); renderPostclose(); renderJournal(); renderOutlook(); renderRetro();
  const jrecent=REPORT.journal_recent||[];
  const jdates=jrecent.map(x=>x.date);
  const sel=$('#dateSelect');
  sel.innerHTML=(jdates.length?jdates:[REPORT.date]).map(x=>`<option value="${x}" ${x===REPORT.date?'selected':''}>${x}</option>`).join('');
  sel.onchange=e=>jumpJournal(e.target.value);
  const di=jdates.indexOf(REPORT.date);
  const pv=$('#prevDate'), nx=$('#nextDate');
  if(di>=0 && di<jdates.length-1){pv.onclick=()=>jumpJournal(jdates[di+1])}else{pv.disabled=true;pv.style.opacity=.35}
  if(di>0){nx.onclick=()=>jumpJournal(jdates[di-1])}else{nx.disabled=true;nx.style.opacity=.35}
  $('#archive').innerHTML=jrecent.slice(0,20).map(x=>`<a href="javascript:void 0" data-jd="${x.date}" class="${x.date===REPORT.date?'on':''}"><span>${x.date}</span><small>${(x.outcome&&x.outcome.hit_rate!=null)?('命中'+x.outcome.hit_rate+'%'):'待复盘'}</small></a>`).join('');
  $$('#archive a[data-jd]').forEach(a=>a.onclick=()=>jumpJournal(a.dataset.jd));
  $('#idxBtns').innerHTML=REPORT.indices.map((x,i)=>`<button class="idxbtn ${i===0?'on':''}" data-idx="${i}">${x.name}</button>`).join('');
  $$('#idxBtns .idxbtn').forEach(b=>b.onclick=()=>renderChart(+b.dataset.idx));
  $$('#tabs button').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
  $$('nav.side a').forEach(a=>a.onclick=e=>{e.preventDefault();switchTab(a.dataset.nav);document.getElementById(a.dataset.nav).scrollIntoView({behavior:'smooth',block:'start'})});
  $('#stockSearch').oninput=e=>{stockQuery=e.target.value;renderStocks()};
  $$('[data-filter]').forEach(b=>b.onclick=()=>{stockFilter=b.dataset.filter;renderStocks()});
  $$('#stockTable th[data-sort]').forEach(th=>th.onclick=()=>{
    const k=th.dataset.sort; stockSort={key:k,asc:stockSort.key===k?!stockSort.asc:false}; renderStocks();
  });
  $('#dClose').onclick=()=>$('#drill').close();
  $('#drill').onclick=e=>{if(e.target===$('#drill'))$('#drill').close()};
  $('#menuBtn').onclick=()=>$('#side').classList.toggle('open');
  const q=new URLSearchParams(location.search).get('tab')||location.hash.replace('#','');
  if(q) switchTab(q);
  $('#footer').innerHTML=`口径说明：${REPORT.meta.amount_note}<br>${REPORT.meta.north_note}<br>${REPORT.meta.flow_note}<br>${REPORT.meta.breadth_note}<br>来源：${REPORT.meta.source}<br>本页为<b>单页常驻报告</b>：每次运行 / 点击「🔄 刷新」都会原地更新；每日记录沉淀在「📓 投资日志」与 投资日志.md。`;
}
function switchTab(t){
  $$('#tabs button').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));
  $$('.panel').forEach(p=>p.classList.toggle('on',p.dataset.panel===t));
}
applyTheme(storedTheme(),false);
$('#themeToggle').onclick=()=>{
  const next=document.documentElement.classList.contains('dark')?'light':'dark';
  try{const u=new URL(location.href);u.searchParams.delete('theme');history.replaceState(null,'',u)}catch(e){}
  applyTheme(next,true);renderAll();
};
renderAll();
</script>
__REFRESH_WIDGET__
</body>
</html>'''

def render_index(dates, latest):
    """单页常驻模式下 index.html 仅做跳转（历史记录在常驻报告的「📓 投资日志」里）。"""
    html = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta http-equiv="refresh" content="0;url=盘后简报.html">
<meta name="viewport" content="width=device-width,initial-scale=1.0"><title>A股盘后简报 · 跳转</title></head>
<body style="font:14px/1.7 system-ui,'Microsoft YaHei',sans-serif;padding:36px;color:#2d2b26;background:#f7f5ef">
<p>盘后简报已改为<b>单页常驻</b>（每次原地更新，不再生成每日 HTML）。</p>
<p>正在跳转… 若未自动跳转，请点击 <a href="盘后简报.html">打开最新盘后简报</a>（最新交易日 {latest}）。</p>
</body></html>'''
    (OUT / "index.html").write_text(html, encoding="utf-8")

def compute_audit():
    entries = []
    preds = sorted((OUT / "predictions").glob("*.json"))
    for i in range(1, len(preds)):
        d = preds[i].stem
        dfp = OUT / "data" / f"{d}.json"
        if not dfp.exists():
            continue
        try:
            data = json.loads(dfp.read_text(encoding="utf-8"))
            prev = json.loads(preds[i - 1].read_text(encoding="utf-8"))
        except Exception:
            continue
        r = score_prediction(prev, data)
        if not r:
            continue
        hits = sum(1 for x in r["items"] if x["hit"])
        by_type = {}
        for it in r["items"]:
            t = it["type"]
            g = by_type.setdefault(t, {"n": 0, "hit": 0})
            g["n"] += 1; g["hit"] += 1 if it["hit"] else 0
        entries.append({"date": d, "prev_date": r["prev_date"], "hit_rate": r["hit_rate"],
                        "by_type": by_type,
                        "weighted": r["weighted"], "coverage": r["coverage"],
                        "confidence": prev.get("confidence"), "hits": hits, "items": len(r["items"]),
                        "dir_hit": r.get("direction_hit"), "dir_conf": r.get("dir_conf"),
                        "pred_sha": r.get("pred_sha")})
    return entries

def rule_panic(data):
    """规则版恐慌分（0-100，越高越恐慌）；correction JSON 有 Claude 打分时仅作对照。"""
    b = data.get("breadth") or {}
    r = data.get("regime") or {}
    score, factors = 50, []
    ap = data.get("amount_percentile")
    if ap is not None:
        pts = 30 if ap < 10 else (20 if ap < 25 else (10 if ap < 40 else (0 if ap < 60 else (-10 if ap < 80 else -20))))
        score += pts
        factors.append({"factor": "成交额分位", "value": f"{ap}%", "pts": pts})
    ratio = b.get("ratio")
    if ratio is not None:
        pts = 20 if ratio < 0.5 else (10 if ratio < 0.8 else (0 if ratio <= 1.5 else (-10 if ratio <= 2.5 else -20)))
        score += pts
        factors.append({"factor": "涨跌比", "value": f"{ratio}", "pts": pts})
    zb = b.get("zb_rate")
    if zb is not None:
        pts = 20 if zb > 40 else (10 if zb > 30 else (0 if zb >= 20 else -10))
        score += pts
        factors.append({"factor": "炸板率", "value": f"{zb}%", "pts": pts})
    zt = b.get("zt")
    if zt is not None:
        pts = 15 if zt < 40 else (8 if zt < 60 else (0 if zt <= 120 else (-10 if zt <= 200 else -20)))
        score += pts
        factors.append({"factor": "涨停家数", "value": f"{zt}", "pts": pts})
    label = r.get("label")
    if label:
        pts = {"防守/退潮": 25, "震荡偏弱": 15, "震荡": 0, "震荡偏强": -10, "进攻": -15}.get(label, 0)
        score += pts
        factors.append({"factor": "市场状态", "value": label, "pts": pts})
    margin = data.get("margin")
    if margin and margin.get("zdf") is not None:
        m = margin["zdf"]
        pts = 10 if m < -3 else (5 if m < 0 else (-5 if m <= 3 else -10))
        score += pts
        factors.append({"factor": "两融余额环比", "value": f"{m:+.2f}%", "pts": pts})
    score = max(0, min(100, round(score)))
    plabel = "极度恐慌" if score >= 80 else ("恐慌" if score >= 60 else ("中性" if score >= 40 else ("偏乐观" if score >= 20 else "贪婪")))
    return {"score": score, "label": plabel, "factors": factors, "source": "规则估算"}

def build_upcoming_events(data, days=90):
    """未来 90 天跟踪池解禁事件（仅最新日抓取并缓存到 events/，历史日只读缓存）。"""
    date = data.get("date")
    if not date:
        return []
    cdir = OUT / "events"
    cdir.mkdir(exist_ok=True)
    cf = cdir / f"{date}_{days}.json"
    if cf.exists():
        try:
            return json.loads(cf.read_text(encoding="utf-8"))
        except Exception:
            pass
    if not data.get("is_latest"):
        return []
    try:
        d0 = datetime.strptime(date, "%Y-%m-%d")
        start = (d0 + timedelta(days=1)).strftime("%Y-%m-%d")
        end = (d0 + timedelta(days=days)).strftime("%Y-%m-%d")
        j = get_json("https://datacenter-web.eastmoney.com/api/data/v1/get", {
            "reportName": "RPT_LIFT_STAGE", "columns": "ALL",
            "filter": f"(FREE_DATE>='{start}')(FREE_DATE<='{end}')",
            "pageNumber": "1", "pageSize": "500",
            "sortColumns": "FREE_DATE", "sortTypes": "1",
            "source": "WEB", "client": "WEB"}, timeout=20)
        rows = (j.get("result") or {}).get("data") or []
    except Exception:
        return []
    pool = load_pool()
    pri = {}
    for x in pool:
        g = x.get("group")
        pri[str(x.get("code"))] = 0 if g == "持仓" else (1 if g == "关注" else 2)
    out, seen = [], set()
    for x in rows:
        code = str(x.get("SECURITY_CODE") or "")
        if code not in pri:
            continue
        key = (code, str(x.get("FREE_DATE"))[:10], x.get("FREE_SHARES_TYPE"))
        if key in seen:
            continue
        seen.add(key)
        cap = num(x.get("LIFT_MARKET_CAP")) / 1e4  # 万元 → 亿元
        ratio = num(x.get("TOTAL_RATIO")) * 100
        out.append({"date": str(x.get("FREE_DATE"))[:10], "code": code,
                    "name": x.get("SECURITY_NAME_ABBR") or code,
                    "type": x.get("FREE_SHARES_TYPE") or "限售解禁",
                    "cap": round(cap, 2), "ratio": round(ratio, 2),
                    "group": "持仓" if pri[code] == 0 else "关注"})
    out.sort(key=lambda z: (z["date"], pri.get(z["code"], 9)))
    out = out[:6]
    try:
        cf.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return out

def build_portfolio_impact(data):
    """持仓影响：逐只给出动作/理由/止损位，供总览页「📌 持仓影响」与跟踪池使用。"""
    holds = [x for x in (data.get("stocks") or []) if x.get("group") == "持仓"]
    if not holds:
        return None
    items = []
    for x in holds:
        close = x.get("close") or 0
        ma20 = x.get("ma20") or close
        ma60 = x.get("ma60") or close
        ret5 = x.get("ret5") or 0
        ret20 = x.get("ret20") or 0
        pnl = x.get("pnl")
        events = x.get("events") or []
        risk_event = any(any(k in e for k in ("减持", "解禁", "立案", "处罚", "问询", "质押", "风险")) for e in events)
        ret_today = x.get("ret") or 0
        if risk_event:
            action, tone, why = "事件窗·控仓", "warn", f"公告事件：{events[0][:40]}"
        elif close < ma60 * 0.995:
            if ret_today > 0:
                action, tone, why = "破MA60·反抽减仓", "warn", f"仍低于60日线 {ma60:.2f}，今日反抽{ret_today:+.1f}%，反抽不过则减"
            else:
                action, tone, why = "破MA60·纪律减仓", "risk", f"跌破60日线 {ma60:.2f}，按纪律先减半"
        elif close < ma20 * 0.995 and ret5 < -2:
            action, tone, why = ("MA20下方·反抽降仓" if ret_today > 0 else "跌破MA20·降仓"), "risk", f"跌破20日线 {ma20:.2f}，5日{ret5:+.1f}%"
        elif pnl is not None and pnl <= -10:
            action, tone, why = "浮亏>10%·审视止损", "risk", f"成本 {x.get('cost')}，浮盈 {pnl:+.1f}%"
        elif x.get("status") in ("强势", "放量突破") and ret20 > 8:
            action, tone, why = "强势·移动止盈", "ok", f"20日{ret20:+.1f}%，以MA20 {ma20:.2f} 为移动止盈"
        elif close >= ma20:
            action, tone, why = "持有（结构未破）", "flat", f"站上MA20 {ma20:.2f}，5日{ret5:+.1f}%"
        else:
            action, tone, why = "观察·等收复MA20", "flat", f"MA20 {ma20:.2f} 下方，等放量收复"
        stop = ma20 if close >= ma20 else (ma60 if close >= ma60 else round(close * 0.95, 2))
        items.append({"code": x.get("code"), "name": x.get("name"), "close": close,
                      "ret": x.get("ret"), "ret5": ret5, "ret20": ret20,
                      "pnl": pnl, "status": x.get("status"), "action": action, "tone": tone,
                      "why": why, "stop": round(float(stop), 2), "ma20": round(ma20, 2),
                      "ma60": round(ma60, 2), "events": events[:2]})
    items.sort(key=lambda z: {"risk": 0, "warn": 1, "flat": 2, "ok": 3}.get(z["tone"], 2))
    n = len(items)
    avg_ret = sum((x.get("ret") or 0) for x in items) / n
    up_n = sum(1 for x in items if (x.get("ret") or 0) > 0)
    below = sum(1 for x in items if x["close"] < x["ma20"])
    pn = [x for x in items if x.get("pnl") is not None]
    avg_pnl = sum(x["pnl"] for x in pn) / len(pn) if pn else None
    need = [x for x in items if x["tone"] in ("risk", "warn")]
    summary = (f"持仓 {n} 只，当日平均 {avg_ret:+.2f}%（{up_n} 涨 / {n - up_n} 跌），"
               f"{below} 只跌破MA20，{len(need)} 只需要动作")
    if pn:
        summary += f"；按成本均值浮盈 {avg_pnl:+.1f}%"
    if need:
        summary += "。优先处理：" + "、".join(f"{x['name']}（{x['action']}）" for x in need[:3])
    else:
        summary += "。无强制减仓信号，按计划持有。"
    try:
        src_mtime = datetime.fromtimestamp(HOLDINGS.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except Exception:
        src_mtime = ""
    return {"count": n, "avg_ret": round(avg_ret, 2), "up": up_n, "down": n - up_n,
            "below_ma20": below, "avg_pnl": round(avg_pnl, 2) if avg_pnl is not None else None,
            "need_action": len(need), "summary": summary, "items": items,
            "source": "持仓追踪/holdings.json", "source_mtime": src_mtime}

POLICY_KW = ("央行", "人民银行", "证监会", "国常会", "国务院常务", "财政部", "发改委", "汇金",
             "中央汇金", "降准", "降息", "平准", "再贷款", "回购增持", "稳市场", "稳定股市",
             "活跃资本市场", "中长期资金", "SFISF", "互换便利", "增持再贷款", "逆回购",
             "MLF", "LPR", "专项债", "国债")
POLICY_NEG = ("立案", "处罚", "问询", "减持", "调查", "违规", "违约", "收紧", "加息", "退市", "风险警示")

def build_policy_timeline(date, merged_news):
    """护盘政策时间线：从当日及历史 data/news 缓存中抽取政策类快讯，按日期汇总（不编造）。"""
    rows, seen = [], set()

    def add(n, d):
        title = n.get("title") or ""
        if not title or title in seen:
            return
        if any(k in title for k in POLICY_NEG) or not any(k in title for k in POLICY_KW):
            return
        seen.add(title)
        t = n.get("time") or ""
        dd = t[:10] if re.match(r"\d{4}-\d{2}-\d{2}", t) else d
        rows.append({"date": dd, "measure": title, "effect": (n.get("effect") or "")[:80],
                     "src": n.get("src") or ""})

    for n in merged_news or []:
        add(n, date)
    for fp in sorted((OUT / "data").glob("20*.json")):
        d = fp.stem
        if d > date or d < "2026-06-01":
            continue
        try:
            old = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in (old.get("auto_news") or []):
            add(n, d)
    for fp in sorted((OUT / "news").glob("20*.json")):
        d = fp.stem
        if d > date or d < "2026-06-01":
            continue
        try:
            old = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for n in old:
            add(n, d)
    rows.sort(key=lambda x: x["date"])
    return rows[-6:]

HISTORY_COMPS = [
    {"period": "2007-05-30", "market": "牛市中途", "dd": -21.5, "days": 40,
     "policy": "印花税上调", "note": "政策引发急跌，约1个月后V型修复"},
    {"period": "2015-06", "market": "牛市终结", "dd": -45.0, "days": 74,
     "policy": "救市组合拳", "note": "杠杆牛破位，政策底后仍有二次探底"},
    {"period": "2019-04", "market": "牛市中途", "dd": -13.2, "days": 55,
     "policy": "政策正常化", "note": "估值修复后的技术性回撤，结构行情延续"},
    {"period": "2020-03", "market": "外部冲击", "dd": -14.6, "days": 22,
     "policy": "全球宽松", "note": "疫情冲击快速下跌，流动性宽松后V型反转"},
    {"period": "2024-01", "market": "熊市末段", "dd": -12.4, "days": 30,
     "policy": "汇金增持/降准", "note": "流动性螺旋后政策底，随后震荡筑底"},
]

def auto_correction(data, merged_news):
    """无 Claude correction 文件时的规则增强定性：阶段/依据/右侧确认/历史对照/政策时间线。"""
    corr = data.get("correction_auto") or []
    sh = next((x for x in corr if x["name"] == "上证指数"), corr[0] if corr else None)
    if not sh:
        return {}
    ind = next((x for x in (data.get("indices") or []) if x["code"] == "1.000001"), None)
    if not ind:
        return {}
    dd = sh.get("dd_pct") or 0
    maxdd = sh.get("max_dd_pct")
    days = sh.get("days_from_high")
    ap = data.get("amount_percentile")
    regime = (data.get("regime") or {}).get("label") or "—"
    b = data.get("breadth") or {}
    zt, zbr = b.get("zt"), b.get("zb_rate")
    close, ma20, ma60 = ind["close"], ind["ma20"], ind["ma60"]
    if close >= ma20 and dd > -12:
        phase = "修复初期"
    elif dd <= -20 or (dd <= -15 and (ap is None or ap < 25)):
        phase = "调整末段 / 筑底区"
    elif dd <= -10:
        phase = "调整中段"
    elif dd < -5:
        phase = "调整初段"
    else:
        phase = "高位震荡"
    mg = (data.get("margin") or {}).get("zdf")
    phase_note = (f"上证自 {sh.get('high_date')} 高点 {sh.get('high')} 回撤 {dd:.1f}%（最深 {maxdd}%），已 {days} 个交易日；"
                  f"成交额分位 P{ap if ap is not None else '—'}、情绪「{regime}」、两融环比 "
                  f"{f'{mg:+.2f}%' if mg is not None else '—'}。"
                  f"{'量能已萎缩，具备筑底特征但仍需右侧确认' if (ap is not None and ap < 25) else '量能尚未明显萎缩，磨底或反复'}")
    tr = data.get("amount_trend") or []
    den20 = sum(x["amount"] for x in tr[-20:]) / min(len(tr), 20) / 1e8 if tr else 0
    amt_cur = (data.get("total_amount") or 0) / 1e8
    right = []
    if den20:
        right.append(f"成交额回升至 {den20 * 1.25:.0f}亿以上（较20日均量+25%；当前 {amt_cur:.0f}亿）")
    right.append(f"上证站稳 MA20 {ma20:.0f} 且 3 个交易日不破")
    right.append(f"涨停家数回到 80 家以上、炸板率降至 25% 以下（当前 {zt if zt is not None else '—'} 家 / {zbr if zbr is not None else '—'}%）")
    right_txt = "；".join(f"{'①②③④⑤'[i] if i < 5 else '·'}{t}" for i, t in enumerate(right))
    position_conclusion = f"判断为「{phase}」。右侧确认：{right_txt}。未满足前仓位控制在建议区间下沿，分批而非一次打满。"
    return {"cycle_phase": phase, "phase_note": phase_note, "position_conclusion": position_conclusion,
            "history_comps": HISTORY_COMPS, "policy_support": build_policy_timeline(data.get("date"), merged_news),
            "source": "规则增强"}

def build_daily_summary(data, pred=None, strat=None):
    """今日结论：把指数/量能/广度/情绪/策略/明日关键位写在同一段，避免只显示预测模板句。"""
    ind = (data.get("indices") or [{}])[0]
    b = data.get("breadth") or {}
    secs = (data.get("sectors") or {}).get("all") or []
    amt = (data.get("total_amount") or 0) / 1e8
    ap = data.get("amount_percentile")
    x20 = data.get("amount_x20")
    parts = []
    if ind:
        parts.append(f"{ind.get('name')} {ind.get('ret', 0):+.2f}% 收 {ind.get('close')}，成交 {amt:.0f}亿"
                     f"（20日均量 {x20 if x20 is not None else '—'} 倍、分位 P{ap if ap is not None else '—'}）")
    if b:
        parts.append(f"涨跌 {b.get('up', 0)}/{b.get('down', 0)}，涨停 {b.get('zt', '—')}/跌停 {b.get('dt', '—')}/炸板 {b.get('zb', '—')}")
    if secs:
        parts.append(f"{secs[0]['name']}领涨、{secs[-1]['name']}领跌")
    rg = (data.get("regime") or {}).get("label")
    if rg:
        parts.append(f"市场状态「{rg}」")
    text = "；".join(parts) + "。"
    if strat:
        text += f"策略：{strat.get('cycle')}，建议权益 {strat.get('position')}、现金 {strat.get('cash')}（{strat.get('action')}）。"
    if pred and pred.get("index"):
        pi = pred["index"]
        dir_txt = {"up": "偏多", "down": "偏空", "flat": "震荡"}.get(pi.get("dir"), "—")
        text += (f"明日{dir_txt}（{pi['probs']['up']:.0%}/{pi['probs']['flat']:.0%}/{pi['probs']['down']:.0%}），"
                 f"区间 {pi['range'][0]:.0f}–{pi['range'][1]:.0f}，支撑 {pi['support']:.0f}、压力 {pi['resistance']:.0f}；")
        if pred.get("rotation_path"):
            text += f"{pred['rotation_path']}。"
        else:
            text += "按作战计划执行。"
    return text

# ------------------------------------------------------------------ 投资日志（单页常驻 + 每日记录沉淀）
JOURNAL_DIR = OUT / "journal"
LIVING_HTML = OUT / "盘后简报.html"


def _journal_load(date):
    try:
        fp = JOURNAL_DIR / f"{date}.json"
        if fp.exists():
            return json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def build_journal_entry(date, data, pred):
    """把当日行情/判断/建议/策略/持仓动作/盘后热点压缩成一条可复盘的日志。"""
    b = data.get("breadth") or {}
    inds = [{"name": x.get("name"), "close": x.get("close"), "ret": x.get("ret")}
            for x in (data.get("indices") or [])]
    secs = (data.get("sectors") or {}).get("all") or []
    top = [{"name": s.get("name"), "ret": s.get("ret"), "zt": s.get("zt")} for s in secs[:5]]
    bottom = [{"name": s.get("name"), "ret": s.get("ret")} for s in secs[-5:]]
    names = {str(x.get("code")): x.get("name") for x in (data.get("stocks") or [])}

    def nm(v):
        if isinstance(v, str):
            return names.get(v, v)
        if isinstance(v, dict):
            return v.get("name") or names.get(str(v.get("code")), v.get("code") or "")
        return ""

    judgment = advice = None
    if pred:
        pi = pred.get("index") or {}
        judgment = {
            "dir": pi.get("dir"), "probs": pi.get("probs"), "range": pi.get("range"),
            "support": pi.get("support"), "support_basis": pi.get("support_basis"),
            "resistance": pi.get("resistance"), "resistance_basis": pi.get("resistance_basis"),
            "conf": pred.get("confidence", pi.get("conf")),
            "summary": pred.get("summary"), "style": pred.get("style"),
            "rotation_path": pred.get("rotation_path"),
            "scenarios": pred.get("scenarios") or [],
            "invalidation": pred.get("invalidation"),
        }
        ps = pred.get("sectors") or {}
        stp = pred.get("stocks") or {}
        advice = {
            "sectors_bull": [nm(x) for x in (ps.get("bull") or [])],
            "sectors_bear": [nm(x) for x in (ps.get("bear") or [])],
            "stocks_watch": [nm(x) for x in (stp.get("watch") or [])],
            "stocks_avoid": [nm(x) for x in (stp.get("avoid") or [])],
            "action_plan": pred.get("action_plan") or [],
            "tomorrow_watch": pred.get("tomorrow_watch") or [],
        }
    ms = data.get("market_strategy") or {}
    ms_sec = ms.get("sectors") or {}
    strategy = {
        "cycle": ms.get("cycle"), "score": ms.get("score"),
        "position": ms.get("position"), "cash": ms.get("cash"),
        "action": ms.get("action"), "heat": ms.get("heat"),
        "over": [x.get("name") for x in (ms_sec.get("over") or [])],
        "under": [x.get("name") for x in (ms_sec.get("under") or [])],
    } if ms else None
    pi = data.get("portfolio_impact") or {}
    portfolio = [{"name": x.get("name"), "code": x.get("code"), "ret": x.get("ret"),
                  "action": x.get("action"), "why": x.get("why"), "stop": x.get("stop")}
                 for x in (pi.get("items") or [])]
    pc = data.get("postclose") or {}
    postclose = [{"time": x.get("time"), "title": x.get("title"), "tag": x.get("tag"),
                  "kind": x.get("kind")} for x in (pc.get("events") or [])[:5]]
    if not postclose:
        postclose = [{"time": x.get("time"), "title": x.get("title"), "tag": x.get("tag"), "kind": "快讯"}
                     for x in (data.get("auto_news") or [])[:3]]
    entry = {
        "date": date,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "summary": data.get("summary") or "",
        "market": {
            "indices": inds,
            "total_amount": data.get("total_amount"),
            "amount_x20": data.get("amount_x20"),
            "amount_percentile": data.get("amount_percentile"),
            "breadth": {k: b.get(k) for k in ("up", "down", "flat", "ratio", "zt", "dt", "zb",
                                              "seal_rate", "zb_rate", "max_board", "scope")},
            "regime": data.get("regime"),
            "top_sectors": top, "bottom_sectors": bottom,
        },
        "judgment": judgment,
        "advice": advice,
        "strategy": strategy,
        "portfolio": portfolio,
        "postclose": postclose,
    }
    old = _journal_load(date)
    if old.get("outcome"):
        entry["outcome"] = old["outcome"]
    return entry


def journal_save(entry):
    try:
        JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
        fp = JOURNAL_DIR / f"{entry['date']}.json"
        fp.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:
        print("[journal] save fail", e)


def journal_apply_outcome(retro, scored_on):
    """用次日数据给上一日预测打分，回填到该日日志。"""
    if not retro or not retro.get("prev_date"):
        return
    entry = _journal_load(retro["prev_date"])
    if not entry:
        return
    entry["outcome"] = {
        "scored_on": scored_on,
        "hit_rate": retro.get("hit_rate"),
        "direction_hit": retro.get("direction_hit"),
        "weighted": retro.get("weighted"),
        "brier": retro.get("brier"),
        "coverage": retro.get("coverage"),
        "items": retro.get("items") or [],
        "lessons": retro.get("lessons") or [],
    }
    entry["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    journal_save(entry)


def journal_load_recent(n=45):
    try:
        files = sorted(JOURNAL_DIR.glob("20*.json"), reverse=True)[:n]
        out = []
        for fp in files:
            try:
                out.append(json.loads(fp.read_text(encoding="utf-8")))
            except Exception:
                continue
        return out
    except Exception:
        return []


def journal_write_md():
    """滚动生成《投资日志.md》：给人和 Claude 的复盘素材。"""
    try:
        entries = []
        for fp in sorted(JOURNAL_DIR.glob("20*.json")):
            try:
                entries.append(json.loads(fp.read_text(encoding="utf-8")))
            except Exception:
                continue
        if not entries:
            return
        done = [e for e in entries if (e.get("outcome") or {}).get("hit_rate") is not None]
        avg = round(sum(e["outcome"]["hit_rate"] for e in done) / len(done), 1) if done else None
        dirs = [e["outcome"].get("direction_hit") for e in done if e["outcome"].get("direction_hit") is not None]
        dir_pct = round(sum(1 for x in dirs if x) / len(dirs) * 100, 1) if dirs else None
        lines = ["# A股盘后投资日志", "",
                 "> 自动记录每日行情 / 判断 / 交易建议 / 策略 / 收盘验证，用于复盘与经验沉淀。",
                 f"> 更新：{datetime.now().strftime('%Y-%m-%d %H:%M')} · 共 {len(entries)} 个交易日 · 已复盘 {len(done)} 天"
                 + (f" · 平均命中 {avg}%" if avg is not None else "")
                 + (f" · 方向命中 {dir_pct}%" if dir_pct is not None else ""),
                 "> 数据：data/YYYY-MM-DD.json · 预测：predictions/YYYY-MM-DD.json · 页面：盘后简报.html（单页常驻）", ""]
        weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        for e in reversed(entries):
            d = e.get("date") or ""
            try:
                wd = weekdays[datetime.strptime(d, "%Y-%m-%d").weekday()]
            except Exception:
                wd = ""
            m = e.get("market") or {}
            b = m.get("breadth") or {}
            inds = m.get("indices") or []
            ix = inds[0] if inds else {}
            amt = m.get("total_amount")
            amt_txt = f"{amt / 1e8:.0f}亿" if isinstance(amt, (int, float)) else "—"
            top = "、".join(f'{x.get("name")}{x.get("ret") or 0:+.1f}%' for x in (m.get("top_sectors") or [])[:3])
            bottom = "、".join(f'{x.get("name")}{x.get("ret") or 0:+.1f}%' for x in (m.get("bottom_sectors") or [])[-2:])
            lines.append(f"## {d} {wd}")
            lines.append(f"- **市场**：{ix.get('name', '—')} {ix.get('ret') or 0:+.2f}% · 成交 {amt_txt} · "
                         f"涨跌 {b.get('up', '—')}/{b.get('down', '—')} · 涨停 {b.get('zt', '—')} / 跌停 {b.get('dt', '—')} / 炸板 {b.get('zb', '—')} · 最高 {b.get('max_board', '—')}板 · 状态 {(m.get('regime') or {}).get('label', '—')}")
            lines.append(f"- **板块**：领涨 {top or '—'}；领跌 {bottom or '—'}")
            s = e.get("strategy") or {}
            if s:
                lines.append(f"- **策略**：{s.get('cycle', '—')} · 评分 {s.get('score', '—')} · 权益 {s.get('position', '—')} · 现金 {s.get('cash', '—')} · 操作 {s.get('action', '—')}")
            j = e.get("judgment") or {}
            if j:
                pr = j.get("probs") or {}
                prob_txt = (f"涨{round((pr.get('up') or 0) * 100)}/平{round((pr.get('flat') or 0) * 100)}/跌{round((pr.get('down') or 0) * 100)}"
                            if pr else "—")
                rng = j.get("range") or []
                lines.append(f"- **判断**：明日{'看多' if j.get('dir') == 'up' else ('看空' if j.get('dir') == 'down' else '震荡')}（{prob_txt}）"
                             f" · 区间 {rng[0] if len(rng) > 0 else '—'}–{rng[1] if len(rng) > 1 else '—'}"
                             f" · 支撑 {j.get('support')}({j.get('support_basis') or ''}) / 压力 {j.get('resistance')}({j.get('resistance_basis') or ''})"
                             f" · 置信 {round((j.get('conf') or 0) * 100)}%")
            a = e.get("advice") or {}
            if a.get("action_plan"):
                lines.append("- **交易建议**：")
                for i, x in enumerate(a["action_plan"][:4], 1):
                    lines.append(f"  {i}. {x}")
            pf = e.get("portfolio") or []
            if pf:
                lines.append("- **持仓动作**：" + "；".join(
                    f'{x.get("name")} {x.get("action")}（{x.get("stop")}）' for x in pf[:10]))
            pc = e.get("postclose") or []
            if pc:
                lines.append("- **盘后热点**：" + "；".join((x.get("title") or "")[:42] for x in pc[:3]))
            o = e.get("outcome")
            if o:
                lines.append(f"- **收盘验证**（{o.get('scored_on', '')}）：方向 {'✅' if o.get('direction_hit') else '❌'} · "
                             f"命中 {o.get('hit_rate')}% · Brier {o.get('brier')}")
                for x in (o.get("lessons") or [])[:3]:
                    lines.append(f"  - 教训：{x}")
            else:
                lines.append("- **收盘验证**：待次日复盘")
            lines.append("")
        (OUT / "投资日志.md").write_text("\n".join(lines), encoding="utf-8")
    except Exception as e:
        print("[journal] md fail", e)


def journal_rebuild_all():
    """离线回填：扫描 data/ 与 predictions/ 重建全部日志（不联网、不渲染）。"""
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    datas = {}
    for fp in sorted((OUT / "data").glob("20*.json")):
        try:
            datas[fp.stem] = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
    preds = {}
    for fp in sorted((OUT / "predictions").glob("20*.json")):
        try:
            preds[fp.stem] = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
    dates = sorted(datas)
    for i, d in enumerate(dates):
        entry = build_journal_entry(d, datas[d], preds.get(d))
        nxt = dates[i + 1] if i + 1 < len(dates) else None
        if preds.get(d) and nxt:
            try:
                retro = score_prediction(preds[d], datas[nxt])
                entry["outcome"] = {
                    "scored_on": nxt, "hit_rate": retro.get("hit_rate"),
                    "direction_hit": retro.get("direction_hit"),
                    "weighted": retro.get("weighted"), "brier": retro.get("brier"),
                    "coverage": retro.get("coverage"),
                    "items": retro.get("items") or [], "lessons": retro.get("lessons") or [],
                }
            except Exception:
                pass
        journal_save(entry)
    journal_write_md()
    done = len([1 for d in dates if preds.get(d) and d != dates[-1]])
    print(f"[journal] rebuilt {len(dates)} entries ({done} scored) -> {JOURNAL_DIR}")
    print(f"[journal] markdown -> {OUT / '投资日志.md'}")


def finalize(date, data):
    pred_file = OUT / "predictions" / f"{date}.json"
    if pred_file.exists():
        try:
            pred = json.loads(pred_file.read_text(encoding="utf-8"))
        except Exception:
            pred = predict(data) if INDEX_SERIES.get("1.000001") else None
    else:
        if not INDEX_SERIES.get("1.000001"):
            return None
        pred = predict(data)
        if pred:
            pred_file.write_text(json.dumps(pred, ensure_ascii=False, indent=2), encoding="utf-8")
    prev_files = sorted([p for p in (OUT / "predictions").glob("*.json") if p.stem < date])
    prev = None
    if prev_files:
        try:
            prev = json.loads(prev_files[-1].read_text(encoding="utf-8"))
        except Exception:
            prev = None
    retro = score_prediction(prev, data) if prev else None
    audit = compute_audit()
    (OUT / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    if retro:
        tot = sum(x.get("items", 1) for x in audit) or 1
        hits = sum(x.get("hits", 0) for x in audit)
        retro["cumulative"] = {"days": len(audit),
                               "hit_rate": round(hits / tot * 100, 1) if audit else 0,
                               "weighted": round(sum(x["weighted"] * x.get("items", 1) for x in audit) / tot, 1) if audit else 0}
    data["audit"] = audit
    news_file = OUT / "news" / f"{date}.json"
    manual = []
    if news_file.exists():
        try:
            manual = json.loads(news_file.read_text(encoding="utf-8"))
        except Exception:
            manual = []
    auto = data.get("auto_news") or []
    merged, seen_t = [], set()
    for x in manual + auto:
        t = x.get("title") or ""
        if t and t not in seen_t:
            seen_t.add(t); merged.append(x)
    if merged:
        data["news"] = merged[:12]
    elif date == "2026-11-02":
        data["news"] = NEWS
    else:
        data["news"] = []
    # 调整分析：Claude 文件优先；缺失时规则增强自动补全（阶段/依据/右侧确认/历史对照/政策时间线）
    corr_file = OUT / "correction" / f"{date}.json"
    corr = None
    if corr_file.exists():
        try:
            corr = json.loads(corr_file.read_text(encoding="utf-8"))
        except Exception:
            corr = None
    auto_corr = auto_correction(data, merged)
    if data.get("correction_auto") or corr or auto_corr:
        base = dict(auto_corr or {})
        for k, v in (corr or {}).items():
            if v in (None, "", [], {}) and k in base:
                continue
            base[k] = v
        data["correction"] = base
        data["correction"]["rule_panic"] = rule_panic(data)
    # 持仓影响：每份报告自动生成，不依赖 Claude
    data["portfolio_impact"] = build_portfolio_impact(data)
    # 未来 45 天跟踪池解禁事件（最新日抓取并缓存，历史日只读缓存）
    data["upcoming_events"] = build_upcoming_events(data)
    # 今日结论：综合当日盘面 + 策略 + 明日关键位，避免只显示预测模板句
    data["summary"] = build_daily_summary(data, pred, data.get("market_strategy"))
    # 投资日志：写当日记录 → 回填前一日验证 → 滚动 markdown（单页常驻，不再产出每日 HTML）
    try:
        if pred:
            journal_save(build_journal_entry(date, data, pred))
        if retro:
            journal_apply_outcome(retro, date)
        data["journal_recent"] = journal_load_recent(45)
        journal_write_md()
    except Exception as e:
        print("[journal] fail", e)
    dates = sorted([p.stem for p in JOURNAL_DIR.glob("20*.json")])
    if date not in dates:
        dates.append(date); dates.sort()
    return render(data, dates, retro, pred)

def refresh_archive_links():
    """把最新报告日期列表回写到所有已生成页面的侧栏，避免历史页看不到新归档。"""
    files = sorted(OUT.glob("20*.html"))
    dates = [p.stem for p in files]
    if not dates:
        return
    ds = json.dumps(dates, ensure_ascii=False)
    pat = re.compile(r"const DATES = \[[^\]]*\];")
    updated = 0
    for fp in files:
        try:
            txt = fp.read_text(encoding="utf-8")
        except Exception:
            continue
        new, n = pat.subn(f"const DATES = {ds};", txt, count=1)
        if n and new != txt:
            fp.write_text(new, encoding="utf-8")
            updated += 1
    if updated:
        print("archive links refreshed", updated)

def lint_prediction(date):
    pf = OUT / "predictions" / f"{date}.json"
    df = OUT / "data" / f"{date}.json"
    if not pf.exists():
        print("FAIL: prediction missing", pf); return False
    if not df.exists():
        print("FAIL: data missing", df); return False
    pred = json.loads(pf.read_text(encoding="utf-8"))
    data = json.loads(df.read_text(encoding="utf-8"))
    errs = []
    idx = pred.get("index") or {}
    if idx.get("dir") not in ("up", "flat", "down"):
        errs.append("index.dir 必须是 up/flat/down")
    pr = idx.get("probs")
    if pr:
        if set(pr) != {"up", "flat", "down"}:
            errs.append("index.probs 必须包含 up/flat/down")
        elif abs(sum(float(pr[k]) for k in pr) - 1) > 0.02:
            errs.append(f"index.probs 之和={sum(pr.values()):.2f}，应为1")
        elif max(pr, key=pr.get) != idx.get("dir"):
            errs.append("index.dir 必须等于 probs 的 argmax")
    rng = idx.get("range") or [0, 0]
    if not (isinstance(rng, list) and len(rng) == 2 and rng[0] < rng[1]):
        errs.append("index.range 必须为 [lo, hi] 且 lo<hi")
    if not (idx.get("support") is not None and idx.get("resistance") is not None and idx["support"] < idx["resistance"]):
        errs.append("support 必须小于 resistance")
    conf = pred.get("confidence", idx.get("conf", 0))
    if not (0.5 <= float(conf) <= 1.0):
        errs.append("confidence 必须在 0.5–1.0")
    sec_names = {re.sub(r"[ⅡⅢⅣIV]+$", "", x["name"]) for x in data.get("sectors", {}).get("all", [])}
    for side in ("bull", "bear"):
        for v in pred.get("sectors", {}).get(side, []):
            n = v if isinstance(v, str) else v.get("name", "")
            if re.sub(r"[ⅡⅢⅣIV]+$", "", n) not in sec_names:
                errs.append(f"板块不存在：{n}")
    codes = {x.get("code") for x in load_pool()}
    for side in ("watch", "avoid"):
        for v in pred.get("stocks", {}).get(side, []):
            c = v if isinstance(v, str) else v.get("code", "")
            if c not in codes:
                errs.append(f"个股不在核心池：{c}")
    sc = pred.get("scenarios") or []
    if sc:
        ssum = sum(float(x.get("prob", 0)) for x in sc)
        if abs(ssum - 1) > 0.02:
            errs.append(f"情景概率之和={ssum:.2f}，应为1")
        for x in sc:
            if float(x.get("prob", 0)) < 0.05:
                errs.append(f"情景 {x.get('name')} 概率过低")
    # v3 前瞻字段：Claude 手写预测必须给出可执行的计划与关注清单
    if pred.get("version", 2) >= 3:
        if len(pred.get("action_plan") or []) < 3:
            errs.append("v3 预测需至少 3 条 action_plan（条件化买卖指令）")
        if len(pred.get("tomorrow_watch") or []) < 3:
            errs.append("v3 预测需至少 3 条 tomorrow_watch（事件/情绪/量能关注）")
        if not pred.get("rotation_path"):
            errs.append("v3 预测需给出 rotation_path（轮动路径）")
        for x in sc:
            if not x.get("playbook"):
                errs.append(f"情景 {x.get('name')} 缺少 playbook（触发后的操作剧本）")
    if errs:
        print("LINT FAIL:")
        for e in errs: print(" -", e)
        return False
    print("LINT PASS:", date)
    return True

def rebalance():
    audit = []
    try:
        audit = json.loads((OUT / "audit.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    if len(audit) < 20:
        print(f"REBALANCE SKIP: 样本 {len(audit)} 天 < 20，仅观察，不调权重")
        return
    agg = {}
    for e in audit:
        for t, g in (e.get("by_type") or {}).items():
            a = agg.setdefault(t, {"n": 0, "hit": 0})
            a["n"] += g.get("n", 0); a["hit"] += g.get("hit", 0)
    w = load_weights()
    mapping = {"指数方向": "direction", "区间": "range", "支撑": "level", "压力": "level"}
    for t, a in agg.items():
        key = mapping.get(t) or ("sector" if t.endswith("板块") else "stock")
        if a["n"] < 5:
            continue
        hit = a["hit"] / a["n"]
        target = max(0.5, min(3.0, 0.5 + 2 * hit))
        w[key] = round(w[key] * 0.7 + target * 0.3, 2)
    w["updated"] = datetime.now().strftime("%Y-%m-%d")
    (OUT / "weights.json").write_text(json.dumps(w, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REBALANCED", w)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "predictions").mkdir(exist_ok=True)
    (OUT / "correction").mkdir(exist_ok=True)
    data_only = "--data-only" in sys.argv
    render_only = "--render-only" in sys.argv
    lint_only = "--lint" in sys.argv
    rebalance_only = "--rebalance" in sys.argv
    journal_only = "--journal-only" in sys.argv
    repredict = "--repredict" in sys.argv
    args = [a for a in sys.argv[1:] if re.match(r"\d{4}-\d{2}-\d{2}", a)]
    if rebalance_only:
        rebalance(); return
    if journal_only:
        journal_rebuild_all(); return
    if lint_only:
        ok = all([lint_prediction(d) for d in sorted(args)])
        return 0 if ok else 1
    if render_only:
        for date in sorted(args):
            fp = OUT / "data" / f"{date}.json"
            if not fp.exists():
                print("skip", date, "no data cache"); continue
            data = json.loads(fp.read_text(encoding="utf-8"))
            out = finalize(date, data)
            if out: print("written", out)
        dates = sorted([p.stem for p in JOURNAL_DIR.glob("20*.json")]) or [a for a in args]
        (OUT / "reports.json").write_text(json.dumps({"dates": dates, "report": "盘后简报.html"}, ensure_ascii=False, indent=2), encoding="utf-8")
        if dates: render_index(dates, dates[-1])
        print("done", LIVING_HTML); return
    # 指数历史（一次）
    global INDEX_SERIES
    INDEX_SERIES = {}
    for secid, name, tcode in INDEXES:
        try:
            INDEX_SERIES[secid] = em_kline(secid, 160)
        except Exception as e:
            print("index kline fail", name, e); INDEX_SERIES[secid] = []
    latest_date = INDEX_SERIES["1.000001"][-1]["date"] if INDEX_SERIES["1.000001"] else datetime.now().strftime("%Y-%m-%d")
    if not args:
        args = [latest_date]
    # 板块与历史（一次，80个主要行业）；东财 clist 被拦截时切换到同花顺行业板块
    global SECTOR_SOURCE
    SECTOR_SOURCE = "em"
    boards = em_boards()[:100]
    if len(boards) < 60:
        ths = ths_boards()
        if ths:
            boards = ths[:100]
            SECTOR_SOURCE = "ths"
            print(f"[postmarket] 东财板块不可用，改用同花顺行业板块 {len(boards)} 个")
    board_hist = {}
    for b in boards:
        code = b.get("f12")
        if SECTOR_SOURCE == "ths":
            h = ths_board_kline(code, 160)
        else:
            try:
                h = em_kline("90." + code, 160)
            except Exception:
                h = []
        board_hist[code] = h
    # WAF瞬断会整批丢失板块K线 → 板块页/热力图/超配低配全空；批量补抓一次
    miss = [b.get("f12") for b in boards if not board_hist.get(b.get("f12"))]
    if miss:
        time.sleep(1.2)
        for code in miss:
            h = ths_board_kline(code, 160) if SECTOR_SOURCE == "ths" else []
            if h:
                board_hist[code] = h
        still = [c for c in miss if not board_hist.get(c)]
        print(f"[postmarket] 板块K线补抓：缺 {len(miss)} 个，仍缺 {len(still)} 个")
    # 跟踪池历史（持仓 + 关注 + 近期分析）
    pool = load_pool()
    core_hist = {}
    for item in pool:
        code = item.get("code")
        if not code:
            continue
        try:
            core_hist[code] = em_kline(em_secid(code), 160)
        except Exception:
            core_hist[code] = []
    # 沪深300成分：最新日用腾讯批量报价，历史日用等距50只样本；东财被拦截时用新浪成分清单兜底
    index_codes = []
    index_sample_hist = {}
    try:
        index_codes = em_index_constituents()
    except Exception as e:
        print("index constituents fail", e)
        index_codes = []
    if not index_codes:
        index_codes = sina_index_constituents()
        print("index constituents fallback sina:", len(index_codes))
    if index_codes:
        try:
            step = max(1, len(index_codes) // 50)
            for code, name in index_codes[::step][:50]:
                index_sample_hist[code] = em_kline(em_secid(code), 160)
        except Exception as e:
            print("index sample fail", e)
    # 全市场（仅最新日）
    market_rows = []
    if latest_date in args:
        try:
            market_rows = em_market_all()
            print("market rows", len(market_rows))
        except Exception as e:
            print("market fail", e)
        if not market_rows:
            try:
                market_rows = sina_market_all()
                print("sina market rows", len(market_rows))
            except Exception as e:
                print("sina market fail", e)
        if market_rows and len(market_rows) < 1200:
            print("sina partial too small, fallback core-pool", len(market_rows))
            market_rows = []
    # 按日期顺序生成
    for date in sorted(args):
        is_latest = (date == latest_date)
        cache = OUT / "data" / f"{date}.json"
        old = None
        if cache.exists():
            try:
                old = json.loads(cache.read_text(encoding="utf-8"))
            except Exception:
                old = None
        if old and not is_latest and old.get("data_version", 0) >= DATA_VERSION:
            data = old  # 冻结历史快照，避免重建降级
        else:
            data = build_date(date, boards, board_hist, INDEX_SERIES, core_hist, latest_date, market_rows, is_latest, pool, index_sample_hist, index_codes)
        if not data["indices"]:
            print("skip", date, "no index data"); continue
        data["market_strategy"] = compute_market_strategy(data)
        data["portfolio_impact"] = build_portfolio_impact(data)
        data["upcoming_events"] = build_upcoming_events(data)
        if repredict:
            p0 = predict(data)
            if p0:
                pf = OUT / "predictions" / f"{date}.json"
                if pf.exists():
                    bak = OUT / "predictions" / "_backup"
                    bak.mkdir(exist_ok=True)
                    (bak / f"{date}.json").write_text(pf.read_text(encoding="utf-8"), encoding="utf-8")
                pf.write_text(json.dumps(p0, ensure_ascii=False, indent=2), encoding="utf-8")
                print("repredict", date, p0.get("model"))
        pred_for_summary = None
        try:
            pf = OUT / "predictions" / f"{date}.json"
            if pf.exists():
                pred_for_summary = json.loads(pf.read_text(encoding="utf-8"))
        except Exception:
            pred_for_summary = None
        data["summary"] = build_daily_summary(data, pred_for_summary, data["market_strategy"])
        (OUT / "data").mkdir(exist_ok=True)
        (OUT / "pool_history").mkdir(exist_ok=True)
        (OUT / "pool_history" / f"{date}.json").write_text(json.dumps(data.get("stocks", []), ensure_ascii=False, indent=2), encoding="utf-8")
        trend = {}
        for fp in sorted((OUT / "pool_history").glob("20*.json"))[-10:]:
            if fp.stem > date:
                continue
            try:
                rows = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            for x in rows:
                trend.setdefault(x["code"], []).append({"date": fp.stem, "ret": x.get("ret"), "status": x.get("status")})
        data["pool_trend"] = trend
        (OUT / "data" / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if data_only:
            data_dir = OUT / "data"; data_dir.mkdir(exist_ok=True)
            (data_dir / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            pred_file = OUT / "predictions" / f"{date}.json"
            if not pred_file.exists():
                p0 = predict(data)
                if p0:
                    pred_file.write_text(json.dumps(p0, ensure_ascii=False, indent=2), encoding="utf-8")
                    data["summary"] = build_daily_summary(data, p0, data.get("market_strategy"))
                    (data_dir / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            print("data", data_dir / f"{date}.json")
            continue
        out = finalize(date, data)
        print("written", out)
    # manifest + index（单页常驻：index.html 仅跳转，历史在投资日志）
    dates = sorted([p.stem for p in JOURNAL_DIR.glob("20*.json")])
    (OUT / "reports.json").write_text(json.dumps({"dates": dates, "report": "盘后简报.html"}, ensure_ascii=False, indent=2), encoding="utf-8")
    if dates:
        render_index(dates, dates[-1])
    print("done", LIVING_HTML)

NEWS = [
 {"title":"11月首个交易日A股开门红：三大指数收涨，创业板指+1.87%，全市场超百股涨停","src":"东方财富/央广","time":"2026-11-02 15:30","tag":"市场","effect":"成交1.78万亿、放量1092亿；超4600股上涨，情绪明显修复。"},
 {"title":"央行、证监会等召集会议，研究优化股票回购增持再贷款、推动资本市场工具使用","src":"东方财富","time":"2026-11-02","tag":"政策","effect":"盘后央行公告11月3日开展SFISF操作，31家机构申报需求超1000亿元。"},
 {"title":"AI漫剧/传媒/短剧游戏爆发，传媒板块涨停30余只；AI应用端大面积涨停","src":"东方财富焦点复盘","time":"2026-11-02","tag":"产业","effect":"央视报道海外AI漫剧活跃用户超1.5亿；AI+内容成为当日最强主线。"},
 {"title":"大金融做多提振人气，国金证券、太平洋涨停；白酒超跌反弹，茅台涨3%重返1400元","src":"东方财富/新浪财经","time":"2026-11-02","tag":"板块","effect":"资金从银行/贵金属转向券商、消费与成长题材。"},
 {"title":"10月制造业PMI 49.3%，重回收缩区间；高技术制造业PMI 51.3%仍扩张","src":"统计局/媒体","time":"2026-11-01","tag":"宏观","effect":"总量偏弱、结构分化，政策预期升温；关注后续稳增长落地。"},
]

if __name__ == "__main__":
    main()
