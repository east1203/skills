#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
题材雷达 · 数据引擎

功能：
  1) 刷新题材：成分股等权指数、上证基准、均线/RSI/MACD/量比、情绪分、阶段判定、规则化投资建议、持仓交集
  2) 扫描潜在题材：同花顺概念快照 + 概念板块日K + 东财涨停池 + 市场主线，输出候选与理由
  3) 校验题材 JSON（AI 深研后由服务端调用）

数据源（均为直连、不走系统代理）：
  个股/ETF 日K : 新浪 CN_MarketData.getKLineData
  实时快照      : 腾讯 qt.gtimg.cn（补当日 bar）
  概念快照/日K  : 同花顺 gnSection / bk_<code> last.js
  涨停池        : 东财 push2ex getTopicZTPool
  市场背景      : 报告/市场主线/latest.json

用法：
  py theme_tracker.py --all
  py theme_tracker.py --theme semi_equipment
  py theme_tracker.py --scan
  py theme_tracker.py --validate 报告/题材/themes/xxx.json
  py theme_tracker.py --all --dry-run
"""
import argparse
import bisect
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

try:
    import requests
except Exception as e:  # pragma: no cover
    print("[fatal] requests 未安装:", e)
    sys.exit(1)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HOME = Path.home()
REPORT_ROOT = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform" / "报告"
THEME_ROOT = REPORT_ROOT / "题材"
THEMES_DIR = THEME_ROOT / "themes"
DATA_DIR = THEME_ROOT / "data"
LIVE_PATH = DATA_DIR / "live.json"
CAND_PATH = DATA_DIR / "candidates.json"
CACHE_PATH = DATA_DIR / "kline_cache.json"
LOCK_PATH = DATA_DIR / ".lock"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
NO_PROXY = {"http": None, "https": None}
SINA_KLINE = "https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
TENCENT = "https://qt.gtimg.cn/q="
THS_GN = "https://q.10jqka.com.cn/gn/index/field/199112/order/desc/page/1/"
THS_KLINE = "https://d.10jqka.com.cn/v6/line/bk_{}/01/last.js"
THS_DETAIL = "https://q.10jqka.com.cn/gn/detail/code/{}/"
EM_ZT = "https://push2ex.eastmoney.com/getTopicZTPool"
SINA_HEADERS = {"User-Agent": UA, "Referer": "https://finance.sina.com.cn/"}
TENCENT_HEADERS = {"User-Agent": UA, "Referer": "https://gu.qq.com/"}
THS_HEADERS = {"User-Agent": UA, "Referer": "https://q.10jqka.com.cn/"}
EM_HEADERS = {"User-Agent": UA, "Referer": "https://quote.eastmoney.com/"}

ROLE_SET = {"核心", "弹性", "主题", "龙头", "工具"}
KIND_SET = {"stock", "etf", "hk"}
META_WORDS = (
    "ST板块", "次新", "新股", "昨日", "预盈", "预增", "预减", "摘帽", "送转",
    "融资融券", "沪股通", "深股通", "富时", "MSCI", "标普", "道琼斯", "证金",
    "汇金", "社保", "QFII", "基金重仓", "机构重仓", "百元", "低价", "破净",
    "高送转", "转债", "同花顺", "中证", "上证", "深证", "创业板", "科创板",
    "北证", "B股", "AH股", "参股", "举牌", "独角兽", "超级品牌", "茅指数",
    "宁组合", "中特估", "漂亮100", "出海50", "新质50", "中国AI", "2026三季报",
    "中字头", "注册制", "国资云",
)


# ------------------------------------------------------------------ utils
def log(msg):
    print(msg, flush=True)


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.now().strftime("%Y-%m-%d")


def nfloat(v, default=None):
    try:
        if v in ("", "-", None):
            return default
        if isinstance(v, dict):
            return default
        x = float(str(v).replace(",", ""))
        return x if math.isfinite(x) else default
    except Exception:
        return default


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def read_json(path):
    try:
        p = Path(path)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"[read] {path} {e}")
    return None


def _sanitize(o):
    if isinstance(o, dict):
        return {str(k): _sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_sanitize(v) for v in o]
    if isinstance(o, float):
        if not math.isfinite(o):
            return None
        return round(o, 4)
    return o


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = _sanitize(data)
    txt = json.dumps(clean, ensure_ascii=False, indent=1, allow_nan=False)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_text(txt, encoding="utf-8")
    os.replace(tmp, path)


class FileLock:
    """脚本级互斥：防止绕过平台并发运行导致缓存/JSON 写坏。"""

    def __init__(self, path, timeout=4.0):
        self.path = Path(path)
        self.timeout = timeout
        self.f = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(self.path, "a+")
        deadline = time.time() + self.timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except Exception:
                if time.time() >= deadline:
                    self.f.close()
                    raise RuntimeError("另一个题材任务正在运行（data/.lock 被占用），请稍后重试")
                time.sleep(0.5)

    def __exit__(self, *exc):
        try:
            if os.name == "nt":
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        try:
            self.f.close()
        except Exception:
            pass


# ------------------------------------------------------------------ http
SESSION = requests.Session()
SESSION.trust_env = False


def http_get(url, params=None, headers=None, encoding="utf-8", tries=2, timeout=18):
    last = None
    for i in range(tries):
        try:
            r = SESSION.get(url, params=params, headers=headers or {"User-Agent": UA},
                            timeout=timeout, proxies=NO_PROXY)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            return r.content.decode(encoding, errors="replace")
        except Exception as e:
            last = e
            if i + 1 < tries:
                time.sleep(0.5 + i * 0.7)
    raise last


def sym_of(code):
    code = str(code)
    if len(code) == 5 or code.startswith("9"):
        return "hk" + code
    if code.startswith(("6", "5")):
        return "sh" + code
    if code.startswith("8"):
        return "bj" + code
    return "sz" + code


def code_of_sym(sym):
    return str(sym)[2:] if str(sym)[:2] in ("sh", "sz", "bj", "hk") else str(sym)


def is_hk(code, kind=""):
    return kind == "hk" or len(str(code)) == 5


def limit_pct(code, name=""):
    code, name = str(code), (name or "").upper()
    if "ST" in name or "退" in name:
        return 5.0
    if code.startswith(("300", "301", "302", "688", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0


# ------------------------------------------------------------------ quotes
def fetch_raw_quotes(symbols):
    out = {}
    symbols = [s for s in symbols if s]
    for i in range(0, len(symbols), 40):
        batch = symbols[i:i + 40]
        txt = http_get(TENCENT + ",".join(batch), headers=TENCENT_HEADERS, encoding="gbk", tries=2, timeout=15)
        for line in txt.strip().split("\n"):
            if '="' not in line:
                continue
            key = line.split("=")[0].replace("v_", "").strip()
            f = line.split('="', 1)[1].rstrip('";').split("~")
            if len(f) > 37:
                out[key] = f
    return out


def quote_day_of(raw):
    t = raw[30] if len(raw) > 30 else ""
    t = str(t or "")
    m = re.match(r"(\d{4})/(\d{2})/(\d{2})", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    digits = re.sub(r"\D", "", t)
    if len(digits) >= 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return ""


def parse_quote(raw):
    if not raw or len(raw) < 33:
        return None
    price = nfloat(raw[3])
    prev = nfloat(raw[4])
    if not price:
        return None
    return {
        "name": raw[1],
        "price": price,
        "prev": prev,
        "open": nfloat(raw[5]) or prev or price,
        "high": nfloat(raw[33]) or price,
        "low": nfloat(raw[34]) or price,
        # 腾讯 f[6] 为成交量（股，已与新浪日K一致）；不要乘 100
        "volume": (nfloat(raw[6], 0.0) or 0.0),
        "amount": (nfloat(raw[37], 0.0) or 0.0) * 1e4,
        "turnover": nfloat(raw[38]),
        "mcap": nfloat(raw[45]),
        "day": quote_day_of(raw),
        "pct": nfloat(raw[32], 0.0),
        "chg": nfloat(raw[31], 0.0),
        "time": raw[30] if len(raw) > 30 else "",
    }


def fetch_quotes(codes):
    syms = [sym_of(c) for c in codes]
    raw = fetch_raw_quotes(syms)
    out = {}
    for c in codes:
        sym = sym_of(c)
        q = parse_quote(raw.get(sym))
        if q:
            out[str(c)] = q
    return out


# ------------------------------------------------------------------ kline
def fetch_sina_kline(sym, datalen=140):
    txt = http_get(SINA_KLINE, {"symbol": sym, "scale": 240, "ma": "no", "datalen": datalen},
                   SINA_HEADERS, "utf-8", tries=2, timeout=15)
    data = json.loads(txt)
    if not isinstance(data, list):
        return []
    bars = []
    for x in data:
        o, h, l, c = nfloat(x.get("open")), nfloat(x.get("high")), nfloat(x.get("low")), nfloat(x.get("close"))
        v = nfloat(x.get("volume"), 0.0) or 0.0
        d = str(x.get("day") or "")[:10]
        if None in (o, h, l, c) or not d:
            continue
        bars.append([d, o, h, l, c, v])
    return bars[-140:]


class KlineStore:
    def __init__(self, cache, no_cache=False):
        self.cache = cache
        self.no_cache = no_cache
        self.degraded = []
        self.stocks = cache.setdefault("stocks", {})
        self.boards = cache.setdefault("boards", {})

    def _fresh(self, ent, quote_day):
        if not ent or not ent.get("bars"):
            return False
        fetched = str(ent.get("fetched_at") or "")[:10]
        if fetched != today():
            return False
        last = ent["bars"][-1][0]
        if quote_day:
            return last >= quote_day
        return True

    def get_stock(self, sym, quote_day=None, force=False):
        ent = self.stocks.get(sym)
        if not force and not self.no_cache and self._fresh(ent, quote_day):
            return ent["bars"]
        try:
            bars = fetch_sina_kline(sym)
            if bars:
                self.stocks[sym] = {"bars": bars, "fetched_at": now_str()}
                return bars
        except Exception as e:
            if ent:
                self.degraded.append(f"{sym} 日K抓取失败，用缓存（{e}）")
                return ent.get("bars") or []
            self.degraded.append(f"{sym} 日K抓取失败（{e}）")
        return (ent or {}).get("bars") or []

    def get_board(self, platecode, pct_today=None, trade_day=None, force=False):
        key = "bk_" + str(platecode)
        ent = self.boards.get(key)
        if not force and not self.no_cache and self._fresh(ent, trade_day):
            bars = ent["bars"]
        else:
            try:
                txt = http_get(THS_KLINE.format(platecode), headers=THS_HEADERS, encoding="utf-8", tries=1, timeout=12)
                j = json.loads(txt[txt.find("{"):txt.rfind("}") + 1])
                bars = []
                for row in (j.get("data") or "").split(";"):
                    a = row.split(",")
                    if len(a) < 6 or len(a[0]) != 8 or not a[0].isdigit():
                        continue
                    d = f"{a[0][:4]}-{a[0][4:6]}-{a[0][6:8]}"
                    o, h, l, c = nfloat(a[1]), nfloat(a[2]), nfloat(a[3]), nfloat(a[4])
                    v = nfloat(a[5], 0.0) or 0.0
                    if None in (o, h, l, c):
                        continue
                    bars.append([d, o, h, l, c, v])
                if bars:
                    self.boards[key] = {"bars": bars[-140:], "fetched_at": now_str()}
            except Exception:
                if ent:
                    bars = ent["bars"]
                else:
                    return []
        bars = list(bars or [])
        if trade_day and pct_today is not None and bars and bars[-1][0] < trade_day:
            last = bars[-1][4] * (1 + (pct_today or 0) / 100.0)
            bars.append([trade_day, last, last, last, last, 0.0])
        return bars

    def save(self):
        # 控制体积：只留最近 140 根；超过 4MB 再压缩到 100 根
        for bucket in (self.stocks, self.boards):
            for k, ent in list(bucket.items()):
                if isinstance(ent, dict) and isinstance(ent.get("bars"), list):
                    ent["bars"] = ent["bars"][-140:]
        try:
            size = CACHE_PATH.stat().st_size if CACHE_PATH.exists() else 0
        except Exception:
            size = 0
        if size > 4 * 1024 * 1024:
            for bucket in (self.stocks, self.boards):
                for ent in bucket.values():
                    if isinstance(ent, dict) and isinstance(ent.get("bars"), list):
                        ent["bars"] = ent["bars"][-100:]
        write_json_atomic(CACHE_PATH, self.cache)


# ------------------------------------------------------------------ 同花顺
def fetch_ths_snapshot(cache, force=False):
    ent = cache.get("ths_snapshot") or {}
    if not force and ent.get("fetched_at") and time.time() - float(ent.get("ts") or 0) < 60 and ent.get("items"):
        return ent["items"], ""
    try:
        txt = http_get(THS_GN, headers=THS_HEADERS, encoding="gbk", tries=2, timeout=15)
        m = re.search(r'id="gnSection" value=\'(.*?)\'>', txt, re.S)
        if not m:
            raise RuntimeError("gnSection missing")
        sec = json.loads(m.group(1))
        items = []
        for v in (sec or {}).values():
            code, name = v.get("platecode"), v.get("platename")
            if not code or not name:
                continue
            items.append({
                "code": str(code),
                "name": str(name),
                "cid": str(v.get("cid") or ""),
                "pct": nfloat(v.get("199112"), 0.0) or 0.0,
                "inflow": nfloat(v.get("zjjlr")),
                "breadth": nfloat(v.get("zfl")),
            })
        if items:
            cache["ths_snapshot"] = {"fetched_at": now_str(), "ts": time.time(), "items": items}
            return items, ""
        raise RuntimeError("empty snapshot")
    except Exception as e:
        if ent.get("items"):
            return ent["items"], f"同花顺概念快照失败，用缓存（{e}）"
        return [], f"同花顺概念快照失败（{e}）"


def ths_item_ok(s):
    code = str(s.get("code") or "")
    name = str(s.get("name") or "").upper()
    return bool(re.fullmatch(r"\d{6}", code)) and "ST" not in name and "退" not in name \
        and not code.startswith(("8", "4", "92"))


def fetch_ths_detail(cid, cache, force=False):
    if not cid:
        return []
    ent = (cache.get("ths_details") or {}).get(str(cid))
    if ent and str(ent.get("fetched_at") or "")[:10] == today() and not force:
        return [x for x in (ent.get("items") or []) if ths_item_ok(x)]
    try:
        txt = http_get(THS_DETAIL.format(cid), headers=THS_HEADERS, encoding="gbk", tries=1, timeout=12)
        tb = re.search(r'<table class="m-table m-pager-table">(.*?)</table>', txt, re.S)
        items = []
        if tb:
            for row in re.findall(r"<tr>(.*?)</tr>", tb.group(1), re.S):
                tds = [re.sub(r"<[^>]+>", "", x).strip()
                       for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
                if len(tds) >= 5 and re.fullmatch(r"\d{6}", tds[1] or ""):
                    nm = tds[2] or ""
                    if "ST" in nm.upper() or "退" in nm or tds[1].startswith(("8", "4", "92")):
                        continue
                    items.append({
                        "code": tds[1], "name": tds[2],
                        "price": nfloat(tds[3]), "pct": nfloat(tds[4], 0.0) or 0.0,
                    })
        items = [x for x in items if ths_item_ok(x)]
        if items:
            cache.setdefault("ths_details", {})[str(cid)] = {"fetched_at": now_str(), "items": items}
        return items
    except Exception:
        return [x for x in ((ent or {}).get("items") or []) if ths_item_ok(x)]


# ------------------------------------------------------------------ 涨停池
def fetch_zt_pool(trade_day):
    params = {
        "ut": "7eea3edcaed734bea9cbfc24409ed989",
        "dpt": "wz.ztzt", "Pageindex": 0, "pagesize": 1000,
        "sort": "fbt:asc", "date": str(trade_day).replace("-", ""),
    }
    try:
        txt = http_get(EM_ZT, params=params, headers=EM_HEADERS, encoding="utf-8", tries=2, timeout=15)
        d = json.loads(txt)
        pool = ((d.get("data") or {}).get("pool") or [])
        out = {}
        for x in pool:
            c = str(x.get("c") or "")
            if not c:
                continue
            out[c] = {
                "name": x.get("n") or "",
                "lbc": int(x.get("lbc") or 0),
                "hybk": x.get("hybk") or "",
                "days": (x.get("zttj") or {}).get("days"),
                "ct": (x.get("zttj") or {}).get("ct"),
                "amount": nfloat(x.get("amount")),
                "turnover": nfloat(x.get("hs")),
            }
        return out
    except Exception as e:
        log(f"[zt] 涨停池失败：{e}")
        return {}


# ------------------------------------------------------------------ indicators
def ma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n


def ema_series(vals, n):
    if not vals:
        return []
    k = 2.0 / (n + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(out[-1] + k * (v - out[-1]))
    return out


def macd_latest(closes):
    if len(closes) < 35:
        return None
    d12 = ema_series(closes, 12)
    d26 = ema_series(closes, 26)
    dif = [a - b for a, b in zip(d12, d26)]
    dea = ema_series(dif, 9)
    bar = [(a - b) * 2 for a, b in zip(dif, dea)]
    return {
        "dif": round(dif[-1], 4), "dea": round(dea[-1], 4), "bar": round(bar[-1], 4),
        "cross_up": bool(len(dif) >= 2 and dif[-1] > dea[-1] and dif[-2] <= dea[-2]),
        "above_zero": dif[-1] > 0,
    }


def rsi14(closes):
    if len(closes) < 15:
        return None
    gains, losses = [], []
    for i in range(-15, -1):
        ch = closes[i + 1] - closes[i]
        gains.append(max(ch, 0.0))
        losses.append(max(-ch, 0.0))
    ag = sum(gains) / 14.0
    al = sum(losses) / 14.0
    if al <= 0:
        return 100.0
    return round(100.0 - 100.0 / (1.0 + ag / al), 2)


def atr_pct(bars, n=14):
    if len(bars) < n + 1:
        return None
    trs = []
    for i in range(len(bars) - n, len(bars)):
        b, p = bars[i], bars[i - 1]
        trs.append(max(b[2] - b[3], abs(b[2] - p[4]), abs(b[3] - p[4])))
    c = bars[-1][4]
    return round(sum(trs) / n / c * 100, 3) if c else None


def ret_of(closes, n):
    if len(closes) <= n or closes[-1 - n] <= 0:
        return None
    return round((closes[-1] / closes[-1 - n] - 1) * 100, 2)


def volume_ratio(bars):
    if len(bars) < 21:
        return None
    v5 = sum(b[5] for b in bars[-5:]) / 5.0
    v20 = sum(b[5] for b in bars[-20:]) / 20.0
    if v20 <= 0:
        return None
    return round(v5 / v20, 2)


def boards_count(bars, code, name):
    lim = limit_pct(code, name)
    n = 0
    for i in range(len(bars) - 1, max(0, len(bars) - 10), -1):
        prev = bars[i - 1][4]
        c = bars[i][4]
        if prev > 0 and (c / prev - 1) * 100 >= lim - 0.8:
            n += 1
        else:
            break
    return n


def stock_stage(m):
    if not m.get("metrics_ok"):
        return m.get("stage") or "数据不足"
    c, ma20, ma60 = m.get("price"), m.get("ma20"), m.get("ma60")
    r5, r20, rsi = m.get("r5"), m.get("r20"), m.get("rsi")
    if not c or not ma20:
        return "数据不足"
    # 超跌：中期跌幅大且 RSI 仍弱，反弹已起则不按超跌处理
    if r20 is not None and r20 <= -10 and rsi is not None and rsi < 40 and (r5 or 0) < 5:
        return "超跌"
    # 回踩 MA20：离 MA20 3% 内、未有效跌破 MA60、20日未深度走坏
    if abs(c / ma20 - 1) <= 0.03 and (not ma60 or c >= ma60 * 0.97) and (r20 is None or r20 > -8):
        return "回踩MA20"
    if c > ma20 and (not ma60 or c >= ma60):
        if (r20 or 0) > 5 and (rsi or 0) >= 55:
            return "强势主升"
        return "反弹修复"
    if c > ma20 and ma60 and c < ma60:
        return "反弹修复"
    if ma60 and c < ma20 and c < ma60:
        if c < ma60 * 0.97 and (r5 or 0) < 3:
            return "破位"
        if (r5 or 0) > 3:
            return "弱势反弹"
        return "震荡"
    if ma60 and c < ma20 and c >= ma60:
        return "回踩MA20" if abs(c / ma20 - 1) <= 0.05 else "震荡"
    return "震荡"


# ------------------------------------------------------------------ 市场背景
def load_marketline():
    d = read_json(REPORT_ROOT / "市场主线" / "latest.json") or {}
    idx = ((d.get("indexes") or {}).get("上证指数") or {})
    senti = (d.get("sentiment") or [])
    last_s = senti[-1] if senti else {}
    quad = d.get("concept_quadrants") or {}
    main_names = {x.get("name") for x in (quad.get("主升(双强)") or []) if x.get("name")}
    new_names = {x.get("name") for x in (quad.get("新启动(20弱5强)") or []) if x.get("name")}
    weak_names = {x.get("name") for x in (quad.get("弱势(双弱)") or []) if x.get("name")}
    main_ind = {x.get("name") for x in (d.get("main_lines") or []) if x.get("name")}
    return {
        "trade_date": d.get("trade_date") or "",
        "data_dates": d.get("data_dates") or {},
        "index": {
            "close": idx.get("close"), "day": idx.get("day"), "r5": idx.get("r5"),
            "r20": idx.get("r20"), "ma20": idx.get("ma20"), "ma60": idx.get("ma60"),
            "hi20": idx.get("hi20"), "lo20": idx.get("lo20"),
        },
        "sentiment": {
            "date": last_s.get("date"), "zt": last_s.get("zt"), "zb": last_s.get("zb"),
            "dt": last_s.get("dt"), "zb_rate": last_s.get("zb_rate"),
            "max_lb": last_s.get("max_lb"), "avg_turn": last_s.get("avg_turn"),
        },
        "main_names": main_names, "new_names": new_names, "weak_names": weak_names,
        "main_ind": main_ind,
        "raw": d,
    }


# ------------------------------------------------------------------ 指数
def build_index(stock_bars, bench_bars, ths_bars=None, window=120):
    bdates = [b[0] for b in bench_bars[-window:]]
    if len(bdates) < 10:
        return None
    bmap = {b[0]: b[4] for b in bench_bars}
    bbase = bmap.get(bdates[0])
    if not bbase:
        return None
    maps = {code: {b[0]: b[4] for b in bars} for code, bars in stock_bars.items()}
    levels = []
    level = 100.0
    for i, day in enumerate(bdates):
        r = 0.0
        if i > 0:
            prev = bdates[i - 1]
            rets = []
            for m in maps.values():
                c0, c1 = m.get(prev), m.get(day)
                if c0 and c1 and c0 > 0:
                    rets.append(c1 / c0 - 1.0)
            if rets:
                r = sum(rets) / len(rets)
        level = 100.0 if i == 0 else level * (1.0 + r)
        levels.append(level)
    base = levels[0]
    series = [{"d": d, "c": round((levels[i] / base - 1) * 100, 3)} for i, d in enumerate(bdates)]
    bench_series = [{"d": d, "c": round((bmap[d] / bbase - 1) * 100, 3)} for d in bdates if d in bmap]
    ths_series, ths_name = [], ""
    if ths_bars:
        tmap = {b[0]: b[4] for b in ths_bars}
        tbase = tmap.get(bdates[0])
        if tbase:
            ths_series = [{"d": d, "c": round((tmap[d] / tbase - 1) * 100, 3)} for d in bdates if d in tmap]
    close = levels[-1]
    bs = [bmap[d] for d in bdates if d in bmap]
    b_r5 = ret_of(bs, 5) if len(bs) > 5 else None
    b_r20 = ret_of(bs, 20) if len(bs) > 20 else None
    daily = [levels[i] / levels[i - 1] - 1 for i in range(1, len(levels)) if levels[i - 1] > 0]
    vol20 = (sum(abs(x) for x in daily[-20:]) / max(1, len(daily[-20:]))) if daily else 0.01
    hi20 = max(levels[-20:]) if len(levels) >= 20 else max(levels)
    lo20 = min(levels[-20:]) if len(levels) >= 20 else min(levels)
    hi60 = max(levels[-60:]) if len(levels) >= 60 else max(levels)
    lo60 = min(levels[-60:]) if len(levels) >= 60 else min(levels)
    lo10 = min(levels[-10:]) if len(levels) >= 10 else min(levels)
    r20 = ret_of(levels, 20)
    rs20 = round((r20 or 0) - (b_r20 or 0), 2) if r20 is not None and b_r20 is not None else None
    return {
        "series": series, "bench_series": bench_series,
        "ths_series": ths_series, "ths_name": ths_name,
        "close": round(close, 2),
        "r1": ret_of(levels, 1), "r5": ret_of(levels, 5), "r10": ret_of(levels, 10),
        "r20": r20, "r60": ret_of(levels, 60),
        "bench_r5": b_r5, "bench_r20": b_r20, "rs20": rs20,
        "ma5": round(ma(levels, 5), 2) if ma(levels, 5) else None,
        "ma10": round(ma(levels, 10), 2) if ma(levels, 10) else None,
        "ma20": round(ma(levels, 20), 2) if ma(levels, 20) else None,
        "ma60": round(ma(levels, 60), 2) if ma(levels, 60) else None,
        "hi20": round(hi20, 2), "lo20": round(lo20, 2),
        "hi60": round(hi60, 2), "lo60": round(lo60, 2), "lo10": round(lo10, 2),
        "pos20": round((close - lo20) / (hi20 - lo20) * 100, 1) if hi20 > lo20 else 50.0,
        "pos60": round((close - lo60) / (hi60 - lo60) * 100, 1) if hi60 > lo60 else 50.0,
        "vol20": round(vol20 * 100, 3),
        "dates": bdates,
    }


# ------------------------------------------------------------------ 个股指标
def stock_metrics(item, bars, quote, trade_day, zt_map=None):
    code = str(item.get("code"))
    name = item.get("name") or (quote or {}).get("name") or code
    kind = item.get("kind") or ("hk" if len(code) == 5 else "stock")
    role = item.get("role") or "主题"
    out = {
        "code": code, "name": name, "role": role, "kind": kind,
        "segments": item.get("segments") or [], "reason": item.get("reason") or "",
        "price": None, "pct": None, "r5": None, "r20": None, "r60": None,
        "rsi": None, "ma5": None, "ma10": None, "ma20": None, "ma60": None,
        "macd_dif": None, "macd_dea": None, "macd_bar": None,
        "vol_ratio": None, "turnover": None, "amount_yi": None, "mcap": None,
        "dist_ma20": None, "dist_ma60": None, "high20": None, "low20": None,
        "pos20": None, "atr_pct": None, "stage": "数据不足", "ma_state": "—",
        "limit_up": False, "boards": 0, "metrics_ok": False,
    }
    if is_hk(code, kind):
        if quote:
            out.update({"price": quote["price"], "pct": quote["pct"], "turnover": quote.get("turnover"),
                        "mcap": quote.get("mcap"), "stage": "港股仅实时", "ma_state": "仅实时"})
        return out
    if not bars:
        if quote:
            out.update({"price": quote["price"], "pct": quote["pct"], "stage": "数据不足"})
        return out
    bars = [list(b) for b in bars]
    if quote and quote.get("day"):
        qd = quote["day"]
        if bars[-1][0] < qd:
            bars.append([qd, quote.get("open") or quote["price"], quote.get("high") or quote["price"],
                         quote.get("low") or quote["price"], quote["price"], quote.get("volume") or 0.0])
        elif bars[-1][0] == qd:
            b = bars[-1]
            b[2] = max(b[2], quote.get("high") or b[2])
            b[3] = min(b[3], quote.get("low") or b[3])
            b[4] = quote["price"]
            b[5] = quote.get("volume") or b[5]
    closes = [b[4] for b in bars]
    price = quote["price"] if quote else closes[-1]
    pct_today = quote.get("pct") if quote and quote.get("day") == trade_day else (
        round((closes[-1] / closes[-2] - 1) * 100, 2) if len(closes) >= 2 and closes[-2] > 0 else None)
    ma5, ma10, ma20, ma60 = ma(closes, 5), ma(closes, 10), ma(closes, 20), ma(closes, 60)
    macd = macd_latest(closes) or {}
    hi20 = max(closes[-20:]) if len(closes) >= 20 else max(closes)
    lo20 = min(closes[-20:]) if len(closes) >= 20 else min(closes)
    lim = limit_pct(code, name)
    out.update({
        "price": price, "pct": pct_today,
        "r5": ret_of(closes, 5), "r20": ret_of(closes, 20), "r60": ret_of(closes, 60),
        "rsi": rsi14(closes),
        "ma5": round(ma5, 3) if ma5 else None, "ma10": round(ma10, 3) if ma10 else None,
        "ma20": round(ma20, 3) if ma20 else None, "ma60": round(ma60, 3) if ma60 else None,
        "macd_dif": macd.get("dif"), "macd_dea": macd.get("dea"), "macd_bar": macd.get("bar"),
        "vol_ratio": volume_ratio(bars), "turnover": (quote or {}).get("turnover"),
        "amount_yi": round(((quote or {}).get("amount") or (bars[-1][5] * price)) / 1e8, 2),
        "mcap": (quote or {}).get("mcap"),
        "dist_ma20": round((price / ma20 - 1) * 100, 2) if ma20 else None,
        "dist_ma60": round((price / ma60 - 1) * 100, 2) if ma60 else None,
        "high20": round(hi20, 3), "low20": round(lo20, 3),
        "pos20": round((price - lo20) / (hi20 - lo20) * 100, 1) if hi20 > lo20 else 50.0,
        "atr_pct": atr_pct(bars),
        "limit_up": bool(pct_today is not None and pct_today >= lim - 0.3),
        "boards": boards_count(bars, code, name),
        "metrics_ok": True,
        "series": [{"d": b[0], "c": round(b[4], 4)} for b in bars[-90:]],
    })
    if ma20 and ma60 and ma5 and ma10:
        if ma5 > ma10 > ma20 > ma60:
            out["ma_state"] = "多头排列"
        elif price > ma20:
            out["ma_state"] = "站上MA20"
        elif price >= ma60:
            out["ma_state"] = "跌破MA20"
        else:
            out["ma_state"] = "跌破MA60"
    else:
        out["ma_state"] = "站上MA20" if ma20 and price > ma20 else "—"
    out["stage"] = stock_stage(out)
    if zt_map and code in zt_map:
        out["boards"] = max(out["boards"], zt_map[code].get("lbc") or 0)
        if (zt_map[code].get("lbc") or 0) > 0:
            out["limit_up"] = True
    return out


# ------------------------------------------------------------------ 情绪 / 阶段 / 建议
def theme_sentiment(idx, stocks, zt_map, market):
    valid = [s for s in stocks if s.get("price") and s.get("pct") is not None]
    up_n = sum(1 for s in valid if (s.get("pct") or 0) > 0)
    down_n = sum(1 for s in valid if (s.get("pct") or 0) < 0)
    flat_n = max(0, len(valid) - up_n - down_n)
    up_ratio = up_n / len(valid) * 100 if valid else 50.0
    zt_n = sum(1 for s in stocks if s.get("limit_up"))
    boards = max([s.get("boards") or 0 for s in stocks] + [0])
    volr = [s.get("vol_ratio") for s in stocks if s.get("vol_ratio")]
    vol_ratio = sum(volr) / len(volr) if volr else None
    pos60 = idx.get("pos60") if idx else 50.0
    momentum = clamp((pos60 or 50) / 100.0, 0, 1) * 25
    breadth = clamp(up_ratio / 100.0, 0, 1) * 25
    zt_score = min(25.0, zt_n * 7.0 + max(0, boards - 1) * 2.0)
    vol_score = clamp(((vol_ratio or 1.0) - 0.8) / 0.7, 0, 1) * 25 if vol_ratio else 12.5
    zt_mkt = (market.get("sentiment") or {}).get("zt")
    if zt_mkt is None:
        mult = 0.95
    elif zt_mkt >= 200:
        mult = 0.92
    elif zt_mkt >= 120:
        mult = 1.0
    elif zt_mkt >= 80:
        mult = 0.96
    elif zt_mkt >= 50:
        mult = 0.92
    else:
        mult = 0.86
    score = round(clamp((momentum + breadth + zt_score + vol_score) * mult, 0, 100))
    if score >= 80:
        tier = "过热"
    elif score >= 65:
        tier = "高温"
    elif score >= 45:
        tier = "活跃"
    elif score >= 30:
        tier = "低温"
    else:
        tier = "冰点"
    leader = None
    cands = [s for s in stocks if s.get("price") and s.get("r20") is not None]
    if cands:
        leader = max(cands, key=lambda s: (s.get("r20") or -999, s.get("pct") or -999))
    elif valid:
        leader = max(valid, key=lambda s: s.get("pct") or -999)
    return {
        "score": score, "tier": tier,
        "components": [
            {"key": "breadth", "label": "广度", "value": round(breadth, 1), "max": 25,
             "note": f"上涨 {up_n}/{len(valid)}"},
            {"key": "limitup", "label": "涨停动能", "value": round(zt_score, 1), "max": 25,
             "note": f"涨停 {zt_n} 家 · 最高 {boards} 板"},
            {"key": "volume", "label": "放量", "value": round(vol_score, 1), "max": 25,
             "note": f"量比 {vol_ratio:.2f}" if vol_ratio else "量能缺失"},
            {"key": "momentum", "label": "动量", "value": round(momentum, 1), "max": 25,
             "note": f"60日位置 {pos60:.0f}%"},
        ],
        "zt_n": zt_n, "up_n": up_n, "down_n": down_n, "flat_n": flat_n,
        "up_ratio": round(up_ratio, 1), "max_boards": boards,
        "vol_ratio": vol_ratio, "leader": leader,
        "market_zt": zt_mkt, "multiplier": mult,
    }


def classify_theme(idx, heat, vol_ratio=None):
    if not idx:
        return {"key": "nodata", "label": "数据不足", "emoji": "⚪", "desc": "等待刷新", "reasons": []}
    c, ma20, ma60 = idx.get("close"), idx.get("ma20"), idx.get("ma60")
    r5, r20, rs20 = idx.get("r5") or 0, idx.get("r20") or 0, idx.get("rs20")
    pos60 = idx.get("pos60") or 50
    above20 = bool(ma20 and c and c > ma20)
    above60 = bool(ma60 and c and c > ma60)
    vr = vol_ratio if vol_ratio is not None else 1.0
    reasons = [
        f"5日{r5:+.1f}% / 20日{r20:+.1f}%，相对上证20日{(rs20 if rs20 is not None else 0):+.1f}pct",
        f"60日位置 {pos60:.0f}%，{'站上' if above20 else '跌破'}MA20、{'站上' if above60 else '跌破'}MA60",
        f"情绪温度 {heat} 分",
    ]
    if r20 > 15 and pos60 < 40 and not above20:
        key, label, emoji, desc = "topping", "见顶回落", "🔻", "前期涨幅大、位置快速回落，反弹以减仓为主"
    elif r20 > 10 and pos60 >= 60 and r5 < -3:
        key, label, emoji, desc = "high_shake", "高位震荡", "⚠️", "趋势未破但分歧加大，不追高、等方向"
    elif (rs20 or 0) > 3 and above20 and above60 and pos60 >= 70 and vr >= 1.1:
        key, label, emoji, desc = "accel", "主升加速", "🚀", "趋势与量能共振，持有为主，回踩加仓"
    elif (rs20 or 0) > 0 and above20 and above60:
        key, label, emoji, desc = "trend", "主升趋势", "📈", "趋势健康，回踩MA10/MA20分批"
    elif (rs20 or 0) > 2 and (r20 - r5) < 3 and above20:
        if heat < 35:
            key, label, emoji, desc = "start_divergence", "启动后分歧", "🌗", "5日强、今日分歧，等回踩MA20不破再上"
        else:
            key, label, emoji, desc = "new_start", "新启动", "🌱", "低位放量转强，试仓/回踩分批"
    elif above20 and not above60 and r20 <= 0:
        key, label, emoji, desc = "bottom_rebound", "筑底反弹", "🧗", "超跌修复，轻仓试错，站上MA60确认"
    elif above20 and above60 and r5 > 5 and (rs20 or 0) <= 0 and heat < 40:
        key, label, emoji, desc = "divergence", "反弹后分歧", "🌗", "5日强但今日分歧，等回踩MA20确认"
    else:
        key, label, emoji, desc = "weak", "弱势调整", "❄️", "趋势偏弱，观望为主，等放量站上MA20"
    return {"key": key, "label": label, "emoji": emoji, "desc": desc, "reasons": reasons}


def theme_advice(idx, stage, heat, market, cap_sentiment=1.0):
    if not idx:
        return {"stance": "等待数据", "position_cap": 0, "summary": "刷新后生成", "buy_zone": None,
                "buy_zone_pct": None, "stop": None, "stop_pct": None, "target1": None, "target2": None,
                "target1_pct": None, "target2_pct": None, "invalidation": "", "watch": [], "market_note": ""}
    c = idx.get("close")
    ma10, ma20, ma60 = idx.get("ma10"), idx.get("ma20"), idx.get("ma60")
    hi20, hi60, lo10 = idx.get("hi20"), idx.get("hi60"), idx.get("lo10")
    vol20 = (idx.get("vol20") or 1.2) / 100.0
    key = stage.get("key")
    stance_map = {
        "accel": ("进攻（持有为主）", 30), "trend": ("参与（回踩加仓）", 25),
        "new_start": ("试仓（回踩分批）", 20), "bottom_rebound": ("观察转多（轻仓）", 15),
        "start_divergence": ("观察/轻仓（等回踩）", 10), "divergence": ("观察/轻仓（等回踩）", 10),
        "high_shake": ("兑现（不追高）", 10), "topping": ("减仓/回避", 0),
        "weak": ("观望", 5), "nodata": ("等待数据", 0),
    }
    stance, cap = stance_map.get(key, ("观望", 5))
    zt = (market.get("sentiment") or {}).get("zt")
    if zt is not None and zt < 50:
        cap = round(cap * 0.8)
    elif zt is not None and zt > 200:
        cap = round(cap * 0.9)
    cap = round(cap * cap_sentiment)
    buy_zone = None
    if key in ("accel", "trend") and c:
        if ma10 and ma10 < c * 0.995:
            lo, hi = ma10 * 0.99, min(c, ma10 * 1.03)
        elif ma20:
            lo, hi = ma20 * 0.99, ma20 * 1.02
        else:
            lo = hi = None
        if lo and hi:
            buy_zone = [round(lo, 2), round(hi, 2)]
    elif key == "new_start" and c:
        if hi60 and c >= hi60 * 0.99 and ma20:
            buy_zone = [round(max(ma20, hi60 * 0.995), 2), round(c, 2)]
        elif ma20:
            buy_zone = [round(ma20 * 0.99, 2), round(ma20 * 1.02, 2)]
    elif key in ("bottom_rebound", "start_divergence", "divergence") and ma20 and c > ma20:
        buy_zone = [round(ma20 * 0.98, 2), round(ma20 * 1.02, 2)]
    if buy_zone and buy_zone[0] > buy_zone[1]:
        buy_zone = [buy_zone[1], buy_zone[0]]
    stop = None
    if buy_zone:
        floor = buy_zone[0] * 0.99
        supports = [x for x in [ma20 * 0.97 if ma20 else None, lo10] if x and x < floor]
        if supports:
            s = max(supports)
            stop = round(s if s >= buy_zone[0] * 0.94 else buy_zone[0] * 0.95, 2)
        else:
            stop = round(buy_zone[0] * 0.95, 2)
    elif c:
        supports = [x for x in [ma20 * 0.97 if ma20 else None, lo10] if x and x < c * 0.985]
        stop = round(max(supports), 2) if supports else round(c * 0.93, 2)
    t1 = t2 = None
    if c:
        t1 = round(c * (1 + clamp(1.6 * vol20, 0.04, 0.15)), 2)
        t2 = round(c * (1 + clamp(2.6 * vol20, 0.07, 0.25)), 2)
    invalidation = ""
    if ma20:
        invalidation = f"题材指数收盘跌破 MA20（{ma20:.2f}）且 2 日未收回，或上涨占比连续 <35% 时失效。"
    watch = []
    if ma60 and c and c < ma60:
        watch.append(f"站上 MA60（{ma60:.2f}）并放量")
    if hi20:
        watch.append(f"放量突破 20 日高点（{hi20:.2f}）")
    watch.append("题材内涨停家数 ≥3 家且龙头不炸板")
    market_note = ""
    if zt is not None and zt < 50:
        market_note = "全市场涨停偏少，情绪偏冷，控制仓位。"
    elif zt is not None and zt > 200:
        market_note = "全市场涨停过多，情绪过热，防高潮回落。"
    summary = f"{stage.get('label')} · 情绪{heat}分；5日{idx.get('r5') or 0:+.1f}%、20日{idx.get('r20') or 0:+.1f}%。"
    if buy_zone:
        summary += f" 计划在 {buy_zone[0]:.2f}—{buy_zone[1]:.2f} 分批，止损 {stop:.2f}。"
        if c and buy_zone[1] < c * 0.94:
            summary += " 现价明显高于买区，不追高。"
    else:
        summary += " 当前不追，等信号确认。"
    return {
        "stance": stance, "position_cap": cap, "summary": summary,
        "buy_zone": buy_zone,
        "buy_zone_pct": [round((buy_zone[0] / c - 1) * 100, 2), round((buy_zone[1] / c - 1) * 100, 2)] if buy_zone and c else None,
        "stop": stop, "stop_pct": round((stop / c - 1) * 100, 2) if stop and c else None,
        "target1": t1, "target2": t2,
        "target1_pct": round((t1 / c - 1) * 100, 2) if t1 and c else None,
        "target2_pct": round((t2 / c - 1) * 100, 2) if t2 and c else None,
        "invalidation": invalidation, "watch": watch, "market_note": market_note,
    }


def stock_advice(s, theme_stage_key, held=None):
    code, name = s.get("code"), s.get("name")
    if s.get("kind") == "hk":
        return {"action": "仅实时跟踪", "action_key": "watch", "buy_zone": None, "stop": None,
                "target1": None, "target2": None, "position_pct": 0,
                "reason": "港股无日K，只展示实时价格与涨跌，不纳入等权指数。"}
    if not s.get("metrics_ok"):
        return {"action": "数据不足", "action_key": "watch", "buy_zone": None, "stop": None,
                "target1": None, "target2": None, "position_pct": 0, "reason": "日K缺失，等待刷新。"}
    stage = s.get("stage")
    c = s.get("price")
    ma10, ma20, ma60 = s.get("ma10"), s.get("ma20"), s.get("ma60")
    lo20, hi20 = s.get("low20"), s.get("high20")
    atr = (s.get("atr_pct") or 3.0) / 100.0
    role = s.get("role") or "主题"
    base_pos = {"核心": 8, "弹性": 5, "主题": 3, "龙头": 5, "工具": 10}.get(role, 3)
    gate = "neutral" if s.get("kind") == "etf" else theme_stage_key
    action, action_key, pos = "观察", "watch", 0
    if gate == "topping":
        action, action_key, pos = "回避/减仓", "avoid", 0
    elif gate in ("weak", "high_shake"):
        if stage in ("破位", "超跌"):
            action, action_key, pos = "回避/止损", "avoid", 0
        elif stage in ("强势主升", "回踩MA20") and (not ma60 or c >= ma60):
            action, action_key, pos = "个股强于题材（观察）", "watch", 0
        else:
            action, action_key, pos = "观望", "watch", 0
    elif gate in ("divergence", "start_divergence") and stage in ("回踩MA20", "强势主升"):
        if stage == "回踩MA20":
            action, action_key, pos = "回踩分批（轻仓）", "buy", max(2, base_pos - 3)
        else:
            action, action_key, pos = "持有/回踩加（轻仓）", "hold", max(2, base_pos - 3)
    elif stage == "破位":
        action, action_key, pos = "回避/止损", "avoid", 0
    elif stage == "超跌":
        action, action_key, pos = "等右侧（站上MA10）", "watch", 0
    elif stage == "弱势反弹":
        action, action_key, pos = "等站上MA20", "watch", 0
    elif stage == "回踩MA20":
        action, action_key, pos = "回踩分批", "buy", base_pos
    elif stage == "强势主升" and (s.get("rsi") or 0) >= 78 and (s.get("r5") or 0) >= 12:
        action, action_key, pos = "持有/止盈（不追）", "reduce", 0
    elif stage == "强势主升":
        action, action_key, pos = "持有/回踩加", "hold", base_pos
    elif stage == "反弹修复":
        if gate in ("divergence", "start_divergence"):
            action, action_key, pos = "等回踩确认", "watch", 0
        else:
            action, action_key, pos = "轻仓试错", "buy", max(2, base_pos - 2)
    elif gate == "bottom_rebound" and stage in ("回踩MA20", "反弹修复"):
        action, action_key, pos = "轻仓试错", "buy", max(2, base_pos - 3)
    buy_zone = stop = t1 = t2 = None
    if action_key in ("buy", "hold") and c:
        if stage == "回踩MA20" and ma20:
            buy_zone = [round(ma20 * 0.98, 3), round(ma20 * 1.02, 3)]
        elif stage == "强势主升" and ma10:
            if c > ma10 * 1.03:
                buy_zone = [round(ma10 * 0.995, 3), round(ma10 * 1.025, 3)]
            else:
                buy_zone = [round(c * 0.985, 3), round(c * 1.005, 3)]
        elif stage == "反弹修复" and ma20 and c > ma20:
            buy_zone = [round(ma20 * 0.99, 3), round(c, 3)]
        elif stage == "超跌" and ma10 and c > ma10:
            buy_zone = [round(ma10 * 0.99, 3), round(ma10 * 1.02, 3)]
        if buy_zone:
            floor = buy_zone[0] * 0.99
            stops = [x for x in [ma20 * 0.97 if ma20 else None, lo20 * 0.97 if lo20 else None,
                                 ma60 * 0.97 if ma60 else None] if x and x < floor]
            if stops:
                sup = max(stops)
                stop = round(sup if sup >= buy_zone[0] * 0.94 else buy_zone[0] * 0.95, 3)
            else:
                stop = round(buy_zone[0] * 0.95, 3)
        else:
            stops = [x for x in [ma20 * 0.97 if ma20 else None, lo20 * 0.97 if lo20 else None]
                     if x and x < c * 0.985]
            stop = round(max(stops), 3) if stops else round(c * 0.93, 3)
        t1 = round(c * (1 + clamp(1.5 * atr, 0.04, 0.18)), 3)
        t2 = round(c * (1 + clamp(2.5 * atr, 0.07, 0.30)), 3)
    reason = f"{stage}"
    if ma20:
        reason += f" · 距MA20 {(s.get('dist_ma20') or 0):+.1f}%"
    if s.get("r20") is not None:
        reason += f" · 20日{s['r20']:+.1f}%"
    if action_key in ("buy", "hold") and buy_zone:
        reason += f" · 关注 {buy_zone[0]:.2f}—{buy_zone[1]:.2f}"
    held_note = ""
    if held:
        pnl = held.get("pnl_pct")
        below_ma60 = bool(ma60 and c and c < ma60)
        weak_theme = gate in ("topping", "weak", "high_shake")
        if action_key == "avoid":
            action = "持仓减仓/止损"
        elif action_key == "reduce":
            action = "持仓减仓/止盈"
        elif weak_theme:
            if stage in ("破位", "超跌") or (below_ma60 and pnl is not None and pnl < -10):
                action = "持仓减仓/止损"
            else:
                action = "持有观察"
        elif action_key == "buy":
            if below_ma60 or (s.get("r20") or 0) < -5 or (pnl is not None and pnl < -10):
                action = "持有观察（站上MA60再考虑加）"
            else:
                action = "持仓可加"
        elif action_key == "hold":
            action = "持有"
        else:
            action = "持有观察"
        held_note = f" · 持仓{held.get('shares') or 0}股"
        if pnl is not None:
            held_note += f"（浮盈{pnl:+.1f}%）"
    return {
        "action": action, "action_key": action_key, "buy_zone": buy_zone,
        "stop": stop, "target1": t1, "target2": t2, "position_pct": pos,
        "reason": reason + held_note,
    }


# ------------------------------------------------------------------ 持仓
def load_holdings():
    p = REPORT_ROOT / "持仓追踪" / "holdings.json"
    d = read_json(p)
    if isinstance(d, dict):
        d = d.get("holdings")
    return d if isinstance(d, list) else []


def holdings_map():
    out = {}
    for h in load_holdings():
        code = str(h.get("code") or "")
        if not code:
            continue
        out[code] = {
            "name": h.get("name") or "",
            "shares": h.get("shares"),
            "cost": h.get("cost"),
            "hk": bool(h.get("hk")) or len(code) == 5,
        }
    return out


# ------------------------------------------------------------------ 刷新题材
def refresh_themes(theme_defs, live_old, kstore, market, zt_map, bench_bars, trade_day, args):
    all_codes = []
    for t in theme_defs:
        all_codes += [str(s.get("code")) for s in (t.get("stocks") or []) if s.get("code")]
        all_codes += [str(e.get("code")) for e in (t.get("etfs") or []) if e.get("code")]
    all_codes = list(dict.fromkeys(all_codes))
    log(f"[quotes] 拉取 {len(all_codes)} 只题材个股/ETF 快照…")
    quotes = fetch_quotes(all_codes)
    qday = ""
    for q in quotes.values():
        if q.get("day") and q["day"] > qday:
            qday = q["day"]
    if qday and qday > trade_day:
        # 盘中有个股已出当日快照但指数K尚未更新：补一根平盘基准，避免指数漏掉当日
        if not bench_bars or bench_bars[-1][0] < qday:
            last = bench_bars[-1][4] if bench_bars else 0.0
            bench_bars = list(bench_bars) + [[qday, last, last, last, last, 0.0]]
        trade_day = qday
        zt_map = fetch_zt_pool(trade_day) or zt_map
    hm = holdings_map()
    live_themes = dict((live_old or {}).get("themes") or {})
    errors = {}
    kline_codes = [c for c in all_codes if not is_hk(c, "")]
    log(f"[kline] 拉取 {len(kline_codes)} 只日K（5线程，缓存优先）…")
    bars_by_code = {}
    done = 0
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(kstore.get_stock, sym_of(c), trade_day, args.no_cache): c for c in kline_codes}
        for fut in as_completed(futs):
            c = futs[fut]
            try:
                bars_by_code[c] = fut.result() or []
            except Exception as e:
                bars_by_code[c] = []
                kstore.degraded.append(f"{c} 日K失败：{e}")
            done += 1
            if done % 10 == 0 or done == len(kline_codes):
                log(f"[kline] {done}/{len(kline_codes)}")
    for t in theme_defs:
        tid = t.get("id")
        try:
            stocks = t.get("stocks") or []
            etfs = t.get("etfs") or []
            stock_items = [s for s in stocks if (s.get("kind") or ("hk" if len(str(s.get("code"))) == 5 else "stock")) != "etf"]
            index_bars = {}
            for s in stock_items:
                code = str(s.get("code"))
                kind = s.get("kind") or ("hk" if len(code) == 5 else "stock")
                if kind == "stock" and bars_by_code.get(code):
                    index_bars[code] = bars_by_code[code]
            ths_bars = []
            ths_name = ""
            for c in (t.get("concepts") or []):
                pc = c.get("platecode")
                if not pc:
                    continue
                b = kstore.get_board(pc, c.get("pct"), trade_day, args.no_cache)
                if b:
                    ths_bars, ths_name = b, c.get("name") or ""
                    break
            idx = build_index(index_bars, bench_bars, ths_bars)
            if idx:
                idx["ths_name"] = ths_name
            stocks_live, etfs_live = [], []
            for s in stock_items:
                code = str(s.get("code"))
                m = stock_metrics(s, bars_by_code.get(code), quotes.get(code), trade_day, zt_map)
                held = None
                if code in hm:
                    h = hm[code]
                    pnl = None
                    if h.get("cost") and m.get("price") and not is_hk(code, s.get("kind")):
                        pnl = round((m["price"] / float(h["cost"]) - 1) * 100, 2)
                    held = {"shares": h.get("shares"), "cost": h.get("cost"), "pnl_pct": pnl}
                stocks_live.append(m)
            for e in etfs:
                code = str(e.get("code"))
                m = stock_metrics({"code": code, "name": e.get("name"), "role": "工具", "kind": "etf",
                                   "reason": e.get("reason") or ""},
                                  bars_by_code.get(code), quotes.get(code), trade_day, zt_map)
                etfs_live.append(m)
            volr = [s.get("vol_ratio") for s in stocks_live if s.get("vol_ratio")]
            vr = sum(volr) / len(volr) if volr else None
            senti = theme_sentiment(idx, stocks_live, zt_map, market)
            stage = classify_theme(idx, senti["score"], vr)
            cap_sent = 1.0
            if market.get("index"):
                mi = market["index"]
                if mi.get("close") and mi.get("ma20") and mi["close"] < mi["ma20"]:
                    cap_sent = 0.85
            advice = theme_advice(idx, stage, senti["score"], market, cap_sent)
            holdings = []
            for s in stocks_live + etfs_live:
                code = str(s.get("code"))
                if code in hm:
                    h = hm[code]
                    pnl = None
                    if h.get("cost") and s.get("price") and not is_hk(code, s.get("kind")):
                        pnl = round((s["price"] / float(h["cost"]) - 1) * 100, 2)
                    s["advice"] = stock_advice(s, stage["key"],
                                               {"shares": h.get("shares"), "pnl_pct": pnl})
                    holdings.append({"code": code, "name": s.get("name"), "shares": h.get("shares"),
                                     "cost": h.get("cost"), "price": s.get("price"), "pnl_pct": pnl,
                                     "action": s["advice"]["action"], "role": s.get("role"),
                                     "kind": s.get("kind")})
                else:
                    s["advice"] = stock_advice(s, stage["key"], None)
            leader = senti.get("leader")
            theme_live = {
                "id": tid, "name": t.get("name"), "updated": now_str(), "trade_date": trade_day,
                "index": idx, "stage": stage, "sentiment": senti, "advice": advice,
                "stocks": stocks_live, "etfs": etfs_live, "holdings": holdings,
                "leader": {"code": leader.get("code"), "name": leader.get("name"),
                           "pct": leader.get("pct"), "r20": leader.get("r20")} if leader else None,
                "counts": {"stocks": len(stocks_live), "etfs": len(etfs_live),
                           "holdings": len(holdings)},
                "spark": (idx.get("series") or [])[-60:] if idx else [],
                "errors": [],
            }
            if not idx:
                theme_live["errors"].append("指数数据不足（可能全部为港股或日K缺失）")
            live_themes[tid] = theme_live
            log(f"[theme] {t.get('name')} · {stage['label']} · 情绪{senti['score']} · "
                f"5日{(idx or {}).get('r5')} / 20日{(idx or {}).get('r20')}")
        except Exception as e:
            import traceback
            errors[tid] = str(e)
            log(f"[theme] {t.get('name')} 失败：{e}")
            traceback.print_exc()
    market_out = {
        "bench": (market.get("index") or {}),
        "sentiment": (market.get("sentiment") or {}),
        "data_dates": market.get("data_dates") or {},
        "quadrants": {
            "main": sorted([x for x in (market.get("main_names") or set())])[:20],
            "new": sorted([x for x in (market.get("new_names") or set())])[:20],
        },
    }
    return {
        "generated_at": now_str(), "trade_date": trade_day,
        "market": market_out, "themes": live_themes, "errors": errors,
        "degraded": sorted(set(kstore.degraded))[:30],
    }


# ------------------------------------------------------------------ 扫描
def board_metrics(bars):
    closes = [b[4] for b in bars]
    if len(closes) < 21:
        return None
    r5 = ret_of(closes, 5)
    r20 = ret_of(closes, 20)
    v5 = sum(b[5] for b in bars[-5:]) / 5.0
    v20 = sum(b[5] for b in bars[-20:]) / 20.0
    vr = v5 / v20 if v20 > 0 else None
    return {"r5": r5, "r20": r20, "vol_ratio": round(vr, 2) if vr else None}


def pctile(v, sorted_vals):
    if not sorted_vals or v is None:
        return 50.0
    i = bisect.bisect_left(sorted_vals, v)
    return i / max(1, len(sorted_vals) - 1) * 100


def scan_candidates(kstore, market, zt_map, trade_day, args):
    snapshot, degraded = fetch_ths_snapshot(kstore.cache, args.no_cache)
    if not snapshot:
        return {"generated_at": now_str(), "trade_date": trade_day, "items": [],
                "new_start": [], "meta": {"error": degraded or "无同花顺概念数据"}}
    tracked_names, tracked_codes = set(), set()
    for t in load_theme_defs():
        tracked_names.add(str(t.get("name") or ""))
        for a in (t.get("aliases") or []):
            tracked_names.add(str(a))
        for c in (t.get("concepts") or []):
            if c.get("platecode"):
                tracked_codes.add(str(c.get("platecode")))
    fresh_main = (market.get("data_dates") or {}).get("concept") == trade_day
    rows = []
    for it in snapshot:
        name = str(it.get("name") or "")
        code = str(it.get("code") or "")
        if not name or not code:
            continue
        if code in tracked_codes or name in tracked_names:
            continue
        if any(w in name for w in META_WORDS):
            continue
        bars = kstore.get_board(code, it.get("pct"), trade_day, args.no_cache)
        bm = board_metrics(bars)
        if not bm:
            continue
        rows.append({**it, **bm, "bars": bars})
    if not rows:
        return {"generated_at": now_str(), "trade_date": trade_day, "items": [],
                "new_start": [], "meta": {"error": "概念日K均不可用（同花顺降级？）", "degraded": kstore.degraded[-10:]}}
    r5s = sorted([x["r5"] for x in rows if x["r5"] is not None])
    r20s = sorted([x["r20"] for x in rows if x["r20"] is not None])
    for x in rows:
        momentum = 20 * pctile(x["r5"], r5s) / 100 + 20 * pctile(x["r20"], r20s) / 100
        breadth = clamp((x.get("breadth") or 50) / 100, 0, 1) * 15
        volume = clamp(((x.get("vol_ratio") or 1.0) - 0.8) / 0.8, 0, 1) * 7
        startup = 0
        if (x["r20"] is not None and x["r5"] is not None):
            if x["r20"] < 0 and x["r5"] > 5:
                startup = 15
            elif x["r20"] < 5 and x["r5"] > 3:
                startup = 10
            elif x["r20"] >= 5 and x["r5"] > 0:
                startup = 5
        mainline = 0
        if fresh_main:
            if x["name"] in (market.get("main_names") or set()):
                mainline = 10
            elif x["name"] in (market.get("new_names") or set()):
                mainline = 8
            elif x["name"] in (market.get("main_ind") or set()):
                mainline = 5
        x["prelim"] = round(momentum + breadth + volume + startup + mainline, 1)
        x["components"] = {"momentum": round(momentum, 1), "breadth": round(breadth, 1),
                           "volume": round(volume, 1), "startup": startup, "mainline": mainline}
    rows.sort(key=lambda x: x["prelim"], reverse=True)
    top = rows[:40]
    log(f"[scan] 概念 {len(rows)} 个，取前 {len(top)} 抓成分股…")
    details = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(fetch_ths_detail, x.get("cid"), kstore.cache, args.no_cache): x["code"] for x in top}
        for fut in as_completed(futs):
            code = futs[fut]
            try:
                details[code] = fut.result() or []
            except Exception:
                details[code] = []
    for x in top:
        items = details.get(x["code"]) or []
        zt_n = 0
        for s in items:
            code = str(s.get("code"))
            if code in zt_map or (s.get("pct") or 0) >= limit_pct(code, s.get("name")) - 0.5:
                zt_n += 1
        x["zt_n"] = zt_n
        x["limitup_score"] = min(15, zt_n * 5)
        x["score"] = round(min(100, x["prelim"] + x["limitup_score"]), 1)
        leaders = []
        for s in items:
            lb = (zt_map.get(str(s.get("code"))) or {}).get("lbc") or 0
            leaders.append({**s, "lb": lb})
        leaders.sort(key=lambda s: (s.get("lb") or 0, s.get("pct") or 0), reverse=True)
        x["leaders"] = leaders[:3]
        x["constituents"] = items
        x["why"] = []
        if x["r5"] is not None:
            x["why"].append(f"5日{x['r5']:+.1f}%（动量前{100 - pctile(x['r5'], r5s):.0f}%）")
        if x["r20"] is not None:
            x["why"].append(f"20日{x['r20']:+.1f}%")
        if x["r20"] is not None and x["r5"] is not None and x["r20"] - x["r5"] < 0:
            x["why"].append("20日弱、5日强，低位启动特征")
        if x.get("breadth") is not None:
            x["why"].append(f"上涨占比{x['breadth']:.0f}%")
        if x.get("vol_ratio"):
            x["why"].append(f"5日量能{x['vol_ratio']:.2f}倍")
        if zt_n:
            x["why"].append(f"成分股涨停{zt_n}家")
        if x["components"]["mainline"]:
            x["why"].append("市场主线加成")
        if items:
            x["lead_strength"] = "high" if any((zt_map.get(str(s.get("code"))) or {}).get("lbc") for s in items) else "low"
        else:
            x["lead_strength"] = "none"
    top.sort(key=lambda x: x["score"], reverse=True)
    candidates = []
    for x in top[:12]:
        candidates.append({k: v for k, v in x.items() if k not in ("bars",)})
    new_start = [x for x in candidates if (x.get("r20") is not None and x["r20"] < 5 and (x.get("r5") or 0) > 8)][:10]
    return {
        "generated_at": now_str(), "trade_date": trade_day,
        "items": candidates, "new_start": new_start,
        "meta": {
            "concept_count": len(rows), "scanned": len(top),
            "fresh_main": fresh_main, "degraded": sorted(set(kstore.degraded))[:20],
            "note": "候选来自同花顺概念动量+涨停池+市场主线；龙头为成分股前10涨幅/连板，置信度有限，建议AI深研。",
        },
    }


# ------------------------------------------------------------------ 校验
def validate_theme(d):
    errs = []
    if not isinstance(d, dict):
        return ["根节点必须是对象"]
    tid = str(d.get("id") or "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,48}", tid):
        errs.append("id 必须为 2-49 位小写字母/数字/_/-")
    if not str(d.get("name") or "").strip():
        errs.append("name 不能为空")
    if not str(d.get("tagline") or "").strip():
        errs.append("tagline 不能为空")
    bg = d.get("background") or {}
    if not str(bg.get("summary") or "").strip():
        errs.append("background.summary 不能为空")
    if not isinstance(bg.get("drivers") or [], list):
        errs.append("background.drivers 必须是数组")
    segs = d.get("segments") or []
    if not isinstance(segs, list) or len(segs) < 1:
        errs.append("segments 至少 1 个")
    stocks = d.get("stocks") or []
    if not isinstance(stocks, list) or len(stocks) < 3:
        errs.append("stocks 至少 3 只")
    seen = set()
    for s in stocks:
        if not isinstance(s, dict):
            errs.append("stocks 元素必须是对象")
            continue
        code = str(s.get("code") or "")
        is_hk_code = bool(s.get("kind") == "hk" and re.fullmatch(r"\d{5}", code))
        if not re.fullmatch(r"\d{6}", code) and not is_hk_code:
            errs.append(f"股票代码无效：{code}")
        if code in seen:
            errs.append(f"股票重复：{code}")
        seen.add(code)
        if not str(s.get("name") or "").strip():
            errs.append(f"股票名称缺失：{code}")
        if s.get("role") not in ROLE_SET:
            errs.append(f"role 无效：{code} {s.get('role')}")
        if s.get("kind") not in (None, *KIND_SET):
            errs.append(f"kind 无效：{code} {s.get('kind')}")
    for e in (d.get("etfs") or []):
        code = str(e.get("code") or "")
        if not re.fullmatch(r"\d{6}", code):
            errs.append(f"ETF 代码无效：{code}")
        if code in seen:
            errs.append(f"ETF 重复：{code}")
        seen.add(code)
    if not isinstance(d.get("catalysts") or [], list):
        errs.append("catalysts 必须是数组")
    if not isinstance(d.get("risks") or [], list):
        errs.append("risks 必须是数组")
    return errs


def load_theme_defs(ids=None):
    out = []
    for p in sorted(THEMES_DIR.glob("*.json")):
        d = read_json(p)
        if not isinstance(d, dict):
            continue
        if ids and d.get("id") not in ids:
            continue
        out.append(d)
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description="题材雷达数据引擎")
    ap.add_argument("--all", action="store_true", help="刷新全部题材（默认）")
    ap.add_argument("--theme", action="append", default=[], help="只刷新指定题材 id，可重复")
    ap.add_argument("--scan", action="store_true", help="只扫描潜在题材")
    ap.add_argument("--validate", metavar="PATH", help="校验题材 JSON")
    ap.add_argument("--no-cache", action="store_true", help="忽略日K缓存")
    ap.add_argument("--dry-run", action="store_true", help="只打印，不写 live/candidates")
    args = ap.parse_args()
    if args.validate:
        d = read_json(args.validate)
        errs = validate_theme(d)
        if errs:
            print("INVALID")
            for e in errs:
                print("-", e)
            sys.exit(1)
        print("OK")
        return
    if not args.all and not args.theme and not args.scan:
        args.all = True
    try:
        with FileLock(LOCK_PATH):
            run(args)
    except RuntimeError as e:
        log(f"[lock] {e}")
        sys.exit(3)


def run(args):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cache = read_json(CACHE_PATH) or {}
    kstore = KlineStore(cache, args.no_cache)
    market = load_marketline()
    log(f"[market] 市场主线数据日：{market.get('trade_date')} ｜ 上证 {market.get('index', {}).get('close')}")
    raw_idx = fetch_raw_quotes(["sh000001"])
    iq = parse_quote(raw_idx.get("sh000001"))
    bench = kstore.get_stock("sh000001", None, False)
    if not bench:
        bench = []
    if iq and iq.get("day") and iq.get("price"):
        if not bench or bench[-1][0] < iq["day"]:
            bench.append([iq["day"], iq.get("open") or iq["price"], iq.get("high") or iq["price"],
                          iq.get("low") or iq["price"], iq["price"], iq.get("volume") or 0.0])
        elif bench[-1][0] == iq["day"]:
            bench[-1][4] = iq["price"]
    if market.get("trade_date") and market.get("index", {}).get("close"):
        if not bench or bench[-1][0] < market["trade_date"]:
            c = market["index"]["close"]
            bench.append([market["trade_date"], c, c, c, c, 0.0])
    if not bench:
        log("[bench] 上证日K不可用，退出")
        sys.exit(2)
    trade_day = bench[-1][0]
    log(f"[bench] 交易日 {trade_day}，上证 {bench[-1][4]}")
    zt_map = fetch_zt_pool(trade_day)
    log(f"[zt] 涨停池 {len(zt_map)} 只")
    if args.scan:
        log("[scan] 扫描同花顺概念（294 个，板块日K缓存优先）…")
        cand = scan_candidates(kstore, market, zt_map, trade_day, args)
        if args.dry_run:
            print(json.dumps(cand, ensure_ascii=False, indent=2)[:8000])
        else:
            write_json_atomic(CAND_PATH, cand)
            log(f"[scan] 候选 {len(cand.get('items') or [])} 个，写入 {CAND_PATH}")
    if args.all or args.theme:
        ids = args.theme if args.theme else None
        defs = load_theme_defs(ids)
        if not defs:
            log("[theme] 没有找到题材 JSON")
            sys.exit(2)
        old = read_json(LIVE_PATH) or {}
        live = refresh_themes(defs, old, kstore, market, zt_map, bench, trade_day, args)
        if args.dry_run:
            for tid, t in (live.get("themes") or {}).items():
                if ids and tid not in ids:
                    continue
                print(json.dumps({
                    "id": tid, "name": t.get("name"),
                    "stage": (t.get("stage") or {}).get("label"),
                    "heat": (t.get("sentiment") or {}).get("score"),
                    "r5": (t.get("index") or {}).get("r5"),
                    "r20": (t.get("index") or {}).get("r20"),
                    "advice": (t.get("advice") or {}).get("stance"),
                    "stocks": [{"code": s.get("code"), "name": s.get("name"),
                                "stage": s.get("stage"), "action": (s.get("advice") or {}).get("action")}
                               for s in (t.get("stocks") or [])],
                }, ensure_ascii=False, indent=1))
        else:
            write_json_atomic(LIVE_PATH, live)
            log(f"[live] 写入 {LIVE_PATH}，题材 {len(live.get('themes') or {})} 个")
    if not args.dry_run:
        kstore.save()


if __name__ == "__main__":
    main()
