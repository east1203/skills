#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""市场主线多周复盘 · HTML 生成器（读取 报告/市场主线/latest.json + 持仓快照）。
原则：报告中的每个结论/表格/数值都必须来自 latest.json 当前 run 的数据，
禁止在模板中写死日期、点位、板块名或涨跌幅；降级数据按 data_dates 标注。"""
import html as html_mod
import json, sys
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HOME = Path.home()
PLATFORM = HOME / "OneDrive" / "2. 学习" / "ai_agent" / "stock_platform"
REPORT = PLATFORM / "报告"
OUT_DIR = REPORT / "分析报告" / "专题研究"
OUT_DIR.mkdir(parents=True, exist_ok=True)

d = json.loads((REPORT / "市场主线" / "latest.json").read_text(encoding="utf-8"))
TD = d["trade_date"]


def _load_holdings(trade_date):
    """读取持仓快照；缺失/盘中/跨日/持仓清单变更时先自动刷新，保证报告引用最新持仓。"""
    hp = REPORT / "持仓追踪" / "持仓快照_latest.json"
    hj = REPORT / "持仓追踪" / "holdings.json"
    snap = {}
    need = True
    try:
        snap = json.loads(hp.read_text(encoding="utf-8"))
        ga = str(snap.get("generated_at") or "")
        need = (not ga) or ga[:10] != trade_date or snap.get("quote_ok") is False
        if (not need and trade_date == datetime.now().strftime("%Y-%m-%d")
                and len(ga) >= 16 and ga[11:16] < "15:05"):
            need = True  # 盘中快照，收盘后需刷新
        if not need and hj.exists() and hp.exists() and hj.stat().st_mtime > hp.stat().st_mtime:
            need = True  # holdings.json 有更新
    except Exception:
        need = True
    if need:
        script = Path(__file__).with_name("holdings_context.py")
        if script.exists():
            try:
                import subprocess
                print("[holdings] 刷新持仓快照…", flush=True)
                subprocess.run([sys.executable, str(script)], check=False, timeout=180)
            except Exception as e:
                print("[holdings]", e, flush=True)
    try:
        return json.loads(hp.read_text(encoding="utf-8"))
    except Exception:
        return snap or {}


hold = _load_holdings(TD)

GEN = d["generated_at"]
IDX = d["indexes"]
SENTI = d["sentiment"]
IND_FIX = {"计算机设": "计算机设备", "汽车零部": "汽车零部件", "IT服务Ⅱ": "IT服务",
           "光学光电": "光学光电子", "自动化设": "自动化设备", "环境治理": "环保设备"}
DEG = d.get("degraded") or []
_DD = d.get("data_dates") or {}
_STALE = [f"{k} {v}" for k, v in _DD.items() if v and v != TD]
DEG_HTML = ""
if DEG:
    DEG_HTML = ('<div class="degrade">⚠ <b>数据源降级</b>：' + "；".join(DEG) + "。" +
                ("部分数据日期早于最新交易日：" + "、".join(_STALE) + "；相关表格以标注日期为准。"
                 if _STALE else "已用同花顺/涨停池+日K 等替代源补齐，指数/板块/概念/个股均为最新交易日。") +
                '</div>')


def cls(v):
    return "up" if (v or 0) > 0 else ("down" if (v or 0) < 0 else "flat")


def sgn(v, n=1):
    if v is None:
        return "—"
    return f"{v:+.{n}f}%"


def num(v, n=1):
    return f"{v:.{n}f}" if v is not None else "—"


# ---------- 指数表 ----------
index_rows = ""
for name, v in IDX.items():
    index_rows += f"""<tr><td class="nm">{name}</td><td class="num">{num(v['close'],2)}</td>
<td class="num {cls(v['day'])}">{sgn(v['day'])}</td><td class="num {cls(v['r5'])}">{sgn(v['r5'])}</td>
<td class="num {cls(v['r10'])}">{sgn(v['r10'])}</td><td class="num {cls(v['r20'])}">{sgn(v['r20'])}</td>
<td class="num {cls(v['r60'])}">{sgn(v['r60'])}</td>
<td class="num">{num(v['ma20'],0)}</td><td class="num">{v['pos20']}%</td></tr>"""

# ---------- 主线表 ----------
main_rows = ""
for i, r in enumerate(d["main_lines"][:12], 1):
    main_rows += f"""<tr><td class="rk">{i}</td><td class="nm">{r['name']}</td>
<td class="num {cls(r['r20'])}">{sgn(r['r20'])}</td><td class="num {cls(r['r5'])}">{sgn(r['r5'])}</td>
<td class="num">{num(r['mcap'],0)}</td><td class="dim">{r.get('lead') or '—'}</td></tr>"""

concept_rows = ""
meta = ("东方财富", "题材股", "最近多板", "昨日", "今日", "ST", "次新", "融资", "百元", "低价")
cms = [r for r in d["concept_main"] if not any(m in r["name"] for m in meta)][:10]
for r in cms:
    concept_rows += f"""<tr><td class="nm">{r['name']}</td>
<td class="num {cls(r['r20'])}">{sgn(r['r20'])}</td><td class="num {cls(r['r5'])}">{sgn(r['r5'])}</td></tr>"""

weak_rows = ""
for r in d["weak"][:12]:
    weak_rows += f"""<tr><td class="nm">{r['name']}</td>
<td class="num {cls(r['r20'])}">{sgn(r['r20'])}</td><td class="num {cls(r['r5'])}">{sgn(r['r5'])}</td>
<td class="num">{num(r['mcap'],0)}</td></tr>"""

fall_rows = ""
for r in d["fallback"][:10]:
    fall_rows += f"""<tr><td class="nm">{r['name']}</td>
<td class="num {cls(r['r20'])}">{sgn(r['r20'])}</td><td class="num {cls(r['r5'])}">{sgn(r['r5'])}</td></tr>"""

new_rows = ""
for r in d["new_start"][:10]:
    new_rows += f"""<tr><td class="nm">{r['name']}</td>
<td class="num {cls(r['r5'])}">{sgn(r['r5'])}</td><td class="num {cls(r['r20'])}">{sgn(r['r20'])}</td>
<td class="num">{num(r['mcap'],0)}</td></tr>"""

# ---------- 象限 ----------
quad_meta = [
    ("主升(双强)", "主升 · 双强", "20日与5日均强，趋势延续", "red"),
    ("高位回落(20强5弱)", "高位回落", "20日强、5日转弱，注意兑现", "gold"),
    ("新启动(20弱5强)", "新启动", "5日突然转强，20日仍负，待确认", "blue"),
    ("弱势(双弱)", "持续弱势", "20日与5日均弱，回避", "gray"),
]
quad_cards = ""
for key, label, desc, color in quad_meta:
    rows = d["quadrants"].get(key, [])[:8]
    items = ""
    for r in rows:
        items += f"""<div class="qrow"><span class="qn">{r['name']}</span>
<span class="qv {cls(r['r20'])}">{sgn(r['r20'])}</span><span class="qv2 {cls(r['r5'])}">{sgn(r['r5'])}</span></div>"""
    quad_cards += f"""<div class="qcard {color}"><div class="qh"><b>{label}</b><span>{desc}</span></div>{items}</div>"""

# ---------- 妖股 ----------
hot_rows = ""
for i, s in enumerate(d["hot_stocks"][:22], 1):
    lb = f"{s['max_lb']}板" if s.get("max_lb") else "—"
    zt = f"{s['zt_times']}次" if s.get("zt_times") else "—"
    hot_rows += f"""<tr><td class="rk">{i}</td><td class="nm">{s['name']}</td><td class="dim">{s['code']}</td>
<td class="num {cls(s['r20'])}">{sgn(s['r20'],0)}</td><td class="num {cls(s['r5'])}">{sgn(s['r5'],0)}</td>
<td class="num">{zt}</td><td class="num">{lb}</td><td class="dim">{IND_FIX.get(s.get('ind'), s.get('ind') or '—')}</td>
<td class="num">{num(s.get('mcap'),0)}</td></tr>"""

ladder_html = ""
for k, arr in d["ladder"].items():
    names = "、".join(f"{x['name']}" for x in arr[:10])
    ladder_html += f"""<div class="lrow"><span class="lbadge">{k}板</span><span class="ltxt">{names}</span>
<span class="ldim">{len(arr)}只</span></div>"""

theme_rows = ""
for t in d["themes"][:12]:
    theme_rows += f"""<tr><td class="nm">{t['name']}</td><td class="num">{t['zt_times']}</td>
<td class="num">{t['stocks']}</td><td class="num">{t['max_lb']}</td></tr>"""

# ---------- 持仓 ----------
hold_rows = ""
tech_w = 0.0
tech_keys = ("算力/服务器", "半导体", "工业软件", "光模块/光通信", "ETF-人工智能", "ETF-半导体")
if hold.get("themes"):
    for t in sorted(hold["themes"], key=lambda x: -(x.get("weight") or 0)):
        w = t.get("weight") or 0
        if t["theme"] in tech_keys:
            tech_w += w
        hold_rows += f"""<tr><td class="nm">{t['theme']}</td><td class="num">{t['n']}</td>
<td class="num">{num(w,1)}%</td><td class="num {cls(t.get('chg_w'))}">{sgn(t.get('chg_w'),2)}</td>
<td class="num {cls(t.get('pnl_pct'))}">{sgn(t.get('pnl_pct'),2)}</td>
<td class="dim">{'、'.join(t.get('members') or [])}</td></tr>"""

# ---------- 操作建议与往期跟踪 ----------
he = lambda s: html_mod.escape(str(s or ""))
ADVICE = d.get("advice") or []
REVIEW = d.get("advice_review") or {}
advice_rows = ""
for a in ADVICE:
    kind = str(a.get("kind") or "")
    _at = str(a.get("updated_at") or a.get("created_at") or "")
    _at = _at[11:16] if len(_at) >= 16 else ""
    _meta = f"{he(a.get('sector'))} · {he(a.get('code'))}" + (f" · {_at} 生成" if _at else "")
    if a.get("in_candidates") is False:
        _meta += " · 已移出本期候选（仅跟踪）"
    advice_rows += f"""<tr><td><span class="adv-type">{he(kind)}</span></td>
