#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""大盘分析 · 每日市场解读引擎

输出：报告/市场研判/大盘分析_latest.json + 大盘分析_YYYY-MM-DD.json
数据：
  - 报告/A股盘后简报/data/YYYY-MM-DD.json   （主数据：指数/宽度/板块/资金/持仓影响）
  - 报告/市场主线/latest.json                （MA20/60、行业强弱）
  - 报告/底部推演/data.json                  （关键位/情景，可能 T-1）
  - 报告/A股拥挤度/data/latest.json / A股情绪/data/latest.json
  - 报告/持仓追踪/holdings.json
  - 报告/资讯/data/news_store.json           （当日消息面）
  - 腾讯分时                                  （盘中关键转折时间）
人工增强：
  - 报告/市场研判/notes/notes_YYYY-MM-DD.json（可选；覆盖结论/转折/催化/板块解读/价位/情景）
"""
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HOME = Path.home()
PLATFORM = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform"
REPORT = PLATFORM / "报告"
OUT = REPORT / "市场研判"
NOTES_DIR = OUT / "notes"
OUT.mkdir(parents=True, exist_ok=True)
NOTES_DIR.mkdir(parents=True, exist_ok=True)

POST_DIR = REPORT / "A股盘后简报" / "data"
NEWS_STORE = REPORT / "资讯" / "data" / "news_store.json"
HOLDINGS_PATH = REPORT / "持仓追踪" / "holdings.json"

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
SESSION = requests.Session()
SESSION.trust_env = False
SESSION.proxies = {}

INDEX_SYMS = [
    ("1.000001", "sh000001", "上证指数"),
    ("0.399001", "sz399001", "深证成指"),
    ("0.399006", "sz399006", "创业板指"),
    ("1.000688", "sh000688", "科创50"),
    ("1.000300", "sh000300", "沪深300"),
]

SECTOR_KEYS = {
    "半导体": ["半导体", "芯片", "晶圆", "存储", "光刻", "封测"],
    "通信设备": ["光模块", "CPO", "光通信", "通信设备", "铜连接", "交换芯片"],
    "电子化学品": ["电子化学品", "光刻胶", "湿电子", "电子特气"],
    "元件": ["元件", "PCB", "被动元件", "电容", "电感"],
    "电池": ["电池", "锂电", "固态电池", "储能"],
    "能源金属": ["锂", "钴", "镍", "能源金属"],
    "小金属": ["小金属", "钨", "稀土", "锑"],
    "工业金属": ["铜", "铝", "工业金属"],
    "白酒": ["白酒", "茅台", "五粮液", "酒类"],
    "银行": ["银行", "信贷", "存款"],
    "计算机设备": ["算力", "昇腾", "华为", "信创", "计算机", "服务器"],
    "IT服务": ["算力", "昇腾", "华为", "信创", "IT服务", "数据中心"],
    "软件开发": ["软件", "信创", "操作系统", "数据库"],
    "游戏": ["游戏", "版号"],
    "影视院线": ["影视", "院线", "电影", "短剧"],
    "文化传媒": ["传媒", "出版", "短剧", "广告"],
    "光伏设备": ["光伏", "硅料", "组件"],
}

MACRO_KEYS = ["OpenAI", "英伟达", "美联储", "非农", "日本央行", "日经", "韩国", "KOSPI",
              "证监会", "央行", "逆回购", "PMI", "特朗普", "关税", "出口管制", "CPI", "FOMC"]


def jload(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, data):
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
    tmp.replace(Path(path))


def nf(v, d=None):
    try:
        x = float(v)
        return x if math.isfinite(x) else d
    except Exception:
        return d


def rd(v, n=2, d=None):
    x = nf(v)
    return round(x, n) if x is not None else d


def pct(v, n=2):
    x = nf(v)
    return ("+" if x > 0 else "") + f"{x:.{n}f}%" if x is not None else "—"


def latest_post_date():
    files = sorted(POST_DIR.glob("20??-??-??.json"))
    return files[-1].stem if files else datetime.now().strftime("%Y-%m-%d")


def fetch_minute(sym):
    try:
        u = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={sym}"
        r = SESSION.get(u, headers={"User-Agent": UA}, timeout=8)
        d = r.json().get("data", {}).get(sym, {})
        rows = (d.get("data") or {}).get("data") or []
        out = []
        for row in rows:
            p = row.split()
            if len(p) >= 2:
                try:
                    out.append((p[0], float(p[1])))
                except Exception:
                    continue
        return out
    except Exception:
        return []


def minute_stats(arr, prev_close):
    if not arr or not prev_close:
        return {}
    pts = [(t, px, (px / prev_close - 1) * 100) for t, px in arr]
    hi = max(pts, key=lambda x: x[1])
    lo = min(pts, key=lambda x: x[1])
    # 上午高点（<=11:30）
    am = [p for p in pts if p[0] <= "1130"] or pts
    am_hi = max(am, key=lambda x: x[1])
    # 最大 30 分钟跌幅（剔除午休：只用 09:30-11:30 和 13:00-15:00 内连续点）
    def segs():
        morning = [p for p in pts if p[0] <= "1130"]
        afternoon = [p for p in pts if p[0] >= "1300"]
        return morning, afternoon
    worst = (0.0, None, None)
    for seg in segs():
        for i in range(len(seg) - 1):
            p0 = seg[i]
            j = min(i + 30, len(seg) - 1)
            p1 = seg[j]
            if j - i < 10:
                continue
            chg = (p1[1] / p0[1] - 1) * 100
            if chg < worst[0]:
                worst = (chg, p0, p1)
    # 日低后的反弹峰值
    after = [p for p in pts if p[0] >= lo[0]]
    rebound = max(after, key=lambda x: x[1]) if after else lo
    return {"high": hi, "low": lo, "am_high": am_hi, "worst": worst, "rebound": rebound}


def build_verdict(idx0, breadth, volume):
    ret = nf(idx0.get("ret"), 0) or 0
    o = nf(idx0.get("open")); h = nf(idx0.get("high")); l = nf(idx0.get("low")); c = nf(idx0.get("close"))
    prev = nf(idx0.get("prev_close"))
    if not all(x is not None for x in (o, h, l, c)) or h <= l:
        return {"label": "—", "sub": "", "tone": "flat", "confidence": 0, "score": 0,
                "headline": "数据不足，无法判断。", "summary": []}
    gap = (o / prev - 1) * 100 if prev else 0
    pos = (c - l) / (h - l)
    htc = (c / h - 1) * 100
    amp = (h / l - 1) * 100 if l else 0
    up = nf(breadth.get("up"), 0) or 0
    down = nf(breadth.get("down"), 0) or 0
    down_ratio = down / max(1, up + down)
    if ret <= -0.8 and pos <= 0.35:
        label = "下行"
        sub = "高开低走 · 转折向下" if gap > 0.2 and htc < -1.0 else "单边下行"
        tone = "down"
    elif ret >= 0.8 and pos >= 0.65:
        label = "上行"
        sub = "低开高走 · 单边上行" if gap < -0.2 else "放量上行"
        tone = "up"
    elif htc <= -1.0:
        label = "转折"
        sub = "冲高回落"
        tone = "down"
    elif (c / l - 1) * 100 >= 1.0 and amp >= 1.5:
        label = "转折"
        sub = "探底回升"
        tone = "up"
    elif abs(ret) < 0.5 and amp < 1.5:
        label = "震荡"
        sub = "窄幅整理"
        tone = "flat"
    else:
        label = "震荡"
        sub = "偏弱震荡" if ret < 0 else "偏强震荡"
        tone = "down" if ret < 0 else "up"
    conf = 0.5 + min(0.22, down_ratio * 0.24 if ret < 0 else (1 - down_ratio) * 0.24)
    if (nf(volume.get("x20"), 0) or 0) >= 1.1:
        conf += 0.08
    if abs(gap) >= 0.3:
        conf += 0.04
    conf = round(min(0.88, max(0.45, conf)), 2)
    score = round(ret * 1.2 + (pos - 0.5) * 2.0 + (0.5 - down_ratio) * 2.0, 2)
    head = (f"上证 {pct(ret)} 收 {c:.2f}，{('高开' if gap > 0.2 else '低开' if gap < -0.2 else '平开')}"
            f"后{'冲高回落' if htc < -0.8 else '震荡'}；成交 {nf(volume.get('total'), 0):,.0f} 亿"
            f"（20日均量 {nf(volume.get('x20'), 0):.2f} 倍）；涨跌 {int(up)}/{int(down)}，"
            f"涨停 {int(nf(breadth.get('zt'), 0) or 0)}/跌停 {int(nf(breadth.get('dt'), 0) or 0)}。")
    return {"label": label, "sub": sub, "tone": tone, "confidence": conf, "score": score,
            "headline": head, "summary": []}


def build_payload(date=None, quiet=False):
    date = date or latest_post_date()
    pm_path = POST_DIR / f"{date}.json"
    if not pm_path.exists():
        # 回退到最近一份
        files = sorted(POST_DIR.glob("20??-??-??.json"))
        if not files:
            raise SystemExit("盘后简报数据不存在，请先生成盘后简报")
        pm_path = files[-1]
        date = pm_path.stem
    pm = jload(pm_path) or {}
    mp = jload(REPORT / "市场主线" / "latest.json") or {}
    bottom = jload(REPORT / "底部推演" / "data.json") or {}
    crowd = jload(REPORT / "A股拥挤度" / "data" / "latest.json") or {}
    senti = jload(REPORT / "A股情绪" / "data" / "latest.json") or {}
    timing = jload(REPORT / "大盘择时" / "data" / "latest.json") or {}
    holdings = jload(HOLDINGS_PATH) or {}

    # ---------- 指数 ----------
    mp_idx = (mp.get("indexes") or {})
    indices = []
    by_name = {}
    for x in (pm.get("indices") or []):
        ret = nf(x.get("ret"))
        close = nf(x.get("close"))
        prev = close / (1 + ret / 100) if close and ret is not None and ret > -99 else None
        row = {
            "name": x.get("name"), "code": x.get("code"),
            "close": rd(close), "prev_close": rd(prev), "open": rd(x.get("open")),
            "high": rd(x.get("high")), "low": rd(x.get("low")), "pct": rd(ret),
            "amount": rd((nf(x.get("amount"), 0) or 0) / 1e8, 1),
        }
        m = mp_idx.get(x.get("name")) or {}
        if m:
            row["ma20"] = rd(m.get("ma20")); row["ma60"] = rd(m.get("ma60"))
            row["r5"] = rd(m.get("r5")); row["r20"] = rd(m.get("r20"))
        indices.append(row)
        by_name[row["name"]] = row
    idx0 = by_name.get("上证指数") or (indices[0] if indices else {})

    # ---------- 宽度/量能 ----------
    b = pm.get("breadth") or {}
    ft = pm.get("followthrough") or {}
    breadth = {
        "up": b.get("up"), "down": b.get("down"), "flat": b.get("flat"),
        "zt": b.get("zt"), "dt": b.get("dt"), "zb": b.get("zb"),
        "zb_rate": b.get("zb_rate"), "seal_rate": b.get("seal_rate"), "max_board": b.get("max_board"),
        "up_ratio": rd((nf(b.get("up"), 0) or 0) / max(1, (nf(b.get("up"), 0) or 0) + (nf(b.get("down"), 0) or 0)), 3),
        "promotion_rate": ft.get("promotion_rate"), "prev_zt_avg_ret": ft.get("avg_ret"),
        "prev_zt_positive_rate": ft.get("positive_rate"),
    }
    volume = {
        "total": rd((nf(pm.get("total_amount"), 0) or 0) / 1e8, 1),
        "delta": rd((nf(pm.get("amount_delta"), 0) or 0) / 1e8, 1),
        "x20": rd(pm.get("amount_x20")), "pct3": rd(pm.get("amount_percentile")),
    }

    # ---------- 分时 ----------
    times, series, raw_minutes = [], [], {}
    for code, sym, name in INDEX_SYMS:
        row = by_name.get(name) or {}
        prev = row.get("prev_close")
        arr = fetch_minute(sym)
        if not arr or not prev:
            continue
        raw_minutes[name] = (arr, prev)
        if not times:
            times = [t for t, _ in arr]
        vals = [rd((px / prev - 1) * 100) for _, px in arr]
        series.append({"code": sym, "name": name, "values": vals})
    turns = []
    st_sh = minute_stats(raw_minutes.get("上证指数", ([], None))[0], raw_minutes.get("上证指数", ([], None))[1]) if "上证指数" in raw_minutes else {}
    st_cy = minute_stats(raw_minutes.get("创业板指", ([], None))[0], raw_minutes.get("创业板指", ([], None))[1]) if "创业板指" in raw_minutes else {}
    st_kc = minute_stats(raw_minutes.get("科创50", ([], None))[0], raw_minutes.get("科创50", ([], None))[1]) if "科创50" in raw_minutes else {}
    if st_cy.get("am_high"):
        t, px, p = st_cy["am_high"]
        turns.append({"time": f"{t[:2]}:{t[2:]}", "type": "高点",
                      "title": "冲高失败", "detail": f"创业板指早盘冲高 {px:.2f}（{p:+.2f}%）后回落",
                      "catalyst": ""})
    if st_cy.get("worst") and st_cy["worst"][0] < -0.5:
        chg, p0, p1 = st_cy["worst"]
        turns.append({"time": f"{p1[0][:2]}:{p1[0][2:]}", "type": "加速",
                      "title": "第一波跳水", "detail": f"创业板指 30 分钟 {chg:.2f}%（{p0[1]:.2f}→{p1[1]:.2f}）",
                      "catalyst": ""})
    if st_sh.get("low"):
        t, px, p = st_sh["low"]
        turns.append({"time": f"{t[:2]}:{t[2:]}", "type": "低点",
                      "title": "盘中低点", "detail": f"上证指数下探 {px:.2f}（{p:+.2f}%）",
                      "catalyst": ""})
    if st_kc.get("rebound") and st_kc.get("low"):
        lo = st_kc["low"]; rb = st_kc["rebound"]
        if rb[1] > lo[1]:
            turns.append({"time": f"{rb[0][:2]}:{rb[0][2:]}", "type": "反弹",
                          "title": "护盘反弹", "detail": f"科创50 自低点反弹 {(rb[1]/lo[1]-1)*100:.2f}%",
                          "catalyst": ""})
    if times:
        last = times[-1]
        turns.append({"time": f"{last[:2]}:{last[2:]}", "type": "收盘",
                      "title": "尾盘定调", "detail": f"上证收 {idx0.get('close')}（{pct(idx0.get('pct'))}）",
                      "catalyst": ""})

    # ---------- 结论 ----------
    verdict = build_verdict(idx0, breadth, volume)
    if idx0:
        verdict["summary"] = [
            f"指数：上证 {pct(idx0.get('pct'))} 收 {idx0.get('close')}，日内高 {idx0.get('high')} / 低 {idx0.get('low')}；"
            f"创业板 {pct(by_name.get('创业板指', {}).get('pct'))}、科创50 {pct(by_name.get('科创50', {}).get('pct'))}、北证50 {pct(by_name.get('北证50', {}).get('pct'))}。",
            f"宽度：涨跌 {breadth.get('up')}/{breadth.get('down')}，涨停 {breadth.get('zt')} / 跌停 {breadth.get('dt')} / 炸板 {breadth.get('zb')}（炸板率 {breadth.get('zb_rate')}%）。",
            f"量能：成交 {volume.get('total')} 亿（20日均量 {volume.get('x20')} 倍、3年分位 {volume.get('pct3')}%）。",
        ]

    # ---------- 板块 ----------
    sec_all = {x.get("name"): x for x in (pm.get("sectors", {}).get("all") or [])}
    focus = []
    for x in (pm.get("sectors", {}).get("top") or [])[:4]:
        if x.get("name") not in focus: focus.append(x.get("name"))
    for x in (pm.get("sectors", {}).get("bottom") or [])[:8]:
        if x.get("name") not in focus: focus.append(x.get("name"))
    for n in ("通信设备", "半导体", "电子化学品", "元件", "电池", "能源金属", "白酒", "银行", "计算机设备", "IT服务", "软件开发"):
        if n not in focus: focus.append(n)
    sectors = []
    for name in focus:
        x = sec_all.get(name)
        if not x: continue
        sectors.append({
            "name": name, "pct": rd(x.get("ret")), "ret5": rd(x.get("ret5")), "ret20": rd(x.get("ret20")),
            "flow": rd((nf(x.get("flow"), 0) or 0) / 1e8, 1), "zt": x.get("zt"),
            "leader": x.get("leader"), "leader_pct": rd(x.get("leader_pct")),
            "direction": "up" if (nf(x.get("ret"), 0) or 0) > 0 else "down",
            "catalyst": "", "news": [],
        })

    # ---------- 资讯 ----------
    news_store = jload(NEWS_STORE) or {}
    today_news = []
    for it in (news_store.get("items") or []):
        ts = str(it.get("ts") or "")
        if not ts.startswith(date): continue
        hm = ts[11:16]
        if not ("09:00" <= hm <= "15:30"): continue
        today_news.append({
            "time": hm, "title": it.get("title"), "source": it.get("source"),
            "url": it.get("url"), "score": it.get("score") or 0, "hot": it.get("hot") or [],
        })
    # 同题去重
    seen = set(); dedup = []
    for n in sorted(today_news, key=lambda x: (-(x.get("score") or 0), x.get("time") or "")):
        k = re.sub(r"[\W_]+", "", (n.get("title") or ""))[:40]
        if k in seen: continue
        seen.add(k); dedup.append(n)
    news_highlights = dedup[:12]
    for s in sectors:
        keys = SECTOR_KEYS.get(s["name"]) or [s["name"]]
        hits = []
        for n in today_news:
            text = (n.get("title") or "")
            if any(k in text for k in keys):
                if n["title"] not in [h["title"] for h in hits]:
                    hits.append({"time": n["time"], "title": n["title"], "url": n["url"], "source": n["source"]})
            if len(hits) >= 2: break
        s["news"] = hits
    # 消息面催化（无人工 notes 时的兜底）
    catalysts = []
    for n in news_highlights[:6]:
        catalysts.append({"title": n["title"], "detail": f"{n.get('source') or ''} {n.get('time') or ''}",
                          "impact": "neutral", "tags": n.get("hot") or [], "source": n.get("source"), "url": n.get("url")})

    # ---------- 关键位 ----------
    ma20 = (mp_idx.get("上证指数") or {}).get("ma20")
    ma60 = (mp_idx.get("上证指数") or {}).get("ma60")
    levels = []
    for name, val, note in (
        ("今日低点/MA20", idx0.get("low"), "跌破则回踩 3590 一带"),
        ("加仓观察位", 3590, "缩量回踩不破可分批"),
        ("反弹失效位", 3572, "收盘跌破且放量→降仓"),
        ("今日高点", idx0.get("high"), "冲高至此且量价背离→减仓"),
        ("上证 MA60", ma60, "3 日站稳视为右侧确认"),
        ("11/25 低点", 3476.47, "失守则阶段回退"),
    ):
        if val is None: continue
        levels.append({"name": name, "value": val, "note": note})
    levels = [x for x in levels if x["value"] is not None]

    # ---------- 情景（兜底，notes 可覆盖） ----------
    scenarios = []
    for sc in ((bottom.get("narrative") or {}).get("scenarios") or []):
        scenarios.append({
            "key": sc.get("key"), "name": sc.get("name"), "prob": sc.get("prob"),
            "tone": sc.get("tone"), "trigger": sc.get("trigger"), "path": sc.get("path"), "action": sc.get("action"),
        })

    # ---------- 事件日历 ----------
    events = [
        {"date": "12-04 21:30", "name": "美国11月非农", "detail": "关注就业与薪资；影响 12/9 FOMC 定价"},
        {"date": "12-09", "name": "美联储 FOMC", "detail": "市场定价加息 25bp 为主场景"},
        {"date": "12-10~11", "name": "中央经济工作会议", "detail": "定调 2027 年政策与财政/货币力度"},
        {"date": "12-11", "name": "美国联邦拨款截止", "detail": "关注政府停摆风险"},
        {"date": "12-17~18", "name": "日本央行会议", "detail": "加息预期升温，关注日元套息交易"},
        {"date": "12-31", "name": "年末排名/考核", "detail": "机构锁盈与风格再平衡"},
    ]

    # ---------- 持仓 ----------
    pi = pm.get("portfolio_impact") or {}
    items = pi.get("items") or []
    risks = sorted([x for x in items if (nf(x.get("ret"), 0) or 0) < 0], key=lambda x: nf(x.get("ret"), 0) or 0)[:6]
    ups = sorted([x for x in items if (nf(x.get("ret"), 0) or 0) > 0], key=lambda x: -(nf(x.get("ret"), 0) or 0))
    holdings_out = {
        "count": pi.get("count"), "avg_ret": pi.get("avg_ret"), "up": pi.get("up"), "down": pi.get("down"),
        "below_ma20": pi.get("below_ma20"), "need_action": pi.get("need_action"),
        "summary": pi.get("summary"), "note": "",
        "risks": [{"name": x.get("name"), "ret": x.get("ret"), "action": x.get("action"), "why": x.get("why")} for x in risks],
        "ups": [{"name": x.get("name"), "ret": x.get("ret"), "action": x.get("action")} for x in ups],
    }

    # ---------- 数据源日期/警告 ----------
    data_sources = {
        "postmarket": pm.get("date") or date,
        "market_pulse": mp.get("trade_date") or "—",
        "crowding": crowd.get("date") or "—",
        "sentiment": senti.get("date") or "—",
        "bottom": bottom.get("trade_date") or "—",
        "timing": timing.get("date") or "—",
    }
    warnings = []
    if data_sources["bottom"] != date:
        warnings.append(f"底部推演数据截至 {data_sources['bottom']}（T-1）")
    if crowd.get("date") != date:
        warnings.append(f"拥挤度数据截至 {crowd.get('date')}")
    if nf(timing.get("score")) is None and timing.get("status") == "强烈偏空":
        warnings.append("期权期货择时模型今日综合评分不可用（因子缺失），本期不引用其状态")

    payload = {
        "ok": True, "date": date, "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "verdict": verdict, "indices": indices,
        "breadth": breadth, "volume": volume,
        "intraday": {"times": times, "series": series, "turns": turns},
        "catalysts": catalysts, "sectors": sectors,
        "levels": levels, "scenarios": scenarios, "events": events,
        "holdings": holdings_out,
        "news": news_highlights,
        "sources": [], "data_sources": data_sources, "warnings": warnings,
        "notes_used": False,
    }

    # ---------- 人工增强 ----------
    notes = jload(NOTES_DIR / f"notes_{date}.json") or {}
    if notes:
        v = notes.get("verdict") or {}
        for k in ("label", "sub", "tone", "headline", "confidence", "score"):
            if k in v: payload["verdict"][k] = v[k]
        if notes.get("summary"):
            payload["verdict"]["summary"] = notes["summary"]
        if notes.get("turning_points"):
            payload["intraday"]["turns"] = notes["turning_points"]
        if notes.get("catalysts"):
            payload["catalysts"] = notes["catalysts"]
        if notes.get("news"):
            payload["news"] = notes["news"]
        if notes.get("themes"):
            payload["themes"] = notes["themes"]
        if notes.get("levels"):
            payload["levels"] = notes["levels"]
        if notes.get("scenarios"):
            payload["scenarios"] = notes["scenarios"]
        if notes.get("events"):
            payload["events"] = notes["events"]
        if notes.get("sources"):
            payload["sources"] = notes["sources"]
        if notes.get("holdings_note"):
            payload["holdings"]["note"] = notes["holdings_note"]
        sn = notes.get("sector_notes") or {}
        existing = {s["name"]: s for s in payload["sectors"]}
        for name, note in sn.items():
            if name in existing:
                if note.get("catalyst"): existing[name]["catalyst"] = note["catalyst"]
                if note.get("news"): existing[name]["news"] = note["news"]
            else:
                payload["sectors"].append({
                    "name": name, "pct": note.get("pct"), "ret5": note.get("ret5"), "ret20": note.get("ret20"),
                    "flow": note.get("flow"), "zt": note.get("zt"), "leader": note.get("leader"),
                    "leader_pct": note.get("leader_pct"), "direction": note.get("direction") or "flat",
                    "catalyst": note.get("catalyst") or "", "news": note.get("news") or [],
                })
        payload["notes_used"] = True

    save_json(OUT / f"大盘分析_{date}.json", payload)
    save_json(OUT / "大盘分析_latest.json", payload)
    if not quiet:
        print(f"大盘分析 {date} | {payload['verdict'].get('label')} · {payload['verdict'].get('sub')}")
        print(payload["verdict"].get("headline"))
        print(f"分时点数 {len(times)} · 板块 {len(payload['sectors'])} · 资讯 {len(payload['news'])} · notes={payload['notes_used']}")
    return payload


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    build_payload(args.date, quiet=args.quiet)


if __name__ == "__main__":
    main()