<td class="nm">{he(a.get('name'))}<div class="dim">{_meta}</div></td>
<td class="num">{num(a.get('entry_low'),2)}–{num(a.get('entry_high'),2)}</td>
<td class="num down">{num(a.get('stop'),2)}</td>
<td class="num up">{num(a.get('target1'),2)} / {num(a.get('target2'),2)}</td>
<td class="dim">{he(a.get('position'))}</td>
<td class="dim">{he(a.get('thesis'))}<br><span class="tiny muted">{he(a.get('conditions'))}</span></td></tr>"""
if not advice_rows:
    advice_rows = '<tr><td colspan="7" class="dim">本期未生成新建议（数据降级或无合格标的），可查看往期跟踪。</td></tr>'

REVIEW_ITEMS = REVIEW.get("items") or []
RS = REVIEW.get("summary") or {}
review_rows = ""
status_lbl = {"active": "跟踪中", "target1_hit": "命中目标1", "target2": "命中目标2",
              "stopped": "止损", "stopped_after_t1": "目标1后回落", "expired": "超期"}
for a in REVIEW_ITEMS:
    r = a.get("review") or {}
    st = str(a.get("status") or "active")
    ret = r.get("last_ret")
    verdict = status_lbl.get(st, st)
    if st in ("active", "target1_hit"):
        verdict += " · 浮盈" if (ret or 0) > 0 else (" · 浮亏" if (ret or 0) < 0 else "")
    review_rows += f"""<tr><td class="dim">{he(a.get('date'))}</td><td><span class="adv-type">{he(a.get('kind'))}</span></td>
<td class="nm">{he(a.get('name'))}<div class="dim">{he(a.get('code'))}</div></td>
<td class="num">{num(a.get('entry_low'),2)}–{num(a.get('entry_high'),2)}</td>
<td class="num {cls(ret)}">{sgn(ret,2)}</td>
<td class="num {cls(r.get('max_ret'))}">{sgn(r.get('max_ret'),2)}</td>
<td class="num {cls(r.get('min_ret'))}">{sgn(r.get('min_ret'),2)}</td>
<td class="num {cls(r.get('excess'))}">{sgn(r.get('excess'),2)}</td>
<td class="num">{r.get('days', '—')}天</td><td class="dim">{he(verdict)}</td></tr>"""
if not review_rows:
    review_rows = '<tr><td colspan="10" class="dim">暂无往期建议记录；本次运行后开始跟踪。</td></tr>'
review_kpis = f"""
<div class="adv-kpis">
 <div class="adv-kpi"><small>已跟踪</small><b>{RS.get('n',0)}</b></div>
 <div class="adv-kpi"><small>跟踪中</small><b>{RS.get('active',0)}</b></div>
 <div class="adv-kpi"><small>目标命中率</small><b class="up">{RS.get('hit_rate') if RS.get('hit_rate') is not None else '—'}%</b></div>
 <div class="adv-kpi"><small>止损率</small><b class="down">{RS.get('stop_rate') if RS.get('stop_rate') is not None else '—'}%</b></div>
 <div class="adv-kpi"><small>平均收益</small><b class="{cls(RS.get('avg_ret'))}">{sgn(RS.get('avg_ret'),2)}</b></div>
 <div class="adv-kpi"><small>平均超额</small><b class="{cls(RS.get('avg_excess'))}">{sgn(RS.get('avg_excess'),2)}</b></div>
</div>"""
advice_note = d.get("advice_note") or ""
advice_block = f"""
<section id="advice">
  <h3 class="sec"><span class="n">02</span>操作建议：主线回踩买，妖股只做情绪</h3>
  <div class="sec-desc">建议基于 {he(d.get('trade_date'))} 最新数据生成（各条标注生成时间）；买入区间为回踩参考，不追高。个股按主线/ETF/妖股分层，妖股仓位≤2%。</div>
  {f'<div class="callout warn">{he(advice_note)}</div>' if advice_note else ''}
  <div class="card"><table><thead><tr><th>类型</th><th>标的</th><th>买入区间</th><th>止损</th><th>目标1 / 目标2</th><th>建议仓位</th><th>逻辑 / 执行条件</th></tr></thead>
  <tbody>{advice_rows}</tbody></table></div>
  <div class="note">口径：建议买入区间按 MA5/MA10 回踩与现价折价生成；目标按现价+近期高点；妖股为情绪博弈，波动极大，不构成投资建议。</div>
</section>

<section id="review">
  <h3 class="sec"><span class="n">03</span>往期建议跟踪：每次运行自动校验</h3>
  <div class="sec-desc">按建议区间中值假设成交，跟踪最新收益、最大浮盈/回撤与相对上证超额；目标1/目标2/止损触发后记录状态。</div>
  {review_kpis}
  <div class="card"><table><thead><tr><th>日期</th><th>类型</th><th>标的</th><th>建议区间</th><th>最新收益</th><th>最大浮盈</th><th>最大回撤</th><th>超额</th><th>跟踪天数</th><th>状态</th></tr></thead>
  <tbody>{review_rows}</tbody></table></div>
</section>
"""

# ---------- 图表数据 ----------
chart_data = {
    "indexes": {k: v["series"] for k, v in IDX.items()},
    "scatter": d.get("industry_scatter", []),
    "med": d["industry_median"],
    "senti": SENTI,
    "themes": d["themes"][:12],
}

# ---------- 动态文案（全部基于 latest.json 当前数据，禁止写死日期/数值） ----------
from collections import Counter


def nm(rows, n=3, key="name", sep="、"):
    return sep.join(str(r.get(key)) for r in rows[:n] if r.get(key)) or "—"


def ps(v, n=1):
    return "—" if v is None else f"{v:+.{n}f}%"


MAIN = d.get("main_lines") or []
CON = d.get("concept_main") or []
WEAK = d.get("weak") or []
FALL = d.get("fallback") or []
NEW = d.get("new_start") or []
HOT = d.get("hot_stocks") or []
THEMES = d.get("themes") or []
TURNS = d.get("turns") or []
SCAT = d.get("industry_scatter") or []
IND_RET = {r.get("name"): r.get("r20") for r in SCAT}
LAST_S = SENTI[-1] if SENTI else {}
PREV_S = SENTI[-2] if len(SENTI) > 1 else LAST_S
NDAYS = len(SENTI)
SH = IDX.get("上证指数") or {}
CY = IDX.get("创业板指") or {}
K50 = IDX.get("科创50") or {}
ZZ = IDX.get("国证2000") or {}
DATA_DATES = d.get("data_dates") or {}
DD_TXT = (f"行业 {DATA_DATES.get('industry', TD)} / 概念 {DATA_DATES.get('concept', TD)} / "
          f"个股 {DATA_DATES.get('stocks', TD)} / 涨停池 {DATA_DATES.get('pools', TD)}")


def senti_label(s):
    zt = s.get("zt") or 0
    if zt >= 150:
        return "亢奋"
    if zt >= 80:
        return "活跃"
    if zt >= 40:
        return "分歧"
    return "退潮"


LAST_LBL = senti_label(LAST_S)


def series_window_ret(obj, n):
    ser = obj.get("series") or []
    if len(ser) > n:
        a, b = ser[-n - 1]["c"], ser[-1]["c"]
        return (b / a - 1) * 100 if a else None
    return None


def window_extreme(obj, n):
    ser = obj.get("series") or []
    seg = ser[-(n + 1):] if len(ser) > n else ser
    best = worst = None
    for i in range(1, len(seg)):
        prev, cur = seg[i - 1]["c"], seg[i]["c"]
        if not prev:
            continue
        ret = (cur / prev - 1) * 100
        if best is None or ret > best[1]:
            best = (seg[i]["d"], ret)
        if worst is None or ret < worst[1]:
            worst = (seg[i]["d"], ret)
    return best, worst


WIN_RET = series_window_ret(SH, NDAYS) or 0
BEST_DAY, WORST_DAY = window_extreme(SH, NDAYS) or (("—", 0), ("—", 0))
HERO_TAG = f"📊 {NDAYS}个交易日复盘 · {SENTI[0]['date'] if SENTI else TD} → {TD}"
HERO_TITLE = (f"{LAST_LBL}：<em>{nm(MAIN, 2)}</em> 仍是主线，"
              f"{WEAK[0]['name'] if WEAK else '—'} 继续弱势")
LEAD = (f"过去 {NDAYS} 个交易日（{SENTI[0]['date'] if SENTI else TD}→{TD}），上证 {WIN_RET:+.1f}%"
        f"（最新 {SH.get('close')}，当日 {SH.get('day', 0):+.2f}%）。{BEST_DAY[0]} 单日 {BEST_DAY[1]:+.2f}% 为区间最强，"
        f"{WORST_DAY[0]} {WORST_DAY[1]:+.2f}% 为最深回撤。最新情绪：涨停 {LAST_S.get('zt', '—')} 家、"
        f"跌停 {LAST_S.get('dt', '—')} 家、炸板率 {LAST_S.get('zb_rate', '—')}%、最高 {LAST_S.get('max_lb', '—')} 板。"
        f"行业主线集中在 {nm(MAIN, 3)}；弱势在 {nm(WEAK, 2)}。所有表格与文字均取自当前 latest.json 与最新持仓快照。")
HERO_META = (f"口径：板块区间涨跌幅（20日=20个交易日）；涨停/炸板/跌停取自东财涨停池。"
             f"数据日期：{DD_TXT}。不同来源日期不一致时，以各自表格标注为准。")

# 情绪阶段：按涨停家数分组
SENTI_MEANING = {"亢奋": "情绪高位，防炸板/分歧", "活跃": "赚钱效应尚可，看持续性",
                 "分歧": "高标分化，控制仓位", "退潮": "亏钱效应，等冰点修复"}
groups = []
for s in SENTI:
    lbl = senti_label(s)
    if groups and groups[-1]["label"] == lbl:
        groups[-1]["rows"].append(s)
    else:
        groups.append({"label": lbl, "rows": [s]})
phase_rows_html = ""
for g in groups[-8:]:
    rs = g["rows"]
    zts = [r.get("zt") or 0 for r in rs]
    dts = [r.get("dt") or 0 for r in rs]
    zbs = [r.get("zb_rate") for r in rs if r.get("zb_rate") is not None]
    lbs = [r.get("max_lb") or 0 for r in rs]
    phase_rows_html += (f"<tr><td class='nm'>{rs[0]['date']} ~ {rs[-1]['date']}</td>"
                        f"<td><span class='tagpill'>{g['label']}</span></td>"
                        f"<td class='dim'>涨停 {min(zts)}–{max(zts)} 家；跌停最高 {max(dts)} 家；"
                        f"炸板率 {min(zbs) if zbs else '—'}–{max(zbs) if zbs else '—'}%；最高 {max(lbs)} 板</td>"
                        f"<td>{SENTI_MEANING.get(g['label'], '—')}</td></tr>")

# 转折点
TURN_NOTE = {"指数异动": "方向选择：看收盘位置与次日延续性", "情绪低点": "左侧观察：冰点后等修复信号",
             "情绪高点": "高位分歧：注意炸板与兑现", "情绪转弱": "退潮确认：降低短线仓位",
             "20日新低": "支撑失守：观察是否放量止跌", "主线切换": "结构切换：跟踪新主线持续性"}
turn_html = ""
for t in TURNS:
    note = TURN_NOTE.get(t.get("type"), "记录：纳入后续复盘")
    turn_html += (f"<div class='tl-item'><div class='tl-dot'></div><div class='tl-body'>"
                  f"<div class='tl-h'><span class='tl-date'>{t.get('date')}</span>"
                  f"<span class='tl-type'>{t.get('type')}</span></div>"
                  f"<div class='tl-txt'>{t.get('text')}</div><div class='tl-note'>{note}</div></div></div>")
LAST_TURN = TURNS[-1] if TURNS else {}
TURNS_TITLE = (f"关键转折点：{LAST_TURN.get('date', '—')} {LAST_TURN.get('type', '—')}，"
               f"共记录 {len(TURNS)} 个节点")

# 右侧确认清单（基于当前数据）
AMT5 = (d.get("amount") or {}).get("avg5") or 0
checks = [
    ("上证站上MA20", SH.get("close", 0) >= (SH.get("ma20") or 0),
     f"{SH.get('close')} vs {SH.get('ma20')}"),
    ("5日均成交≥1.8万亿", AMT5 >= 18000, f"{AMT5 / 10000:.2f}万亿"),
    ("涨停≥100家且炸板率<30%", (LAST_S.get("zt") or 0) >= 100 and (LAST_S.get("zb_rate") or 100) < 30,
     f"{LAST_S.get('zt')}家 / {LAST_S.get('zb_rate')}%"),
    ("科创50站上MA20", K50.get("close", 0) >= (K50.get("ma20") or 0),
     f"{K50.get('close')} vs {K50.get('ma20')}"),
    ("国证2000站上MA20", ZZ.get("close", 0) >= (ZZ.get("ma20") or 0),
     f"{ZZ.get('close')} vs {ZZ.get('ma20')}"),
]
MET_N = sum(1 for _, ok, _ in checks if ok)
checklist_html = "".join(f"<li>{'✅' if ok else '❌'} <b>{name}</b>：{detail}</li>" for name, ok, detail in checks)
if MET_N >= 4:
    CONFIRM_VERDICT = f"右侧确认成立（{MET_N}/5）；可按主线回踩做多，破位再降仓。"
elif MET_N >= 2:
    CONFIRM_VERDICT = f"弱确认/震荡市（{MET_N}/5）；控制仓位，等量能与情绪共振。"
else:
    CONFIRM_VERDICT = f"右侧未确认（{MET_N}/5）；以防御为主，等放量止跌。"

# 三情景（按当前关键位与确认项生成）
SUP = SH.get("ma20") if (SH.get("close") or 0) >= (SH.get("ma20") or 0) else SH.get("lo20")
RES = SH.get("hi20") if (SH.get("hi20") or 0) > (SH.get("close") or 0) else round((SH.get("close") or 0) * 1.03, 2)
SUP = SUP or round((SH.get("close") or 0) * 0.97, 2)
opt_p = min(0.55, max(0.20, 0.15 + 0.08 * MET_N))
pess_p = min(0.45, max(0.15, 0.35 - 0.05 * MET_N))
base_p = round(1 - opt_p - pess_p, 2)
opt_p, pess_p = round(opt_p, 2), round(pess_p, 2)
base_p = round(1 - opt_p - pess_p, 2)
scenario_rows = f"""
<tr><td class="nm">乐观：右侧确认</td><td class="num">{opt_p*100:.0f}%</td>
<td class="dim">站稳 {RES} + 成交≥1.8万亿 + 涨停≥100家</td><td class="num">{RES:.0f}-{RES*1.03:.0f}</td>
<td class="dim">持有主线 {nm(MAIN, 2)}，回踩不破 {SUP:.0f} 可加；不追高</td></tr>
<tr><td class="nm">基准：震荡分化</td><td class="num">{base_p*100:.0f}%</td>
<td class="dim">指数在 {SUP:.0f}-{RES:.0f} 区间，量能持平</td><td class="num">{SUP:.0f}-{RES:.0f}</td>
<td class="dim">结构市：主线回踩低吸，弱势 {nm(WEAK, 2)} 反抽减仓</td></tr>
<tr><td class="nm">悲观：二次探底</td><td class="num">{pess_p*100:.0f}%</td>
<td class="dim">跌破 {SUP:.0f} + 涨停&lt;80 + 炸板率&gt;40%</td><td class="num">{SUP*0.97:.0f}-{SUP:.0f}</td>
<td class="dim">降科技弹性仓，保留现金；等新冰点/放量止跌</td></tr>"""

# 主线集中度与扩散
top_r20 = sorted([r for r in SCAT if r.get("name")], key=lambda x: -(x.get("r20") or 0))[:15]
top_r5 = sorted([r for r in SCAT if r.get("name")], key=lambda x: -(x.get("r5") or 0))[:15]
overlap = len({r["name"] for r in top_r20} & {r["name"] for r in top_r5})
main_top5_avg = sum((m.get("r20") or 0) for m in MAIN[:5]) / max(1, len(MAIN[:5]))
UP20 = d.get("breadth", {}).get("industry_up20", 0)
TOTAL20 = d.get("breadth", {}).get("industry_total", 0)
BR_RATIO = UP20 / max(1, TOTAL20) * 100
MAIN_STATS = (f"行业中位数 20日 {d['industry_median']['r20']:+.1f}% / 5日 {d['industry_median']['r5']:+.1f}%；"
              f"20日上涨 {UP20}/{TOTAL20}（{BR_RATIO:.0f}%）。20日与5日涨幅前15重合 {overlap} 个，"
              f"主线前5平均 20日 {main_top5_avg:+.1f}%，集中度{'高' if main_top5_avg > 8 else ('中' if main_top5_avg > 3 else '低')}。")

# 加速观察池：无 new_start 时用 5日强、20日弱 的行业补足
MAIN_NAMES = {m.get("name") for m in MAIN}
ACC = NEW[:10]
if not ACC:
    ACC = sorted([r for r in SCAT if r.get("name") not in MAIN_NAMES and (r.get("r20") or 0) < d["industry_median"]["r20"]],
                 key=lambda x: -(x.get("r5") or 0))[:10]
acc_rows_html = "".join(f"<tr><td class='nm'>{r['name']}</td><td class='num {cls(r.get('r5'))}'>{sgn(r.get('r5'))}</td>"
                        f"<td class='num {cls(r.get('r20'))}'>{sgn(r.get('r20'))}</td>"
                        f"<td class='num'>{num(r.get('mcap'),0)}</td></tr>" for r in ACC)
ACC_NOTE = ("当前无“20日弱、5日强”的新启动板块；下表按5日涨幅列出仍未转正的行业，作为补涨/扩散观察。"
            if not NEW else "20日仍弱、5日转强的方向；是补涨扩散还是新主线，需后续确认。")

# 妖股统计
MAX_LB = max([int(k) for k in (d.get("ladder") or {})] or [0])
HOT100 = sum(1 for h in HOT if (h.get("r20") or 0) >= 100)
HOT50 = sum(1 for h in HOT if (h.get("r20") or 0) >= 50)
IND_CNT = Counter([IND_FIX.get(h.get("ind"), h.get("ind") or "其他") for h in HOT[:20]]).most_common(2)
TOP_IND_TXT = "、".join(f"{k}（{v}只）" for k, v in IND_CNT) or "—"
THEME0 = THEMES[0] if THEMES else {}
THEME_RET = IND_RET.get(THEME0.get("name"))
YAOGU_DESC = (f"筛选口径：20日涨幅 ≥30%，剔除 ST；样本 {d.get('breadth', {}).get('hot_sample', '—')} 只，"
              f"当前符合 {len(HOT)} 只；涨停次数/最高板来自近 {NDAYS} 个交易日涨停池。")
YAOGU_INTERP = (f"结构解读：① 20日翻倍 {HOT100} 只、≥50% {HOT50} 只，居前 {nm(HOT, 4)}；"
                f"② 行业分布集中度：{TOP_IND_TXT}；"
                f"③ 涨停池题材第一是 {THEME0.get('name', '—')}（{THEME0.get('zt_times', '—')}次），"
                f"对应板块20日 {ps(THEME_RET) if THEME_RET is not None else '—'}——个股妖≠板块强，勿用涨停次数反推板块趋势。")

# 指数/轮动副标题
BEST_IDX = max(IDX.items(), key=lambda kv: kv[1].get("r20") or -999)
WORST_IDX = min(IDX.items(), key=lambda kv: kv[1].get("r20") or 999)
IDX_SUB = (f"{UP20}/{TOTAL20} 个行业20日上涨（{BR_RATIO:.0f}%），行业中位数 {d['industry_median']['r20']:+.1f}%；"
           f"{BEST_IDX[0]} 20日最强（{BEST_IDX[1]['r20']:+.1f}%），{WORST_IDX[0]} 最弱（{WORST_IDX[1]['r20']:+.1f}%）。"
           f"最新交易日 {TD} 指数{'普涨' if sum(1 for v in IDX.values() if (v.get('day') or 0) > 0) >= len(IDX)/2 else '普跌'}，"
           f"上证 {SH.get('day', 0):+.2f}%、创业板 {CY.get('day', 0):+.2f}%。")
IDX_NOTE = (f"近 {NDAYS} 个交易日归一化走势（起点=100）。区间最强单日 {BEST_DAY[0]} {BEST_DAY[1]:+.2f}%，"
            f"最深 {WORST_DAY[0]} {WORST_DAY[1]:+.2f}%。")
ROT_SUB = (f"{TOTAL20} 个行业中 {UP20} 个 20日上涨；20日与5日前15重合 {overlap} 个，说明轮动"
           f"{'较快' if overlap <= 5 else ('中等' if overlap <= 10 else '较慢')}；"
           f"双强 {len(d.get('quadrants', {}).get('主升(双强)', []))} 个、双弱 {len(d.get('quadrants', {}).get('弱势(双弱)', []))} 个。")

# 持仓动态
HT = sorted(hold.get("themes") or [], key=lambda x: -(x.get("weight") or 0))
HOLDINGS = hold.get("holdings") or []
GAIN = sorted([h for h in HOLDINGS if (h.get("chg") or 0) > 0], key=lambda x: -(x.get("chg") or 0))[:4]
LOSE = sorted(HOLDINGS, key=lambda x: (x.get("chg") or 0))[:4]
TECH_KEYS = ("算力/服务器", "半导体", "工业软件", "光模块/光通信", "ETF-人工智能", "ETF-半导体")
tech_w = sum((t.get("weight") or 0) for t in HT if t.get("theme") in TECH_KEYS)
EXCESS = (hold.get("today_chg_w") or 0) - (SH.get("day") or 0)
GAP = [m.get("name") for m in MAIN[:4] if not any(m.get("name") in ((h.get("industry") or "") + (h.get("theme") or "")) for h in HOLDINGS)]
TOP_THEME = HT[0] if HT else {}
HOLD_SUB = (f"持仓快照 {hold.get('generated_at', '—')}：{hold.get('count', '—')} 只、总市值 "
            f"{(hold.get('total_mv_cny') or 0)/10000:.1f} 万元；今日组合加权 {sgn(hold.get('today_chg_w'), 2)}，"
            f"相对上证 {EXCESS:+.2f}pct；科技/成长权重 {tech_w:.1f}%。")
HOLD_CONCL = (f"组合加权 {sgn(hold.get('today_chg_w'), 2)}，最大权重主题是 {TOP_THEME.get('theme', '—')}"
              f"（{TOP_THEME.get('weight', '—')}%）。"
              f"{'科技权重高，指数若回踩 ' + str(SUP) + ' 附近，组合回撤会放大；' if tech_w > 40 else ''}"
              f"建议：① 不在涨停板上追加；② 用 {SUP:.0f} 附近缩量作为加减仓观察点；"
              f"③ 主线缺口：{('、'.join(GAP) if GAP else '无显著缺口')}。")

MAIN_CARD = "<br><br>".join(
    f"<b>{'①②③④⑤'[i] if i < 5 else '·'} {m.get('name')}</b>：20日 {m.get('r20'):+.1f}%、5日 {m.get('r5'):+.1f}%"
    f"{('；领涨 ' + m.get('lead')) if m.get('lead') else ''}" for i, m in enumerate(MAIN[:4])) or "—"
_META_KW = ("东方财富", "题材股", "最近多板", "昨日", "今日", "ST", "次新", "融资", "百元", "低价")
_CON_TOP = [x for x in CON if x.get("name") and not any(m in x["name"] for m in _META_KW)][:2]
if _CON_TOP:
    MAIN_CARD += "<br><br>概念验证：" + "、".join(f"{x['name']} {x['r20']:+.1f}%" for x in _CON_TOP)
WEAK_CARD = "、".join(f"{x['name']} {x['r20']:+.1f}%" for x in WEAK[:5]) or "—"
_fall_pos = [x for x in FALL if (x.get("r20") or 0) > 0]
if _fall_pos:
    WEAK_CARD += ("<br><br>另有<b>高低切换</b>（20日正、5日负）：" + "、".join(
        f"{x['name']}（20日{x['r20']:+.1f}%/5日{x['r5']:+.1f}%）" for x in _fall_pos[:4]))
elif FALL:
    WEAK_CARD += ("<br><br><b>5日转弱</b>（20日未转正）：" + "、".join(
        f"{x['name']}（20日{x['r20']:+.1f}%/5日{x['r5']:+.1f}%）" for x in FALL[:4]))
HOT_CARD = (f"20日涨幅：" + "、".join(f"{h['name']} {h['r20']:+.0f}%" for h in HOT[:4]) + "。"
            f"<br><br>20日翻倍 {HOT100} 只、≥50% {HOT50} 只；最高 {MAX_LB} 板。"
            f"<br><br>涨停池题材：" + "、".join(
                f"{t['name']} {t['zt_times']}次" for t in THEMES[:4]))
TURN_CARD = "<br>".join(
    f"<b>{t.get('date')}</b> {t.get('type')}：{t.get('text')}" for t in TURNS[-3:]) or "—"
TURN_CARD += (f"<br><br><b>当前状态：{LAST_LBL}</b>，涨停 {LAST_S.get('zt', '—')} 家 / "
              f"炸板率 {LAST_S.get('zb_rate', '—')}%；右侧确认 {MET_N}/5 项。")
SUMMARY_CALLOUT = (f"<b>一句话：</b>{NDAYS} 个交易日维度看，上证 {WIN_RET:+.1f}%、"
                   f"科创50 20日 {K50.get('r20', 0):+.1f}%、创业板 60日 {CY.get('r60', 0):+.1f}%；"
                   f"主线为 {nm(MAIN, 2)}，弱势为 {nm(WEAK, 2)}。当前情绪「{LAST_LBL}」，"
                   f"右侧确认 {MET_N}/5 项。{CONFIRM_VERDICT}策略上不追单日涨停，等回踩 {SUP:.0f} 附近缩量再决定；"
                   f"妖股只做情绪、不做趋势。")
HOT_LABEL = f"20日翻倍 {HOT100} 只 · 最高 {MAX_LB} 板"
YAOGU_TITLE = f"{TOP_IND_TXT} 最集中，20日翻倍 {HOT100} 只"
TURN_LABEL = f"{LAST_TURN.get('date', '—')} {LAST_TURN.get('type', '—')}" if LAST_TURN else "—"
WEAK_TITLE = f"弱势：{nm(WEAK, 2)} 20日双弱，{nm(FALL, 2)} 5日转弱"
FALL_NOTE = ("表中为“20日不弱、5日转弱”的相对抗跌方向；其中20日仍为正的属于高低切换，"
             "20日为负的需防补跌。若指数回踩，低波/红利可能相对占优。"
             if FALL else "当前无“20日不弱、5日转弱”的样本。")
_ZT_MAX = max((s.get("zt") or 0) for s in SENTI) if SENTI else 0
_ZT_MIN = min((s.get("zt") or 0) for s in SENTI) if SENTI else 0
SENTI_TITLE = (f"情绪周期：{_ZT_MAX} 家涨停高点 → {_ZT_MIN} 家低点 → 最新 {LAST_S.get('zt', '—')} 家"
               f"（{LAST_LBL}）")
SENTI_NOTE = (f"柱=涨停/跌停家数（左轴），线=炸板率（右轴）。最新 {TD}：涨停 {LAST_S.get('zt', '—')}、"
              f"跌停 {LAST_S.get('dt', '—')}、炸板率 {LAST_S.get('zb_rate', '—')}%、最高 {LAST_S.get('max_lb', '—')} 板；"
              f"较前一日 {('改善' if (LAST_S.get('zt') or 0) > (PREV_S.get('zt') or 0) else '走弱')}。")
LADDER_SUB = (f"最高 {MAX_LB} 板，{sum(len(v) for v in (d.get('ladder') or {}).values())} 只涨停"
              if d.get("ladder") else "当日无涨停梯队数据")
THEME_HEADER = f"涨停池题材热度（{NDAYS}个交易日）"
TRACK_SENTI = (
    f"<li><b>涨停家数</b>：最新 {LAST_S.get('zt', '—')} 家；&gt;150 偏强，80-150 中性，&lt;80 退潮</li>"
    f"<li><b>炸板率</b>：最新 {LAST_S.get('zb_rate', '—')}%；&lt;25% 健康，25-40% 分歧，&gt;40% 转弱</li>"
    f"<li><b>跌停家数</b>：最新 {LAST_S.get('dt', '—')} 家；&lt;10 健康，&gt;30 风险</li>"
    f"<li><b>最高连板</b>：{LAST_S.get('max_lb', '—')} 板；≥5 板说明情绪仍在，≤3 板谨慎</li>"
    f"<li><b>两市成交</b>：5日均 {AMT5/10000:.2f} 万亿；≥1.8 万亿支撑，&lt;1.4 万亿警惕</li>")
_acc_names = "、".join(x.get("name") for x in ACC[:5] if x.get("name"))
TRACK_MAIN = (
    f"<li>{MAIN[0]['name'] if MAIN else '主线'} 5日 {ps(MAIN[0].get('r5') if MAIN else None)}——主线是否还在</li>"
    f"<li>{MAIN[1]['name'] if len(MAIN) > 1 else '次主线'} 5日 {ps(MAIN[1].get('r5') if len(MAIN) > 1 else None)}——持续性验证</li>"
    f"<li>加速观察：{_acc_names or '—'} 能否从“5日强”转为“20日强”</li>"
    f"<li>国证2000 {ZZ.get('close')} vs MA20 {ZZ.get('ma20')}——行情是否扩散到小盘</li>"
    f"<li>上证关键位：现价 {SH.get('close')} / 支撑 {SUP:.0f} / 压力 {RES:.0f}；创业板 MA20 {CY.get('ma20')}</li>")
CONCEPT_NOTE = "、".join(f"{x['name']} {x['r20']:+.1f}%" for x in _CON_TOP) or "—"
ACC_NAMES = "、".join(x["name"] for x in ACC[:5]) or "—"
HOLD_TITLE = (f"📌 持仓影响：{TOP_THEME.get('theme', '—')} 权重 {TOP_THEME.get('weight', '—')}%，"
              f"组合当日 {sgn(hold.get('today_chg_w'), 2)}")
HOLD_SUB_HTML = (f"持仓快照 {hold.get('generated_at', '—')}：{hold.get('count', '—')} 只、总市值 "
                 f"{(hold.get('total_mv_cny') or 0)/10000:.1f} 万元；今日组合加权 "
                 f"<b class='{cls(hold.get('today_chg_w'))}'>{sgn(hold.get('today_chg_w'), 2)}</b>，"
                 f"上证 {SH.get('day', 0):+.2f}%，相对 {EXCESS:+.2f}pct；科技/成长权重 {tech_w:.1f}%。")
HOLD_TECH_NOTE = (f"科技权重 {tech_w:.1f}%；最大主题 {TOP_THEME.get('theme', '—')}"
                  f"（{TOP_THEME.get('weight', '—')}%，当日 {sgn(TOP_THEME.get('chg_w'), 2)}）。"
                  f"与当前主线 {nm(MAIN, 2)} {'方向一致' if tech_w > 30 else '关联度一般'}。")
GAIN_HTML = "<br>".join(f"{h.get('name')} {sgn(h.get('chg'), 2)} / 累计 {sgn(h.get('pnl_pct'), 1)}"
                        for h in GAIN) or "当日无上涨持仓"
LOSE_HTML = "<br>".join(f"{h.get('name')} {sgn(h.get('chg'), 2)} / 累计 {sgn(h.get('pnl_pct'), 1)}"
                        for h in LOSE) or "—"
GAP_HTML = ("、".join(GAP) if GAP else "无显著缺口")
SRC = d.get("sources") or {}
SOURCE_TEXT = (f"指数：{SRC.get('index', '新浪')}；涨停/炸板/跌停池：{SRC.get('pool', '东财 push2ex')}；"
               f"板块：{SRC.get('board', '—')}；成交额：{SRC.get('amount', '—')}。数据日期：{DD_TXT}。")
_ADV_TS = [str(a.get("updated_at") or a.get("created_at") or "") for a in ADVICE]
_ADV_TS = max([x for x in _ADV_TS if x] or ["—"])
SELF_CHECK = (f"latest.json 生成于 {GEN}（trade_date={TD}）；数据日期：{DD_TXT}；"
              f"本期建议 {len(ADVICE)} 条，最新生成 {_ADV_TS}；"
              f"持仓快照 {hold.get('generated_at') or '—'}（quote_ok={hold.get('quote_ok', '—')}）。")
IDX_TITLE = (f"{BEST_IDX[0]} 20日最强 {BEST_IDX[1]['r20']:+.1f}%，"
             f"{WORST_IDX[0]} 最弱 {WORST_IDX[1]['r20']:+.1f}%")
ROT_TITLE = (f"双强 {len(d.get('quadrants', {}).get('主升(双强)', []))} 个 / "
             f"双弱 {len(d.get('quadrants', {}).get('弱势(双弱)', []))} 个，20日与5日前15重合 {overlap} 个")
MAIN_TITLE = nm(MAIN, 2)
MAIN_DESC = (f"{len(MAIN)} 个行业满足“20日≥行业中位数+5pct 且 5日≥中位数”；"
             f"概念端交叉验证：{CONCEPT_NOTE}。主线下方的加速池用于观察扩散方向。")
LADDER_TITLE = f"{TD} 连板梯队"

CSS = r"""
:root{--bg:#f5f6f8;--bg2:#fff;--card:#fff;--bd:#e4e7ec;--bd2:#d3d8e0;--t:#1b2230;--t2:#4b5565;--tm:#8a94a6;
--red:#d64545;--redbg:#fdeceb;--green:#17936b;--greenbg:#e8f6f0;--blue:#2563eb;--bluebg:#eaf1fe;
--purple:#7c5cd6;--purplebg:#f1ecfd;--gold:#b7791f;--goldbg:#fdf5e6;--gray:#6b7280;--graybg:#f3f4f6;
--shadow:0 1px 3px rgba(16,24,40,.06),0 1px 2px rgba(16,24,40,.04)}
html[data-theme="dark"]{--bg:#0f1115;--bg2:#14171d;--card:#171b22;--bd:#252b35;--bd2:#333b48;--t:#e6e9ef;--t2:#a9b1bf;--tm:#77808f;
--red:#ff7b72;--redbg:#3a1e1e;--green:#3fd08e;--greenbg:#123027;--blue:#6ea8fe;--bluebg:#16233c;
--purple:#b39cf5;--purplebg:#241c3d;--gold:#e0b04a;--goldbg:#332813;--gray:#9ca3af;--graybg:#1f242c;
--shadow:0 1px 3px rgba(0,0,0,.4)}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--t);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-size:15px;line-height:1.7;-webkit-font-smoothing:antialiased}
a{color:var(--blue);text-decoration:none}
.wrap{max-width:1240px;margin:0 auto;padding:0 20px}
header{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.88);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);border-bottom:1px solid var(--bd)}
html[data-theme="dark"] header{background:rgba(20,23,29,.9)}
.hd{display:flex;align-items:center;gap:12px;height:58px}
.logo{width:30px;height:30px;border-radius:8px;background:linear-gradient(135deg,#2563eb,#7c5cd6);display:grid;place-items:center;color:#fff;font-weight:800;font-size:13px}
.hd h1{font-size:15px;font-weight:700}.hd .sub{font-size:12px;color:var(--tm)}.hd .sp{flex:1}
.degrade{margin:14px 0 0;padding:9px 12px;border-radius:9px;background:var(--goldbg);color:var(--gold);border:1px solid color-mix(in srgb,var(--gold) 30%,transparent);font-size:12.5px}
.btn{border:1px solid var(--bd2);background:var(--card);color:var(--t2);border-radius:8px;padding:6px 11px;font-size:12.5px;cursor:pointer}
.btn:hover{border-color:var(--blue);color:var(--blue)}
nav{position:sticky;top:58px;z-index:49;background:var(--bg2);border-bottom:1px solid var(--bd);overflow-x:auto}
nav .wrap{display:flex;gap:2px;padding:7px 20px;white-space:nowrap}
nav a{font-size:12.5px;color:var(--t2);padding:5px 9px;border-radius:999px}
nav a:hover{background:var(--bluebg);color:var(--blue)}
.hero{padding:38px 0 8px}
.tag{display:inline-flex;gap:6px;font-size:12px;font-weight:600;color:var(--blue);background:var(--bluebg);padding:4px 10px;border-radius:999px;margin-bottom:14px}
.hero h2{font-size:33px;line-height:1.28;font-weight:800;letter-spacing:-.5px;margin-bottom:10px}
.hero h2 em{font-style:normal;background:linear-gradient(135deg,#2563eb,#7c5cd6);-webkit-background-clip:text;background-clip:text;color:transparent}
.hero p.lead{font-size:15.5px;color:var(--t2);max-width:940px}
.hero .meta{margin-top:10px;font-size:12.5px;color:var(--tm)}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:22px 0 8px}
.kpi{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:14px;box-shadow:var(--shadow)}
.kpi .k{font-size:12px;color:var(--tm)}.kpi .v{font-size:22px;font-weight:800;margin:3px 0}
.kpi .s{font-size:12px;color:var(--t2)}
.up{color:var(--red)}.down{color:var(--green)}.flat{color:var(--gray)}
section{margin:30px 0}
h3.sec{font-size:20px;font-weight:800;margin-bottom:4px;display:flex;align-items:center;gap:8px}
h3.sec .n{font-size:12px;font-weight:700;color:var(--blue);background:var(--bluebg);border-radius:6px;padding:2px 7px}
.sec-desc{color:var(--tm);font-size:13px;margin-bottom:14px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:18px;box-shadow:var(--shadow);margin:12px 0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{font-size:12px;color:var(--tm);font-weight:600;text-align:right;padding:8px 7px;border-bottom:1px solid var(--bd2);white-space:nowrap}
th:first-child,th.nm{text-align:left}
td{padding:7px;border-bottom:1px solid var(--bd);text-align:right;white-space:nowrap}
td.nm{text-align:left;font-weight:600}td.dim{color:var(--tm);text-align:left;font-size:12.5px;font-weight:400}
td.rk{color:var(--tm);width:24px;font-size:12px}
.num{font-variant-numeric:tabular-nums}
.chart{width:100%;height:360px}.chart-s{height:320px}
.callout{border-left:4px solid var(--blue);background:var(--bluebg);padding:12px 14px;border-radius:0 10px 10px 0;font-size:13.5px;color:var(--t2);margin:10px 0}
.callout.warn{border-color:var(--gold);background:var(--goldbg)}
.callout.red{border-color:var(--red);background:var(--redbg)}
.qcard{border:1px solid var(--bd);border-radius:12px;padding:12px;background:var(--bg2)}
.qcard.red{border-top:3px solid var(--red)}.qcard.gold{border-top:3px solid var(--gold)}
.qcard.blue{border-top:3px solid var(--blue)}.qcard.gray{border-top:3px solid var(--gray)}
.qh{display:flex;flex-direction:column;margin-bottom:8px}
.qh b{font-size:13.5px}.qh span{font-size:11.5px;color:var(--tm)}
.qrow{display:flex;align-items:center;gap:6px;font-size:12.5px;padding:3px 0;border-bottom:1px dashed var(--bd)}
.qrow:last-child{border:0}.qn{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.qv,.qv2{width:52px;text-align:right;font-variant-numeric:tabular-nums}.qv2{opacity:.75}
.timeline{position:relative;margin-left:8px;padding-left:20px;border-left:2px solid var(--bd2)}
.tl-item{position:relative;padding:0 0 18px 10px}
.tl-dot{position:absolute;left:-27px;top:5px;width:10px;height:10px;border-radius:50%;background:var(--blue);border:2px solid var(--bg)}
.tl-item:nth-child(6) .tl-dot{background:var(--red);width:13px;height:13px;left:-29px}
.tl-h{display:flex;gap:8px;align-items:center}
.tl-date{font-weight:700;font-variant-numeric:tabular-nums}
.tl-type{font-size:11px;color:var(--blue);background:var(--bluebg);padding:1px 7px;border-radius:999px}
.tl-txt{font-size:13.5px;color:var(--t2);margin-top:2px}
.tl-note{font-size:12px;color:var(--tm);margin-top:1px}
.lrow{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px dashed var(--bd);font-size:13px}
.lbadge{min-width:34px;text-align:center;font-weight:800;font-size:12px;color:#fff;background:linear-gradient(135deg,#d64545,#b7791f);border-radius:6px;padding:2px 6px}
.ltxt{flex:1;color:var(--t2)}.ldim{color:var(--tm);font-size:11.5px}
.tagpill{font-size:11.5px;padding:2px 7px;border-radius:999px;background:var(--purplebg);color:var(--purple);white-space:nowrap}
.adv-type{font-size:11px;font-weight:800;padding:2px 7px;border-radius:6px;background:var(--bluebg);color:var(--blue);white-space:nowrap}
.adv-kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:12px 0}
.adv-kpi{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:10px 12px;box-shadow:var(--shadow)}
.adv-kpi small{display:block;font-size:11px;color:var(--tm)}
.adv-kpi b{font-size:18px;font-variant-numeric:tabular-nums}
@media(max-width:900px){.adv-kpis{grid-template-columns:repeat(3,1fr)}}
@media(max-width:600px){.adv-kpis{grid-template-columns:1fr 1fr}}
.note{font-size:12px;color:var(--tm);line-height:1.6}
ul.risk{padding-left:18px;font-size:13.5px;color:var(--t2)}ul.risk li{margin:4px 0}
.foot{border-top:1px solid var(--bd);margin-top:34px;padding:18px 0 40px;font-size:12px;color:var(--tm)}
@media(max-width:1000px){.kpis{grid-template-columns:repeat(3,1fr)}.grid4{grid-template-columns:1fr 1fr}.grid2,.grid3{grid-template-columns:1fr}.chart{height:300px}}
@media(max-width:640px){.kpis{grid-template-columns:1fr 1fr}.hero h2{font-size:26px}.grid4{grid-template-columns:1fr}}
"""

JS = r"""
const D = __DATA__;
let charts = [];
function themeColors(){
  const dark = document.documentElement.getAttribute('data-theme')==='dark';
  return {axis: dark?'#77808f':'#8a94a6', split: dark?'#252b35':'#e4e7ec', text: dark?'#e6e9ef':'#1b2230',
          red: dark?'#ff7b72':'#d64545', green: dark?'#3fd08e':'#17936b', blue: dark?'#6ea8fe':'#2563eb',
          gold: dark?'#e0b04a':'#b7791f', gray: dark?'#9ca3af':'#6b7280', bg:'transparent'};
}
function initChart(el){ const c=echarts.init(el,null,{renderer:'canvas'}); charts.push(c); return c; }
function renderCharts(){
  charts.forEach(c=>c.dispose()); charts=[];
  const C=themeColors();
  // 1 index normalized
  const dates=(D.indexes['上证指数']||[]).map(x=>x.d).slice(-35);
  const names=['上证指数','创业板指','科创50','中证1000'];
  const palette=[C.blue,C.red,'#7c5cd6',C.gold];
  const series=names.map((n,i)=>{
    const arr=(D.indexes[n]||[]).slice(-35); const base=arr.length?arr[0].c:1;
    return {name:n,type:'line',smooth:true,symbol:'none',lineStyle:{width:2,color:palette[i]},
      itemStyle:{color:palette[i]},data:arr.map(x=>+(x.c/base*100).toFixed(2)),
      emphasis:{focus:'series'}};
  });
  const c1=initChart(document.getElementById('chartIndex'));
  c1.setOption({grid:{left:44,right:16,top:36,bottom:30},legend:{top:0,textStyle:{color:C.axis,fontSize:11}},
    tooltip:{trigger:'axis',valueFormatter:v=>v.toFixed(1)},
    xAxis:{type:'category',data:dates,axisLabel:{color:C.axis,fontSize:10},axisLine:{lineStyle:{color:C.split}}},
    yAxis:{type:'value',scale:true,axisLabel:{color:C.axis,fontSize:10},splitLine:{lineStyle:{color:C.split}}},
    series:series});
  // 2 scatter
  const pts=(D.scatter||[]).map(p=>({value:[p.r20,p.r5,p.mcap,p.name],name:p.name}));
  const redPts=pts.filter(p=>p.value[0]>=D.med.r20&&p.value[1]>=D.med.r5).length;
  const c2=initChart(document.getElementById('chartScatter'));
  c2.setOption({grid:{left:50,right:20,top:30,bottom:40},
    tooltip:{formatter:p=>`${p.value[3]}<br/>20日 ${p.value[0].toFixed(1)}% · 5日 ${p.value[1].toFixed(1)}%<br/>市值 ${p.value[2]!=null?p.value[2].toFixed(0)+'亿':'—'}`},
    xAxis:{name:'20日涨跌幅 %',nameTextStyle:{color:C.axis,fontSize:11},axisLabel:{color:C.axis,fontSize:10},
      splitLine:{lineStyle:{color:C.split}},axisLine:{lineStyle:{color:C.split}}},
    yAxis:{name:'5日涨跌幅 %',nameTextStyle:{color:C.axis,fontSize:11},axisLabel:{color:C.axis,fontSize:10},
      splitLine:{lineStyle:{color:C.split}},axisLine:{lineStyle:{color:C.split}}},
    series:[{type:'scatter',data:pts,symbolSize:p=>Math.max(4,Math.min(12,Math.sqrt(p[2]||0)/12)),
      itemStyle:{color:p=>(p.value[0]>=D.med.r20&&p.value[1]>=D.med.r5)?C.red:(p.value[0]>=D.med.r20&&p.value[1]<D.med.r5)?C.gold:(p.value[0]<D.med.r20&&p.value[1]>=D.med.r5)?C.blue:C.gray,opacity:.75},
      label:{show:true,formatter:p=>(Math.abs(p.value[0])>=10||Math.abs(p.value[1])>=14)?p.value[3]:'',position:'top',color:C.axis,fontSize:10},
      labelLayout:{hideOverlap:true},
      markLine:{silent:true,symbol:'none',lineStyle:{type:'dashed',color:C.axis,width:1},
        data:[{xAxis:D.med.r20},{yAxis:D.med.r5}],label:{show:false}}}]});
  // 3 sentiment
  const sd=D.senti.map(x=>x.date.slice(5));
  const c3=initChart(document.getElementById('chartSenti'));
  c3.setOption({grid:{left:44,right:48,top:36,bottom:30},legend:{top:0,textStyle:{color:C.axis,fontSize:11}},
    tooltip:{trigger:'axis'},
    xAxis:{type:'category',data:sd,axisLabel:{color:C.axis,fontSize:10},axisLine:{lineStyle:{color:C.split}}},
    yAxis:[{type:'value',axisLabel:{color:C.axis,fontSize:10},splitLine:{lineStyle:{color:C.split}}},
           {type:'value',max:100,axisLabel:{color:C.axis,fontSize:10,formatter:'{value}%'},splitLine:{show:false}}],
    series:[
      {name:'涨停家数',type:'bar',data:D.senti.map(x=>x.zt),itemStyle:{color:C.red,borderRadius:[3,3,0,0]},barMaxWidth:18},
      {name:'跌停家数',type:'bar',data:D.senti.map(x=>x.dt),itemStyle:{color:C.green,borderRadius:[3,3,0,0]},barMaxWidth:18},
      {name:'炸板率',type:'line',yAxisIndex:1,data:D.senti.map(x=>x.zb_rate),smooth:true,symbolSize:5,
       lineStyle:{color:C.blue,width:2},itemStyle:{color:C.blue}}]});
  // 4 themes
  const th=(D.themes||[]).slice(0,12).reverse();
  const c4=initChart(document.getElementById('chartTheme'));
  c4.setOption({grid:{left:96,right:28,top:12,bottom:20},
    tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},
    xAxis:{type:'value',axisLabel:{color:C.axis,fontSize:10},splitLine:{lineStyle:{color:C.split}}},
    yAxis:{type:'category',data:th.map(x=>x.name),axisLabel:{color:C.axis,fontSize:11},axisLine:{lineStyle:{color:C.split}}},
    series:[{type:'bar',data:th.map(x=>x.zt_times),itemStyle:{color:C.blue,borderRadius:[0,4,4,0]},
      label:{show:true,position:'right',color:C.axis,fontSize:10}}]});
  window.addEventListener('resize',()=>charts.forEach(c=>c.resize()),{once:true});
}
function toggleTheme(){
  const h=document.documentElement, cur=h.getAttribute('data-theme');
  const nxt=cur==='dark'?'light':'dark'; h.setAttribute('data-theme',nxt);
  localStorage.setItem('mkt_theme',nxt); document.getElementById('btnTheme').textContent=nxt==='dark'?'☀️ 白天':'🌙 夜间';
  renderCharts();
}
(function(){
  const saved=localStorage.getItem('mkt_theme')||'light';
  document.documentElement.setAttribute('data-theme',saved);
  document.getElementById('btnTheme').textContent=saved==='dark'?'☀️ 白天':'🌙 夜间';
  document.getElementById('btnTheme').addEventListener('click',toggleTheme);
  renderCharts();
})();
"""

amt_series = (d.get("amount") or {}).get("series") or []
amt_last = amt_series[-1] if amt_series else None
amt5 = (d.get("amount") or {}).get("avg5")
breadth = d.get("breadth") or {}
kpi = {
    "上证": (IDX["上证指数"]["close"], IDX["上证指数"]["day"], "20日 " + sgn(IDX["上证指数"]["r20"])),
    "创业板指": (IDX["创业板指"]["close"], IDX["创业板指"]["day"], "20日 " + sgn(IDX["创业板指"]["r20"])),
    "科创50": (IDX["科创50"]["close"], IDX["科创50"]["day"], "20日 " + sgn(IDX["科创50"]["r20"])),
    "涨停家数": (SENTI[-1]["zt"], None, f"炸板率 {SENTI[-1]['zb_rate']}% · 最高 {SENTI[-1]['max_lb']} 板"),
    "两市成交": ((round(amt5 / 10000, 2) if amt5 else None), None,
               (f"万亿 · {amt_last['d']} 单日 {amt_last['amt'] / 10000:.1f} 万亿" if amt_last else "万亿")),
    "行业中位": (d["industry_median"]["r20"], None,
               f"20日涨跌幅 · 宽度 {breadth.get('industry_up20', '—')}/{breadth.get('industry_total', '—')}"),
}
kpi_html = ""
for k, (v, chg, sub) in kpi.items():
    if k == "涨停家数":
        val = f"{v}<span style='font-size:13px;color:var(--tm)'> 家</span>"
    elif k == "两市成交":
        val = (f"{v}<span style='font-size:13px;color:var(--tm)'> 万亿</span>"
               if v is not None else "—")
    elif k == "行业中位":
        val = f"<span class='{cls(v)}'>{sgn(v)}</span>"
    elif k in ("上证", "创业板指", "科创50"):
        val = f"{v}<span style='font-size:13px;color:var(--tm)'> 点</span>"
    else:
        val = v
    kpi_html += f"""<div class="kpi"><div class="k">{k}</div><div class="v">{val}</div>
<div class="s">{sub}</div></div>"""

html = """<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>A股市场主线与妖股生态 · 多周复盘（截至 __TD__）</title>
<script src="echarts.min.js"></script>
<style>__CSS__</style>
</head>
<body>
<header><div class="wrap hd">
  <div class="logo">市</div><div><h1>市场主线 · 多周复盘</h1><div class="sub">数据截至 __TD__ 收盘 · 生成 __GEN__</div></div>
  <div class="sp"></div>
  <button class="btn" id="btnTheme">🌙 夜间</button>
</div></header>
<nav><div class="wrap">
  <a href="#summary">结论</a><a href="#advice">💡 建议</a><a href="#review">🧾 建议跟踪</a><a href="#index">指数</a><a href="#rotation">轮动与象限</a>
  <a href="#mainline">主线</a><a href="#weak">弱势</a><a href="#yaogu">妖股题材</a>
  <a href="#sentiment">情绪周期</a><a href="#turns">转折点</a><a href="#scenario">情景与跟踪</a>
  <a href="#holdings">持仓影响</a><a href="#method">口径</a>
</div></nav>

<div class="wrap">
__DEG__
<div class="hero">
  <div class="tag">__HERO_TAG__</div>
  <h2>__HERO_TITLE__</h2>
  <p class="lead">__LEAD__</p>
  <div class="meta">__HERO_META__</div>
</div>

<div class="kpis">__KPI__</div>

<section id="summary">
  <h3 class="sec"><span class="n">01</span>结论速览</h3>
  <div class="grid4">
    <div class="card"><div class="qh"><b>🔥 主线（多周持续）</b><span>20日与5日双强</span></div>
      <div class="note">__MAIN_CARD__</div></div>
    <div class="card"><div class="qh"><b>❄️ 弱势（多周走弱）</b><span>20日与5日双弱</span></div>
      <div class="note">__WEAK_CARD__</div></div>
    <div class="card"><div class="qh"><b>👻 妖股与题材</b><span>__HOT_LABEL__</span></div>
      <div class="note">__HOT_CARD__</div></div>
    <div class="card"><div class="qh"><b>🧭 关键转折点</b><span>__TURN_LABEL__</span></div>
      <div class="note">__TURN_CARD__</div></div>
  </div>
  <div class="callout warn">__SUMMARY_CALLOUT__</div>
</section>

__ADVICE_BLOCK__

<section id="index">
  <h3 class="sec"><span class="n">04</span>指数：__IDX_TITLE__</h3>
  <div class="sec-desc">__IDX_SUB__</div>
  <div class="card">
    <table><thead><tr><th>指数</th><th>收盘</th><th>当日</th><th>5日</th><th>10日</th><th>20日</th><th>60日</th><th>MA20</th><th>20日位置</th></tr></thead>
    <tbody>__INDEX_ROWS__</tbody></table>
  </div>
  <div class="card"><div class="chart" id="chartIndex"></div>
    <div class="note">__IDX_NOTE__</div>
  </div>
</section>

<section id="rotation">
  <h3 class="sec"><span class="n">05</span>轮动与强弱象限：__ROT_TITLE__</h3>
  <div class="sec-desc">__ROT_SUB__</div>
  <div class="card"><div class="chart chart-s" id="chartScatter"></div>
    <div class="note">横轴=20日涨跌幅，纵轴=5日涨跌幅，气泡≈市值。右上=主升（红），左上=高位回落（金），右下=新启动（蓝），左下=弱势（灰）。虚线为行业中位数。</div>
  </div>
  <div class="grid4">__QUADS__</div>
</section>

<section id="mainline">
  <h3 class="sec"><span class="n">06</span>主线拆解：__MAIN_TITLE__</h3>
  <div class="sec-desc">__MAIN_DESC__</div>
  <div class="grid2">
    <div class="card"><div class="qh"><b>行业主线榜（20日 top12）</b><span>20日≥行业中位数+5pct 且 5日≥中位数</span></div>
      <table><thead><tr><th>#</th><th>板块</th><th>20日</th><th>5日</th><th>市值(亿)</th><th>领涨</th></tr></thead><tbody>__MAIN_ROWS__</tbody></table>
    </div>
    <div class="card"><div class="qh"><b>概念主线（剔除元概念）</b><span>与行业主线交叉验证</span></div>
      <table><thead><tr><th>概念</th><th>20日</th><th>5日</th></tr></thead><tbody>__CONCEPT_ROWS__</tbody></table>
      <div class="callout" style="margin-top:12px"><b>概念端：</b>__CONCEPT_NOTE__</div>
    </div>
  </div>
  <div class="grid2">
    <div class="card"><div class="qh"><b>5日加速观察池</b><span>20日仍弱、5日转强——补涨扩散还是新主线？</span></div>
      <table><thead><tr><th>板块</th><th>5日</th><th>20日</th><th>市值(亿)</th></tr></thead><tbody>__ACC_ROWS__</tbody></table>
      <div class="note" style="margin-top:6px">__ACC_NOTE__</div>
    </div>
    <div class="card"><div class="qh"><b>集中度与扩散</b><span>主线有多窄、轮动有多快</span></div>
      <div class="note">__MAIN_STATS__</div>
      <div class="note" style="margin-top:8px">5日涨幅居前（未在主线）：__ACC_NAMES__。</div>
    </div>
  </div>
</section>

<section id="weak">
  <h3 class="sec"><span class="n">07</span>__WEAK_TITLE__</h3>
  <div class="grid2">
    <div class="card"><div class="qh"><b>持续弱势（20日 &amp; 5日双弱）</b><span>回避，反弹也难有超额</span></div>
      <table><thead><tr><th>板块</th><th>20日</th><th>5日</th><th>市值(亿)</th></tr></thead><tbody>__WEAK_ROWS__</tbody></table>
    </div>
    <div class="card"><div class="qh"><b>5日转弱（20日不弱）</b><span>高低切换的另一端</span></div>
      <table><thead><tr><th>板块</th><th>20日</th><th>5日</th></tr></thead><tbody>__FALL_ROWS__</tbody></table>
      <div class="note" style="margin-top:6px">__FALL_NOTE__</div>
    </div>
  </div>
</section>

<section id="yaogu">
  <h3 class="sec"><span class="n">08</span>妖股生态：__YAOGU_TITLE__</h3>
  <div class="sec-desc">__YAOGU_DESC__</div>
  <div class="card">
    <table><thead><tr><th>#</th><th>名称</th><th>代码</th><th>20日</th><th>5日</th><th>涨停次数</th><th>最高板</th><th>行业</th><th>市值(亿)</th></tr></thead>
    <tbody>__HOT_ROWS__</tbody></table>
  </div>
  <div class="grid2">
    <div class="card"><div class="qh"><b>__LADDER_TITLE__</b><span>__LADDER_SUB__</span></div>__LADDER__</div>
    <div class="card"><div class="qh"><b>__THEME_HEADER__</b><span>按涨停次数聚合，注意与板块趋势区分</span></div>
      <table><thead><tr><th>行业</th><th>涨停次数</th><th>个股数</th><th>最高板</th></tr></thead><tbody>__THEME_ROWS__</tbody></table>
    </div>
  </div>
  <div class="card"><div class="chart chart-s" id="chartTheme"></div></div>
  <div class="callout">__YAOGU_INTERP__</div>
</section>

<section id="sentiment">
  <h3 class="sec"><span class="n">09</span>__SENTI_TITLE__</h3>
  <div class="card"><div class="chart" id="chartSenti"></div>
    <div class="note">__SENTI_NOTE__</div>
  </div>
  <div class="card">
    <table><thead><tr><th>阶段</th><th>状态</th><th>关键读数</th><th>含义</th></tr></thead><tbody>__PHASES__</tbody></table>
  </div>
</section>

<section id="turns">
  <h3 class="sec"><span class="n">10</span>__TURNS_TITLE__</h3>
  <div class="card"><div class="timeline">__TURNS__</div></div>
  <div class="callout red"><b>右侧确认清单（__MET_N__/5）：</b><ul class="risk">__CHECKLIST__</ul><b>结论：</b>__CONFIRM_VERDICT__</div>
</section>

<section id="scenario">
  <h3 class="sec"><span class="n">11</span>后续情景与跟踪清单</h3>
  <div class="card">
    <table><thead><tr><th>情景</th><th>概率</th><th>触发条件</th><th>指数区间</th><th>操作</th></tr></thead><tbody>
      __SCENARIO_ROWS__
    </tbody></table>
  </div>
  <div class="grid2">
    <div class="card"><div class="qh"><b>每日情绪跟踪</b><span>收盘后 5 分钟即可判断</span></div>
      <ul class="risk">__TRACK_SENTI__</ul></div>
    <div class="card"><div class="qh"><b>主线与关键位跟踪</b><span>决定超额收益的方向</span></div>
      <ul class="risk">__TRACK_MAIN__</ul></div>
  </div>
</section>

<section id="holdings">
  <h3 class="sec"><span class="n">12</span>__HOLD_TITLE__</h3>
  <div class="sec-desc">__HOLD_SUB_HTML__</div>
  <div class="grid3">
    <div class="card"><div class="k">科技/成长仓位（算力+半导体+光模块+工业软件+AI/芯片ETF）</div>
      <div class="v" style="font-size:26px;font-weight:800">__TECHW__%</div>
      <div class="note">__HOLD_TECH_NOTE__</div></div>
    <div class="card"><div class="k">当日上涨 / 强势持仓</div><div class="note" style="margin-top:8px">__GAIN_HTML__</div></div>
    <div class="card"><div class="k">当日拖累 / 主线缺口</div><div class="note" style="margin-top:8px">__LOSE_HTML__<br><br>
      <b>主线缺口</b>：__GAP_HTML__</div></div>
  </div>
  <div class="card">
    <table><thead><tr><th>主题</th><th>只数</th><th>权重</th><th>当日加权</th><th>累计浮盈</th><th>成员</th></tr></thead><tbody>__HOLD_ROWS__</tbody></table>
  </div>
  <div class="callout warn"><b>持仓结论：</b>__HOLD_CONCL__</div>
</section>

<section id="method">
  <h3 class="sec"><span class="n">13</span>数据口径与风险声明</h3>
  <div class="card"><div class="note">
    <b>数据自检：</b>__SELF_CHECK__<br><br>
    <b>数据来源：</b>__SOURCE_TEXT__<br><br>
    <b>口径说明：</b>① 板块涨跌幅为板块指数区间涨幅，20日=20个交易日（约4周），5日=最近5个交易日；② 涨停/炸板/跌停家数含 20cm 标的；③ 妖股筛选为涨停池候选（近__NDAYS__个交易日）中20日涨幅 ≥30% 且剔除 ST、上市不足90日；④ “行业主线”要求 20日 ≥ 行业中位数+5pct 且 5日 ≥ 中位数，已剔除昨日连板、次新、融资融券等元板块；⑤ 个股榜单用于妖股与强势股，不用于市场宽度统计。<br><br>
    <b>风险声明：</b>本报告为量化复盘，不构成投资建议。政策底不等于市场底，单日长阳后的次周波动通常放大；妖股、连板股波动极大，严禁以本报告作为追高依据。数据可能存在接口延迟或口径差异，关键结论请以交易所公告与实时行情为准。
  </div></div>
</section>

<div class="foot">
  Buddy Stock · 市场主线多周复盘 · 生成于 __GEN__ · 数据截至 __TD__ 收盘<br>
  报告路径：stock_platform/报告/分析报告/专题研究/ · 数据：stock_platform/报告/市场主线/latest.json
</div>
</div>

<script>__JS__</script>
</body></html>
"""

html = (html.replace("__CSS__", CSS)
        .replace("__JS__", JS.replace("__DATA__", json.dumps(chart_data, ensure_ascii=False)))
        .replace("__TD__", TD).replace("__GEN__", GEN).replace("__DEG__", DEG_HTML)
        .replace("__KPI__", kpi_html)
        .replace("__ADVICE_BLOCK__", advice_block)
        .replace("__HERO_TAG__", HERO_TAG)
        .replace("__HERO_TITLE__", HERO_TITLE)
        .replace("__LEAD__", LEAD)
        .replace("__HERO_META__", HERO_META)
        .replace("__MAIN_CARD__", MAIN_CARD)
        .replace("__WEAK_CARD__", WEAK_CARD)
        .replace("__HOT_LABEL__", HOT_LABEL)
        .replace("__HOT_CARD__", HOT_CARD)
        .replace("__TURN_LABEL__", TURN_LABEL)
        .replace("__TURN_CARD__", TURN_CARD)
        .replace("__SUMMARY_CALLOUT__", SUMMARY_CALLOUT)
        .replace("__IDX_TITLE__", IDX_TITLE)
        .replace("__IDX_SUB__", IDX_SUB)
        .replace("__IDX_NOTE__", IDX_NOTE)
        .replace("__ROT_TITLE__", ROT_TITLE)
        .replace("__ROT_SUB__", ROT_SUB)
        .replace("__MAIN_TITLE__", MAIN_TITLE)
        .replace("__MAIN_DESC__", MAIN_DESC)
        .replace("__CONCEPT_NOTE__", CONCEPT_NOTE)
        .replace("__ACC_ROWS__", acc_rows_html)
        .replace("__ACC_NOTE__", ACC_NOTE)
        .replace("__MAIN_STATS__", MAIN_STATS)
        .replace("__ACC_NAMES__", ACC_NAMES)
        .replace("__WEAK_TITLE__", WEAK_TITLE)
        .replace("__FALL_NOTE__", FALL_NOTE)
        .replace("__YAOGU_TITLE__", YAOGU_TITLE)
        .replace("__YAOGU_DESC__", YAOGU_DESC)
        .replace("__LADDER_TITLE__", LADDER_TITLE)
        .replace("__LADDER_SUB__", LADDER_SUB)
        .replace("__THEME_HEADER__", THEME_HEADER)
        .replace("__YAOGU_INTERP__", YAOGU_INTERP)
        .replace("__SENTI_TITLE__", SENTI_TITLE)
        .replace("__SENTI_NOTE__", SENTI_NOTE)
        .replace("__TURNS_TITLE__", TURNS_TITLE)
        .replace("__MET_N__", str(MET_N))
        .replace("__CHECKLIST__", checklist_html)
        .replace("__CONFIRM_VERDICT__", CONFIRM_VERDICT)
        .replace("__SCENARIO_ROWS__", scenario_rows)
        .replace("__TRACK_SENTI__", TRACK_SENTI)
        .replace("__TRACK_MAIN__", TRACK_MAIN)
        .replace("__HOLD_TITLE__", HOLD_TITLE)
        .replace("__HOLD_SUB_HTML__", HOLD_SUB_HTML)
        .replace("__HOLD_TECH_NOTE__", HOLD_TECH_NOTE)
        .replace("__GAIN_HTML__", GAIN_HTML)
        .replace("__LOSE_HTML__", LOSE_HTML)
        .replace("__GAP_HTML__", GAP_HTML)
        .replace("__HOLD_CONCL__", HOLD_CONCL)
        .replace("__SOURCE_TEXT__", SOURCE_TEXT)
        .replace("__SELF_CHECK__", SELF_CHECK)
        .replace("__NDAYS__", str(NDAYS))
        .replace("__INDEX_ROWS__", index_rows)
        .replace("__MAIN_ROWS__", main_rows)
        .replace("__CONCEPT_ROWS__", concept_rows)
        .replace("__WEAK_ROWS__", weak_rows)
        .replace("__FALL_ROWS__", fall_rows)
        .replace("__QUADS__", quad_cards)
        .replace("__HOT_ROWS__", hot_rows)
        .replace("__LADDER__", ladder_html)
        .replace("__THEME_ROWS__", theme_rows)
        .replace("__PHASES__", phase_rows_html)
        .replace("__TURNS__", turn_html)
        .replace("__HOLD_ROWS__", hold_rows))

html = html.replace("__TECHW__", f"{tech_w:.1f}")

out = OUT_DIR / f"A股市场主线与妖股复盘_{GEN[:10]}.html"
out.write_text(html, encoding="utf-8")
print(f"written {out} ({len(html)/1024:.0f} KB)")
